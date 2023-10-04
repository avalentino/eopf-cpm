import ast
import os
import pathlib
import re
import tempfile
from functools import reduce
from typing import (
    Any,
    Callable,
    Dict,
    Hashable,
    Iterator,
    List,
    Literal,
    MutableMapping,
    Optional,
    Sequence,
    Tuple,
    Union,
)

import fsspec
import numpy as np

# Warning : do not remove this is the factory registry mecanism
from eopf.accessor import EOAccessorFactory
from eopf.accessor.abstract import AccessorStatus, EOAccessor
from eopf.accessor.safe_accessor import SafeHierarchy
from eopf.common import env_utils
from eopf.exceptions import StoreNotOpenError
from eopf.exceptions.errors import (
    EOSafeStoreInvalidPathError,
    EOStoreInvalidRequestError,
    MappingAccessorNotFoundError,
    MappingConfigurationError,
    MissingArgumentError,
)
from eopf.logging import EOLogging
from eopf.product import EOGroup, EOVariable
from eopf.product.eo_object import EOObject
from eopf.product.utils import (
    fs_match_path,
    join_eo_path_optional,
    mask_scaled,
    nested_apply,
    partition_eo_path,
    regex_path_append,
    upsplit_eo_path,
    xarray_to_data_map_block,
)
from eopf.store.abstract import EOProductStore, StorageStatus

from .mapping_factory import EOMappingFactory


def transformation_astype(eo_obj: EOObject, parameter: str) -> EOObject:
    """Apply a specific dtype to a scaled variable

    Parameters
    ----------
    eo_obj: EOObject

    parameter: Union[int, Tuple[int]]
        A list or tuple of data dimensions
    """
    from eopf.product import EOVariable

    try:
        scale_dtype = np.dtype(parameter)
    except KeyError:
        KeyError("Unknown dtype")

    if isinstance(eo_obj, EOVariable):
        eov = EOVariable(
            name=eo_obj.name,
            data=eo_obj.data.astype(scale_dtype),
            attrs=eo_obj.attrs,
            dims=eo_obj.dims,
            parent=eo_obj.parent,
        )
        return eov
    else:
        return eo_obj


def transformation_expand_dims(eo_obj: EOObject, parameter: Dict[str, Any]) -> EOObject:
    """Expand dims of EOVariables data

    Parameters
    ----------
    eo_obj: EOObject

    parameter: Union[int, Tuple[int]]
        A list or tuple of data dimensions
    """
    import dask.array as da

    from eopf.product import EOVariable

    if isinstance(eo_obj, EOVariable):
        if "axis" not in parameter or "dimensions" not in parameter:
            raise MissingArgumentError("Missing parameters")
        eov = EOVariable(
            name=eo_obj.name,
            data=da.expand_dims(eo_obj.data, axis=tuple(parameter["axis"])),
            attrs=eo_obj.attrs,
            dims=parameter["dimensions"],
            parent=eo_obj.parent,
        )
        return eov
    else:
        return eo_obj


def transformation_squeeze(eo_obj: EOObject, parameter: Dict[str, Any]) -> EOObject:
    """Squeeze EOVariables data such that dims of value 1 are removed

    Parameters
    ----------
    eo_obj: EOObject

    parameter: Union[int, Tuple[int]]
        A list or tuple of data dimensions
    """
    import dask.array as da

    from eopf.product import EOVariable

    if isinstance(eo_obj, EOVariable):
        if "axis" not in parameter or "dimensions" not in parameter:
            raise MissingArgumentError("Missing parameters")
        eov = EOVariable(
            name=eo_obj.name,
            data=da.squeeze(eo_obj.data, axis=tuple(parameter["axis"])),
            attrs=eo_obj.attrs,
            dims=parameter["dimensions"],
            parent=eo_obj.parent,
        )
        return eov
    else:
        return eo_obj


def transformation_transpose(eo_obj: EOObject, parameter: Union[List[int], Tuple[int]]) -> EOObject:
    """Transpose EOVariables data such that raster dims are the last one in the list of dims

    Parameters
    ----------
    eo_obj: EOObject

    parameter: Union[List[int], Tuple[int]]
        A list or tuple of data dimensions
    """
    import dask.array as da

    from eopf.product import EOVariable

    if isinstance(eo_obj, EOVariable):
        eov = EOVariable(
            name=eo_obj.name,
            data=da.transpose(eo_obj.data, axes=parameter),
            dims=eo_obj.dims,
            attrs=eo_obj.attrs,
            parent=eo_obj.parent,
        )
        return eov
    else:
        return eo_obj


def transformation_dimensions(eo_obj: EOObject, parameter: Any) -> EOObject:
    """Replace the object dimension with the list of dimensions parameter"""
    eo_obj.assign_dims(parameter)
    return eo_obj


def transformation_attributes(eo_obj: EOObject, parameter: Any) -> EOObject:
    """Update the object attributes with the dictionary of attribute parameter"""
    eo_obj.attrs.update(parameter)
    return eo_obj


def transformation_sub_array(eo_obj: EOObject, parameter: Any) -> EOObject:
    """Index the array according to the parameter. If the parameter is a single index, the dimension is removed."""
    from eopf.product import EOVariable

    if not isinstance(eo_obj, EOVariable):
        raise EOStoreInvalidRequestError(f"Only EOVariable can be use while given {type(eo_obj)}")
    return eo_obj.isel(parameter)


def block_pack_bit(array: np.ndarray[Any, Any], *args: Any, **kwargs: Any) -> np.ndarray[Any, Any]:
    result = np.packbits(array, *args, **kwargs)
    return result.squeeze(axis=kwargs["axis"])


def transformation_pack_bits(eo_obj: EOObject, parameter: Any) -> EOObject:
    """Pack bit the parmater dimension of eo_obj."""
    from eopf.product import EOVariable

    if not isinstance(eo_obj, EOVariable):
        raise EOStoreInvalidRequestError(f"Only EOVariable can be use while given {type(eo_obj)}")
    attrs = eo_obj.attrs
    dims = list(eo_obj.dims)
    if isinstance(parameter, str):
        dim_key = parameter
        dim_index = dims.index(parameter)
    else:
        dim_key = dims[parameter]
        dim_index = parameter

    kwargs = {"axis": dim_index, "drop_axis": dim_index, "bitorder": "little"}
    # drop_axis is used by dask to estimate the new shape.
    # axis and bitorder are packbits parameters.
    data = xarray_to_data_map_block(block_pack_bit, eo_obj._data, **kwargs)
    dims.remove(dim_key)
    return EOVariable(data=data, dims=tuple(dims), attrs=attrs)


class EOSafeStore(EOProductStore):
    """Store representation to access to a Safe file on the given URL

    Parameters
    ----------
    url: str
        path url or the target store

    Attributes
    ----------
    url: str
        url to the target store

    See Also
    -------
    zarr.storage
    """

    sep = "/"
    DEFAULT_PARAMETERS_TRANSFORMATIONS_LIST: list[tuple[str, Callable[["EOObject", Any], "EOObject"]]] = [
        ("attributes", transformation_attributes),
        ("sub_array", transformation_sub_array),
        ("pack_bits", transformation_pack_bits),
        ("transpose", transformation_transpose),
        ("squeeze", transformation_squeeze),
        ("astype", transformation_astype),
        ("dimensions", transformation_dimensions),  # dimensions should be after dimension dependant tranfo
    ]
    DEFAULT_REVERSE_PARAMETERS_TRANSFORMATIONS_LIST: list[tuple[str, Callable[["EOObject", Any], "EOObject"]]] = [
        ("transpose", transformation_transpose),
        ("expand_dims", transformation_expand_dims),
        ("dimensions", transformation_dimensions),  # dimensions should be after dimension dependant tranfo
    ]

    # docstr-coverage: inherited
    def __init__(
        self,
        url: str,
        accessor_factory: Optional[EOAccessorFactory] = None,
        mapping_factory: Optional[EOMappingFactory] = None,
        parameters_transformations: Optional[list[tuple[str, Callable[["EOObject", Any], "EOObject"]]]] = None,
        reverse_parameters_transformations: Optional[list[tuple[str, Callable[["EOObject", Any], "EOObject"]]]] = None,
    ) -> None:
        self.LOGGER = EOLogging().get_logger("eopf.store.safe")
        if accessor_factory is None:
            self._accessor_factory: EOAccessorFactory = EOAccessorFactory()
        else:
            self._accessor_factory = accessor_factory
        if mapping_factory is None:
            mapping_factory = EOMappingFactory(default_mappings=True)
        if parameters_transformations is None:
            self._parameters_transformations = self.DEFAULT_PARAMETERS_TRANSFORMATIONS_LIST
        else:
            self._parameters_transformations = parameters_transformations
        if reverse_parameters_transformations is None:
            self._reverse_parameters_transformations = self.DEFAULT_REVERSE_PARAMETERS_TRANSFORMATIONS_LIST
        else:
            self._reverse_parameters_transformations = reverse_parameters_transformations
        # FIXME Need to think of a way to manage urlak ospath on windows. Especially with the path in the json.
        super().__init__(url)
        self._mapping_manager = SafeMappingManager(
            url,
            self._accessor_factory,
            mapping_factory,
            self._reconversion_attrs,
        )
        self._fs_map_access: Optional[fsspec.FSMap] = None
        self._custom_chunk_size: Optional[dict[str, int]] = None
        self._scale_and_mask = True

    def __delitem__(self, key: str) -> None:
        if self.status is StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        for safe_path, accessor_path in self._mapping_manager.split_target_path(key):
            mapping_match_list = self._mapping_manager.get_accessors_from_mapping(safe_path)
            for accessor, config_accessor_path, _ in mapping_match_list:
                if config_accessor_path is None or (accessor_path and config_accessor_path):
                    config_accessor_path = join_eo_path_optional(config_accessor_path, accessor_path)
                # We should catch Key Error, and throw if the object isn't found in any of the accessor
                del accessor[config_accessor_path]

    def __getitem__(self, key: str) -> "EOObject":
        if self.status is StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        eo_obj_list: list[EOObject] = list()
        if key in ["", "/"]:
            from eopf.product import EOProduct

            eo_obj_list.append(EOGroup(attrs={EOProduct._TYPE_ATTR_STR: self.product_type}))
        last_error = None
        for safe_path, accessor_path in self._mapping_manager.split_target_path(key):
            mapping_match_list = self._mapping_manager.get_accessors_from_mapping(safe_path)
            for accessor, config_accessor_path, config in mapping_match_list:
                if config_accessor_path is None or (accessor_path and config_accessor_path):
                    config_accessor_path = join_eo_path_optional(config_accessor_path, accessor_path)
                # We should catch Key Error, and throw if the object isn't found in any of the accessor
                try:
                    accessed_object = accessor[config_accessor_path]
                    processed_object = self._apply_mapping_properties(accessed_object, config, key)
                    eo_obj_list.append(processed_object)
                except KeyError as error:
                    last_error = error
                    pass
        if not eo_obj_list:
            if last_error is None:
                raise KeyError(f"Invalid path :  {key}")
            else:
                raise last_error
        try:
            eo_obj = self._eo_object_merge(*eo_obj_list)
            if isinstance(eo_obj, EOVariable):
                eo_obj = mask_scaled(eo_obj, scale_and_mask=self._scale_and_mask)
                eo_obj = self._mapping_manager.rechunk(eo_obj, self._custom_chunk_size)
            return eo_obj
        except NotImplementedError as e:
            raise NotImplementedError("failed accessing key " + key + ": " + str(e)) from e

    def __len__(self) -> int:
        if self.status is StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        count = 0
        for _ in self.iter(""):  # The iter method is non trivial.
            count += 1
        return count

    def __setitem__(self, key: str, value: "EOObject") -> None:
        if self.status is StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        for safe_path, accessor_path in self._mapping_manager.split_target_path(key):
            mapping_match_list = self._mapping_manager.get_accessors_from_mapping(safe_path)
            for accessor, config_accessor_path, conf in mapping_match_list:
                value = self._reverse_apply_mapping_properties(value, conf)
                if config_accessor_path is None or (accessor_path and config_accessor_path):
                    config_accessor_path = join_eo_path_optional(config_accessor_path, accessor_path)
                # We should catch Key Error, and throw if the object isn't set in any of the accessor
                if (accessor._reconversion_attrs is None) and (self._reconversion_attrs is not None):
                    accessor._reconversion_attrs = self._reconversion_attrs
                accessor[config_accessor_path] = value  # I hope we don't need to reverse apply_properties.

    # docstr-coverage: inherited
    def close(self) -> None:
        super().close()
        self._mapping_manager.close_all()

    # docstr-coverage: inherited
    def is_group(self, path: str) -> bool:
        if self.status is StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        for safe_path, accessor_path in self._mapping_manager.split_target_path(path):
            mapping_match_list = self._mapping_manager.get_accessors_from_mapping(safe_path)
            for accessor, config_accessor_path, _ in mapping_match_list:
                if config_accessor_path is None or (accessor_path and config_accessor_path):
                    config_accessor_path = join_eo_path_optional(config_accessor_path, accessor_path)
                # Stores are not supposed to throw KeyError on is_group
                if accessor.is_group(config_accessor_path):
                    return True
        return False

    # docstr-coverage: inherited
    def is_variable(self, path: str) -> bool:
        if self.status is StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        for safe_path, accessor_path in self._mapping_manager.split_target_path(path):
            mapping_match_list = self._mapping_manager.get_accessors_from_mapping(safe_path)
            for accessor, config_accessor_path, _ in mapping_match_list:
                if config_accessor_path is None or (accessor_path and config_accessor_path):
                    config_accessor_path = join_eo_path_optional(config_accessor_path, accessor_path)
                # Stores are not supposed to throw KeyError on is_group
                if accessor.is_variable(config_accessor_path):
                    return True
        return False

    # docstr-coverage: inherited
    def iter(self, path: str) -> Iterator[str]:
        if self.status is StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        key_set: set[str] = set()
        for safe_path, accessor_path in self._mapping_manager.split_target_path(path):
            mapping_match_list = self._mapping_manager.get_accessors_from_mapping(safe_path)
            for accessor, config_accessor_path, _ in mapping_match_list:
                if config_accessor_path is None or (accessor_path and config_accessor_path):
                    config_accessor_path = join_eo_path_optional(config_accessor_path, accessor_path)
                # Should not throw exception if their store is Open.
                key_set = key_set.union(accessor.iter(config_accessor_path))
        return iter(key_set)

    @property
    def product_type(self) -> str:
        return self._mapping_manager.product_type

    # docstr-coverage: inherited
    def open(
        self,
        mode: str = "r",
        storage_options: Optional[dict[str, Any]] = None,
        chunk_sizes: Optional[dict[str, int]] = None,
        **kwargs: Any,
    ) -> None:
        if storage_options is None:
            storage_options = {}
        # Must not read the product mapping between  super.open and accessor.open
        # Otherwise Hierachy accessor are opened twice.
        super().open()
        if "s3" in self.url and "s3" not in storage_options:
            if all(key in storage_options.keys() for key in ["key", "secret", "client_kwargs"]):
                key = storage_options["key"]
                secret = storage_options["secret"]
                client = storage_options["client_kwargs"]
                storage_options.clear()
                storage_options = dict(s3={"key": key, "secret": secret, "client_kwargs": client})
        self._mapping_manager.open_all(mode, fsspec_kwargs=storage_options, **kwargs)
        self._fs_map_access = fsspec.get_mapper(self.url, **storage_options)
        self._custom_chunk_size = chunk_sizes
        self._open_kwargs = kwargs
        self.mode = mode
        self._scale_and_mask = kwargs.get("mask_and_scale", True)
        self._fs_map_access = fsspec.get_mapper(self.url, **storage_options)
        if mode == "w":
            if fsspec.utils.infer_compression(self.url):
                raise NotImplementedError()
            try:
                self._fs_map_access.fs.mkdir(self._fs_map_access.root)
            except FileExistsError:
                ...

    # docstr-coverage: inherited
    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        if self.status is StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        for safe_path, accessor_path in self._mapping_manager.split_target_path(group_path):
            mapping_match_list = self._mapping_manager.get_accessors_from_mapping(safe_path)
            for accessor, config_accessor_path, _ in mapping_match_list:
                if config_accessor_path is None or (accessor_path and config_accessor_path):
                    config_accessor_path = join_eo_path_optional(config_accessor_path, accessor_path)
                # We might want to catch Unimplemented/KeyError and throw one if none write_attrs suceed
                accessor.write_attrs(config_accessor_path, attrs)

    def _get_specific_properties(
        self,
        conf: dict[str, Any],
        parameter_list: List[str],
        specific_attr_name: str,
    ) -> dict[str, Any]:
        """Modify the conf such that only specific attributes are kept, those with specific_attr_name as key.
        This is done upon applying dimension specific to eopf or to the safe

        Parameters
        ----------
        conf: dict[str, Any]
            dictionary to be modified
        parameter_list: List[str]
            list of conf keys where the filtering is carried
        specific_attr_name: str
            the attributes to be kept

        Returns
        -------
        dict[str, Any]
        """

        for parameter in parameter_list:
            if parameter in conf:
                for k, v in conf[parameter].items():
                    if isinstance(v, dict) and specific_attr_name in v.keys():
                        conf[parameter][k] = v[specific_attr_name]

        return conf

    def _reverse_apply_mapping_properties(self, eo_obj: "EOObject", config: dict[str, Any]) -> "EOObject":
        """Modify the eo_object according to the json data_mapping config.
        This is done upon converting from EOZarr to legacy SAFE/SEN3

        Parameters
        ----------
        eo_obj: EOObject
            object to modify
        config: dict
            configuration to apply

        Returns
        -------
        EOObject
        """

        # keep only eopf parameters
        config = self._get_specific_properties(config, ["parameters"], "safe")

        parameters = {}
        if "parameters" in config:
            parameters.update(config["parameters"])
        if parameters == {}:
            return eo_obj
        for parameter_name, parameter_transformation in self._reverse_parameters_transformations:
            try:
                if parameter_name in parameters:
                    eo_obj = parameter_transformation(eo_obj, parameters[parameter_name])
            except Exception as err:
                raise EOStoreInvalidRequestError(f"Reverse applying parameter {parameter_name} failed : {err}")

        return eo_obj

    def _apply_mapping_properties(self, eo_obj: "EOObject", config: dict[str, Any], debug_key: str) -> "EOObject":
        """Modify the eo_object according to the json data_mapping config.

        Parameters
        ----------
        eo_obj: EOObject
            object to modify
        config: dict
            configuration to apply

        Returns
        -------
        EOObject
        """
        # keep only safe parameters
        config = self._get_specific_properties(config, ["parameters"], "eopf")

        # Should for example add the dims from the json config to an EOVariable.
        parameters = {}
        if "parameters" in config:
            parameters.update(config["parameters"])
        if "attributes" in config:
            parameters["attributes"] = config["attributes"]
        if parameters == {}:
            return eo_obj
        for parameter_name, parameter_transformation in self._parameters_transformations:
            try:
                if parameter_name in parameters:
                    eo_obj = parameter_transformation(eo_obj, parameters[parameter_name])
            except Exception as err:
                raise EOStoreInvalidRequestError(
                    f"Applying parameter {parameter_name} on [{debug_key} failed.",
                ) from err
        # add a warning if a parameter is missing from _parameters_transformations ?
        return eo_obj

    def _merge_list_attrs(self, list_a: List[Any], list_b: List[Any]) -> List[Any]:
        """Function merging two list of eop attrs recursively.

        Parameters
        ----------
        list_a: List[Any]
            list of attributes
        list_b: List[Any]
            list of attributes

        Returns
        -------
        List[Any]
        """

        len_a = len(list_a)
        len_b = len(list_b)

        # suppose list_a has fewer elements than list_a
        max_common_index = len_a
        if len_a > len_b:
            # when list_b has fewer elements than list a
            max_common_index = len_b

        # update values of common indexes
        for i in range(max_common_index):
            if isinstance(list_a[i], dict) and isinstance(list_b[i], dict):
                list_a[i] = self._merge_dict_attrs(list_a[i], list_b[i])
            elif isinstance(list_a[i], list) and isinstance(list_b[i], list):
                list_a[i] = self._merge_list_attrs(list_a[i], list_b[i])
            else:
                list_a[i] = list_b[i]

        # when list_b has more elements than list_a
        for i in range(max_common_index, len_b):
            list_a.append(list_b[i])

        return list_a

    def _merge_dict_attrs(self, dict_a: Dict[str, Any], dict_b: Dict[str, Any]) -> Dict[str, Any]:
        """Function merging two dictionaries of eop attrs recursively.

        Parameters
        ----------
        dict_a: Dict[str, Any]
            dictionary of attributes
        dict_b: Dict[str, Any]
            dictionary of attributes

        Returns
        -------
        Dict[str, Any]
        """

        for k in dict_b.keys():
            if k in dict_a.keys():
                if isinstance(dict_a[k], dict) and isinstance(dict_b[k], dict):
                    dict_a[k] = self._merge_dict_attrs(dict_a[k], dict_b[k])
                elif isinstance(dict_a[k], list) and isinstance(dict_b[k], list):
                    dict_a[k] = self._merge_list_attrs(dict_a[k], dict_b[k])
                else:
                    dict_a[k] = dict_b[k]
            else:
                dict_a[k] = dict_b[k]

        return dict_a

    def _eo_object_merge(self, *eo_obj_list: "EOObject") -> "EOObject":
        """Merge all eo objectect passed to this function.
        We do an union on dims and attributes.

        Parameters
        ----------
        eo_obj_list

        Returns
        -------
        EOObject
        """
        # Should at least merge dims and attributes of EOVariables/Group.
        if len(eo_obj_list) == 1:
            return eo_obj_list[0]
        dims: set[str] = set()
        attrs: Dict[str, Any] = dict()
        count_eovar = 0

        for eo_obj in eo_obj_list:
            if isinstance(eo_obj, EOVariable):
                count_eovar += 1
                data = eo_obj._data.variable
            if count_eovar > 1:
                raise NotImplementedError("More than one variable were found with the same target path !")
            dims = dims.union(eo_obj.dims)
            # attrs.update(eo_obj.attrs)
            _ = self._merge_dict_attrs(attrs, eo_obj.attrs)

        if count_eovar:
            return EOVariable(data=data, attrs=attrs, dims=tuple(dims))
        return EOGroup(attrs=attrs, dims=tuple(dims))

    @staticmethod
    def guess_can_read(file_path: str) -> bool:
        return pathlib.Path(file_path).suffix in [".SEN3", ".SAFE"]


class SafeMappingManager:
    """Class managing reading the Safe store configuration and creating as needed the associated accessor."""

    # keys of mappings properties properties in json file.
    CONFIG_ACCESSOR_CONFIG = "accessor_conf_exp"
    CONFIG_ACCESSOR_CONF_DEC = "accessor_config"
    CONFIG_ACCESSOR_ID = "accessor_id"
    CONFIG_FORMAT = "item_format"
    CONFIG_OPTIONAL = "is_optional"
    CONFIG_SOURCE_FILE = "source_path"
    CONFIG_TARGET = "target_path"
    REGEX_PATTERN = re.compile(r"\[.*?[^\\]\]")
    CHUNKING_PART = "chunk_sizes"

    def __init__(
        self,
        url: str,
        accessor_factory: EOAccessorFactory,
        mapping_factory: EOMappingFactory,
        reconversion_attrs: Any = None,
    ) -> None:
        # Define the whole module LOGGER, sub logger of eopf.store
        self.LOGGER = EOLogging().get_logger("eopf.store.safe")
        # FIXME Need to think of a way to manage urlak ospath on windows. Especially with the path in the json.
        self._url = url
        self._accessor_factory = accessor_factory
        self._mapping_factory = mapping_factory
        # attrs used for converting zarr back to safe
        self._reconversion_attrs = reconversion_attrs
        # _accesor_map map the open accessor by file and accessor type and by config id
        # to avoid reopening them in case of reuse.
        # The value is the product store and it's config (to allow reopening)
        self._accessor_map: dict[str, dict[Any, tuple[Optional[EOAccessor], dict[str, Any]]]] = dict()
        # map item_format : source path to Store
        # _config_mapping contain the mapping config by target_path read from the json mapping.
        # It's a dictionary of list as we can have multiple mapping for the same target_path.
        self._config_mapping: dict[str, list[dict[str, Any]]] = dict()  # map source path to config read from Json
        self._mode = "CLOSED"
        self._open_kwargs: dict[str, Any] = dict()

        self._is_compressed = False
        self._temp_dir: Optional[tempfile.TemporaryDirectory[Any]] = None
        self._top_level: Optional[str] = None
        self._fs_map_access: Optional[fsspec.FSMap] = None
        self._product_type = ""
        self._chunk_sizes: Optional[dict[Hashable, int]] = None

    def __iter__(self) -> Iterator[tuple[EOProductStore, dict[str, Any]]]:
        for accessor_map_2 in self._accessor_map.values():
            for accessor, config in accessor_map_2.values():
                if accessor is not None:
                    yield accessor, config

    def close_all(self) -> None:
        """Close all managed accessor and switch default mode to closed."""
        self._mode = "CLOSED"
        for accessor, _ in self:
            if accessor.status == AccessorStatus.OPEN:
                accessor.close()
        self._is_compressed = False

    def __del__(self) -> None:
        if self._temp_dir is not None:
            self._temp_dir.cleanup()
            self._temp_dir = None
            self._top_level = None

    def get_accessors_from_mapping(
        self,
        conf_path: str,
    ) -> Sequence[Tuple[EOAccessor, str, dict[str, Any]]]:
        """Get all accessor corresponding to the configurations of conf_path.
        As multiple mapping car match a single conf_path, it can return multiple accessor.
        """

        def _parse_local_path(local_path: str) -> Any:
            if local_path and isinstance(local_path, str):
                try:
                    element = ast.parse(local_path).body

                    if (
                        element
                        and isinstance(element[0], ast.Expr)
                        and isinstance(value := element[0].value, ast.Tuple)  # noqa
                    ):
                        return slice(*ast.literal_eval(local_path))
                except SyntaxError:
                    return local_path
            return local_path

        configs = self._config_mapping[conf_path]
        results = list()
        for conf in configs:
            accessor_source_split = conf[self.CONFIG_SOURCE_FILE].split(":")
            if len(accessor_source_split) > 2:
                raise EOStoreInvalidRequestError(
                    f"Invalid request {self.CONFIG_SOURCE_FILE} : "
                    f"{conf[self.CONFIG_SOURCE_FILE]}, "
                    f"expected format is x:y",
                )
            accessor_file_regex = accessor_source_split[0]
            if len(accessor_source_split) == 2:
                accessor_local_path = accessor_source_split[1]
            else:
                accessor_local_path = conf.get("local_path")
            self.LOGGER.debug(
                f"Getting accessor for {accessor_file_regex}:{conf_path}:{conf[self.CONFIG_FORMAT]}"
                f" with conf {str(conf[self.CONFIG_ACCESSOR_CONFIG])[:64]}",
            )
            accessor = self._get_accessor(
                accessor_file_regex,
                conf[self.CONFIG_FORMAT],
                conf[self.CONFIG_ACCESSOR_ID],
                conf[self.CONFIG_ACCESSOR_CONFIG],
                conf.get(self.CONFIG_OPTIONAL, False),
            )
            if accessor is not None:  # We also want to append accessor of len 0.
                results.append((accessor, _parse_local_path(accessor_local_path), conf))
        return results

    def open_all(self, mode: str = "r", fsspec_kwargs: dict[str, Any] = {}, **kwargs: Any) -> None:
        """Open all managed accessor and switch default mode to opened.
        On first opening read the json config file.
        """
        self._fs_map_access = fsspec.get_mapper(self._url, **fsspec_kwargs)
        if not self._config_mapping:
            self._read_product_mapping()

        self._open_kwargs = kwargs
        self._mode = mode
        for accessor, _accessor_config in self:
            # FIXME Should probably check if the accessor is open intead of seting it to None
            # FIXME when opeing fail, otherwise we can't reopen it later with another mode.
            if accessor.status != AccessorStatus.OPEN:
                accessor.open(mode, **_accessor_config, **kwargs)

    @property
    def product_type(self) -> str:
        return self._product_type

    def rechunk(
        self,
        var: "EOVariable",
        chunk_sizes: Union[None, dict[str, int], Literal["auto"]] = None,
    ) -> "EOVariable":
        if not self._chunk_sizes:
            return var
        if chunk_sizes is None:
            chunk_sizes = dict()
        if not isinstance(chunk_sizes, dict):
            return var.chunk(chunk_sizes)
        chunk_size_by_dim: dict[Hashable, int] = dict()
        for dim, size in var.sizes.items():
            if dim in chunk_sizes:
                chunk_size_by_dim[dim] = chunk_sizes[str(dim)]
            else:
                chunk_size_by_dim[dim] = self._chunk_sizes.get(dim, size)
        return var.chunk(chunk_size_by_dim)

    def split_target_path(self, target_path: str) -> Sequence[tuple[str, Optional[str]]]:
        """Split target_path between a path where a mapping is registered, and a local path."""
        if target_path and target_path[0] == "/":
            safe_target_path = target_path[1:]
        else:
            safe_target_path = target_path
        local_path: list[str] = []
        return_list = list()
        while True:
            # Both can be true we then need to return both
            if safe_target_path in self._config_mapping:
                return_list.append((safe_target_path, join_eo_path_optional(*local_path)))
            if f"/{safe_target_path}" in self._config_mapping:
                return_list.append((f"/{safe_target_path}", join_eo_path_optional(*local_path)))
            if return_list:
                return return_list
            safe_target_path, name = upsplit_eo_path(safe_target_path)
            if name == "":
                raise EOSafeStoreInvalidPathError("Path not found in the configuration")
            local_path.insert(0, name)

    def _manage_regex_path(self, file_path: str) -> str:
        """Replaces regex pattern in file paths with product specific information"""

        # replace regex symbols with patterns to avoid breaking paths when passed if none
        # of the below specific replacement are matched
        file_path = self.REGEX_PATTERN.sub("PATTERN", file_path)
        file_path = file_path.replace(".*", "FILL")
        file_path = file_path.replace("*", "STAR")
        if self.product_type in ["S2MSIL1C", "S2MSIL2A"]:
            if "GRANULE" in file_path:
                try:
                    product_name = self._reconversion_attrs["id"]
                except KeyError:
                    product_name = ""

                match = re.search(
                    r"S2[A-D]_MSI(L1C|L2A)_(\d{8}T\d{6})_.*_(T\d{2}[A-Z]{3})_.*",
                    product_name,
                )
                if match:
                    # get the absolute orbit from the reconversion_attrs
                    if self._reconversion_attrs and isinstance(self._reconversion_attrs, dict):
                        abs_orbit_number = "A" + str(self._reconversion_attrs["properties"]["sat:absolute_orbit"])
                    else:
                        abs_orbit_number = "UNKNOWN"
                    # compute tile name
                    tile_name = match[1] + "_" + match[3] + "_" + abs_orbit_number + "_" + match[2]
                    file_path = file_path.replace("PATTERNSTAR", tile_name)
                    # compute tile date
                    tile_date = match[3] + "_" + match[2] + "_"
                    file_path = file_path.replace("FILL", tile_date)
            if "DATASTRIP" in file_path:
                try:
                    datastrip = self._reconversion_attrs["datastrip"]
                except KeyError:
                    datastrip = "UNKNOWN"
                file_path = file_path.replace("PATTERNSTAR", datastrip)
        elif self.product_type in ["S1SSMOCN", "S1SIWOCN"]:
            try:
                file_name = self._reconversion_attrs["dataset"][:-2]
            except KeyError:
                file_name = "UNKNOWN"
            file_path = file_path.replace("FILL", file_name)
            file_path = file_path.replace("STAR", ".*")

        return file_path

    def _add_accessor(
        self,
        file_path: str,
        item_format: str,
        accessor_config_id: Any,
        accessor_config: dict[str, Any],
        accessor_optional: bool,
    ) -> Optional[EOAccessor]:
        """Add an accessor (sub store) to the opened accessor dictionary.
        The accessor is created using the _store_factory (except for SafeHierarchy).
        """
        if self._fs_map_access is None:
            raise StoreNotOpenError("Store must be open before access to it")
        mapped_accessor: Optional[EOAccessor]
        accessor_id = f"{item_format}:{file_path}"
        self.LOGGER.debug(f"Accessor Id : {accessor_id}")
        if accessor_id not in self._accessor_map:
            self._accessor_map[accessor_id] = dict()
        try:
            if item_format == "SafeHierarchy":
                mapped_accessor = SafeHierarchy()
            else:
                if self._is_compressed:
                    accessor_file = self._uncompress_file(file_path)
                else:
                    if self._mode[0] in ["w", "W", "a", "A"]:
                        file_path = self._manage_regex_path(file_path)
                    accessor_file = self._fs_map_access.fs.sep.join([self._fs_map_access.root, file_path])
                if self._mode[0] not in ["r", "R", "c", "C"]:
                    # We are writing
                    parent_path, _ = upsplit_eo_path(file_path)
                    accessor_parent = self._fs_map_access.fs.sep.join([self._fs_map_access.root, parent_path])
                    self._fs_map_access.fs.makedirs(accessor_parent, exist_ok=True)

                mapped_accessor = self._accessor_factory.get_accessor(accessor_file, item_format, **accessor_config)
            mapped_accessor.open(mode=self._mode, **accessor_config, **self._open_kwargs)
        except NotImplementedError:
            mapped_accessor = None
        except FileNotFoundError as fnf_error:
            mapped_accessor = None
            if not accessor_optional:
                raise fnf_error
        self._accessor_map[accessor_id][accessor_config_id] = (mapped_accessor, accessor_config)
        return mapped_accessor

    def _add_data_mapping(self, target_path: str, config: dict[str, Any], json_data: dict[str, Any]) -> None:
        """Add a mapping from the format read from json to our internal format.
        Also add own parents mapping and register new children to ancestors hierarchy store.
        """
        try:
            self._extract_accessor_config(config, json_data)
        except Exception as e:
            raise MappingConfigurationError("error in " + target_path + ": " + str(e)) from e

        def expand_env_vars(obj: Any) -> Any:
            if isinstance(obj, str):
                return os.path.expandvars(obj)
            return obj

        with env_utils.env_context_eopf():
            config = nested_apply(config, expand_env_vars)
        if target_path in self._config_mapping:
            self._config_mapping[target_path].append(config)
        else:
            self._config_mapping[target_path] = [config]

        if target_path in ["", "/"]:
            return
        source_path_parent, name = upsplit_eo_path(target_path)

        if not self._contain_hierarchy_mapping(source_path_parent):
            parent_config = dict()
            parent_config[self.CONFIG_TARGET] = source_path_parent
            parent_config[self.CONFIG_SOURCE_FILE] = source_path_parent
            parent_config[self.CONFIG_FORMAT] = SafeHierarchy.SAFE_HIERARCHY_FORMAT
            self._add_data_mapping(source_path_parent, parent_config, json_data)
        safe_hierachy = self._get_accessor(source_path_parent, SafeHierarchy.SAFE_HIERARCHY_FORMAT, frozenset(), dict())
        if not isinstance(safe_hierachy, SafeHierarchy):
            raise MappingAccessorNotFoundError("Unexpected accessor type.")
        if config.get(self.CONFIG_OPTIONAL, False):

            def optional_check_exist() -> bool:
                mapping_match_list = self.get_accessors_from_mapping(target_path)
                for accessor, config_accessor_path, _ in mapping_match_list:
                    if accessor.is_variable(config_accessor_path) or accessor.is_group(config_accessor_path):
                        return True
                return False

            safe_hierachy._add_child(name, optional_check_exist)
        else:
            safe_hierachy._add_child(name)

    def _contain_hierarchy_mapping(self, target_path: str) -> bool:
        """Check if a hierarchy mapping is defined for target_path."""
        if target_path not in self._config_mapping:
            return False
        config_list = self._config_mapping[target_path]
        for existing_config in config_list:
            if existing_config[self.CONFIG_FORMAT] == SafeHierarchy.SAFE_HIERARCHY_FORMAT:
                return True
        return False

    def _extract_accessor_config(
        self,
        config: dict[str, Any],
        json_complete_file: dict[str, Any],
    ) -> None:
        """Extract in config the accessor config by matching it to config_definitions and build an hashable id of it."""

        if self.CONFIG_ACCESSOR_CONF_DEC in config:
            config_declarations = config[self.CONFIG_ACCESSOR_CONF_DEC]
        else:
            config_declarations = dict()

        try:
            # This parts is used to resolve the path : for example "target_type":"l0_mapping/types/var_bytearray"
            # to resolve "l0_mapping/types/var_bytearray" in the json file
            accessor_config = {
                config_key: reduce(
                    dict.get,  # type: ignore[arg-type]
                    partition_eo_path(str(config_path)),
                    json_complete_file,
                )
                for config_key, config_path in config_declarations.items()
                if isinstance(config_path, (str, bytes, os.PathLike))
            }
        except TypeError as e:
            raise TypeError("error in " + str(e)) from e

        for config_key, config_path in config_declarations.items():
            if config_key not in accessor_config:
                accessor_config[config_key] = config_path

        try:
            config[self.CONFIG_ACCESSOR_ID] = frozenset(config_declarations.items())
        except TypeError as e:
            raise TypeError("error in " + str(e)) from e
        config[self.CONFIG_ACCESSOR_CONFIG] = accessor_config

    def _get_accessor(
        self,
        file_path: str,
        item_format: str,
        accessor_config_id: Any,
        accessor_config: dict[str, Any],
        accessor_optional: bool = False,
    ) -> Optional[EOAccessor]:
        """Get an accessor from the opened accessor dictionary. If it's not present a new one is added."""
        # Define the logger for the whole module
        if item_format == SafeHierarchy.SAFE_HIERARCHY_FORMAT:
            accessor_file = file_path  # hierarchy safe store don't use regex.
        else:
            accessor_file_regex = regex_path_append(self._top_level, file_path)
            if accessor_file_regex is None:
                raise ValueError("Invalid regex path.")
            # self.LOGGER.debug(f"Fetching files with regex : {accessor_file_regex} in {self._fs_map_access}")
            accessor_file = fs_match_path(accessor_file_regex, self._fs_map_access)
            # self.LOGGER.debug(f"Found : {accessor_file}")
        accessor_id = f"{item_format}:{accessor_file}"
        if accessor_id in self._accessor_map:
            for element, acc_config in self._accessor_map[accessor_id].items():
                # The element is an EOAccessor (in case its a store ) and is able to handle the config
                if isinstance(acc_config[0], EOAccessor) and acc_config[0].strip_config(acc_config[1]) == acc_config[
                    0
                ].strip_config(accessor_config):
                    acc_config[0].set_config(accessor_config)
                    return acc_config[0]
            # No accessor can handle it, search the exact config match
            if accessor_config_id in self._accessor_map[accessor_id]:
                return self._accessor_map[accessor_id][accessor_config_id][0]
        return self._add_accessor(accessor_file, item_format, accessor_config_id, accessor_config, accessor_optional)

    def _read_product_mapping(self) -> None:
        """Read mapping from the mapping factory and fill _config_mapping from it."""
        if self._fs_map_access is None:
            raise StoreNotOpenError("Store must be open before access to it")
        if fsspec.utils.infer_compression(self._url):
            top_level = self._fs_map_access.fs.listdir(self._fs_map_access.root, detail=False)
            if len(top_level) == 0:
                raise FileNotFoundError()  # pas de repertoire
            top_level = top_level[0]
            self._is_compressed = True
            self._top_level = top_level
        else:
            top_level = self._fs_map_access.root.rpartition(self._fs_map_access.fs.sep)[-1]
        json_data = self._mapping_factory.get_mapping(top_level)
        json_config_list = json_data["data_mapping"]
        for config in json_config_list:
            if config[self.CONFIG_FORMAT] != "misc":
                self._add_data_mapping(config[self.CONFIG_TARGET], config, json_data)
        self._product_type = json_data[self._mapping_factory.RECO][self._mapping_factory.TYPE_RECO]
        self._chunk_sizes = json_data.get(self.CHUNKING_PART, None)

    def _uncompress_file(self, file_path: str) -> str:
        """Uncompress a file form a zip safe into a temporary folder, and return the uncompressed local path.

        Parameters
        ----------
        file_path

        Returns
        -------

        """
        if self._fs_map_access is None:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._temp_dir is None:
            # We need to unzip everything as some accessor indirectly open files.
            self._temp_dir = tempfile.TemporaryDirectory()
            for path_zip, file_zip in self._fs_map_access.items():
                file_unzip = os.path.join(self._temp_dir.name, path_zip)
                # create parent directory (needed if the file is in a subfolder of the zip)
                os.makedirs(os.path.split(file_unzip)[0], exist_ok=True)
                with open(file_unzip, mode="wb") as file_:
                    file_.write(file_zip)
        accessor_file = os.path.join(self._temp_dir.name, file_path)
        return accessor_file
