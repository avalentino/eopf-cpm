import re
from abc import ABC
from ast import literal_eval
from collections.abc import MutableMapping
from pathlib import Path, PurePosixPath
from typing import (
    Any,
    Callable,
    Dict,
    Generator,
    Iterator,
    List,
    MutableMapping,
    Optional,
    Type,
    Union,
)
from warnings import warn

from dask import delayed
from dask.delayed import Delayed
from xarray import Dataset, open_zarr

# Warning : do not remove this is the factory registry mecanism
from eopf.accessor import EOAccessorFactory
from eopf.accessor.abstract import AccessorStatus, EOAccessor
from eopf.accessor.safe_accessor import SafeHierarchy
from eopf.common import env_utils, file_utils
from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.daskconfig.dask_context_manager import ClusterType, DaskContext
from eopf.daskconfig.dask_utils import compute
from eopf.exceptions import StoreNotOpenError
from eopf.exceptions.errors import (
    EOGroupReadError,
    EOSafeStoreInvalidPathError,
    EOStoreInvalidRequestError,
    EOStoreProductAlreadyExistsError,
    EOVariableReadError,
    MappingAccessorNotFoundError,
    MappingConfigurationError,
    StoreInvalidMode,
    StoreLoadFailure,
    StoreNotOpenError,
    StoreWriteFailure,
)
from eopf.exceptions.warnings import (
    AlreadyClose,
    AlreadyOpen,
    StoreNotOpen,
    XarrayStoreWarning,
)
from eopf.logging import EOLogging
from eopf.product import EOGroup, EOProduct, EOVariable
from eopf.product.utils import (
    join_eo_path_optional,
    partition_eo_path,
    transformation_astype,
    transformation_attributes,
    transformation_dimensions,
    transformation_expand_dims,
    transformation_pack_bits,
    transformation_rechunk,
    transformation_squeeze,
    transformation_sub_array,
    transformation_transpose,
    upsplit_eo_path,
)
from eopf.store.abstract import EOProductStore, StorageStatus
from eopf.store.store_factory import EOStoreFactory

from ..common.constants import OpeningMode
from ..common.fsspec_utils import fs_match_path
from ..common.functions_utils import nested_apply
from ..common.path_utils import regex_path_append
from ..product.eo_object import EOObject
from .mapping_factory import EOMappingFactory


class AbstractMappingFormatter(ABC):
    def format(self, **kwargs: Any) -> Any:
        pass


class MappingFormatterFactory:
    formatters: dict[str, Type[AbstractMappingFormatter]] = dict()

    def __new__(cls, *args: Any, **kwargs: Any) -> None:
        raise TypeError("MappingFormatterFactory can not be instantiated : static class !!")

    @classmethod
    def register_formatter(
        cls,
        name: str,
    ) -> Callable[[Type[AbstractMappingFormatter]], Type[AbstractMappingFormatter]]:
        def inner_register(wrapped: Type[AbstractMappingFormatter]) -> Type[AbstractMappingFormatter]:
            cls.formatters[name] = wrapped
            return wrapped

        return inner_register

    @classmethod
    def get_formmater(cls, name: str) -> Optional[AbstractMappingFormatter]:
        if name in cls.formatters:
            return cls.formatters[name]

        return None


@MappingFormatterFactory.register_formatter("find")
class FindFormmater(AbstractMappingFormatter):
    def format(**kwargs: Any) -> str:
        from eopf.exceptions.errors import (
            MappingFormatterError,
            MissingArgumentsMappingFormatterError,
        )

        if "product_url" not in kwargs:
            raise MissingArgumentsMappingFormatterError("product_url missing")

        if "pattern" not in kwargs:
            raise MissingArgumentsMappingFormatterError("pattern missing")

        # retrieve necessary input
        product_url: AnyPath = kwargs["product_url"]
        pattern: str = kwargs["pattern"]

        try:
            # find all files matching the pattern
            files: list[AnyPath] = product_url.find(pattern)
            if len(files) == 0:
                raise MappingFormatterError(f"No files under product {product_url} match pattern {pattern}")

            # get relative path to the product url respective for the first file
            # we do not need the entire path since the accessor will know the product_url also
            file = files[0].relpath(product_url)
            return file
        except Exception as err:
            raise MappingFormatterError(f"err")


@MappingFormatterFactory.register_formatter("copy")
class CopyFormmater(AbstractMappingFormatter):
    def format(**kwargs: Any) -> dict[str, Any]:
        from eopf.exceptions.errors import MissingArgumentsMappingFormatterError

        if "map" not in kwargs:
            raise MissingArgumentsMappingFormatterError("map missing")

        return kwargs["map"]


@MappingFormatterFactory.register_formatter("unroll")
class UnrollFormmater(AbstractMappingFormatter):
    def format(**kwargs: Any) -> dict[str, Any]:
        import copy

        def _recursive_replace(data_in: Any, replace_dict: dict[str, str]) -> Any:
            if isinstance(data_in, list):
                for i in range(len(data_in)):
                    if isinstance(data_in[i], str):
                        for to_replace, new_value in replace_dict.items():
                            data_in[i] = data_in[i].replace(to_replace, new_value.lower())
                    else:
                        data_in[i] = _recursive_replace(data_in[i], replace_dict)
            elif isinstance(data_in, dict):
                for k, v in data_in.items():
                    if isinstance(v, str):
                        for to_replace, new_value in replace_dict.items():
                            if k != "source_path":
                                v = v.replace(to_replace, new_value.lower())
                            else:
                                v = v.replace(to_replace, new_value)
                        data_in[k] = v
                    else:
                        data_in[k] = _recursive_replace(v, replace_dict)

            return data_in

        if "json_data_in" not in kwargs:
            return None
        else:
            json_data_in = kwargs["json_data_in"]
        if "unroll_vars" not in kwargs:
            return None
        else:
            unroll_vars = kwargs["unroll_vars"]

        list_eoobj_descriptions: list[dict[str, Any]] = []
        list_vars_to_replace = list(unroll_vars.keys())

        if len(list_vars_to_replace) == 1:
            # unrolls based on two variables
            var_to_replace = list_vars_to_replace[0]
            for new_val in unroll_vars[var_to_replace]:
                replace_dict = dict()
                replace_dict[var_to_replace] = new_val
                data_in = copy.deepcopy(json_data_in)
                variable_description = _recursive_replace(data_in, replace_dict)
                list_eoobj_descriptions.append(variable_description)

        elif len(list_vars_to_replace) == 2:
            # unrolls based on one variable
            var_to_replace1 = list_vars_to_replace[0]
            var_to_replace2 = list_vars_to_replace[1]
            for new_val_1 in unroll_vars[var_to_replace1]:
                for new_val_2 in unroll_vars[var_to_replace2]:
                    replace_dict = dict()
                    replace_dict[var_to_replace1] = new_val_1
                    replace_dict[var_to_replace2] = new_val_2
                    data_in = copy.deepcopy(json_data_in)
                    variable_description = _recursive_replace(data_in, replace_dict)
                    list_eoobj_descriptions.append(variable_description)

        else:
            # just 1d and 2d unrolls are supported at this point
            return None

        return list_eoobj_descriptions


class EOMappingManager(ABC):
    def get_map(self, *args: Any, **kwargs: Any) -> Optional[dict[str, Any]]:
        pass


class EOPFMappingManager(EOMappingManager):
    FORMATTER_PATTERN = r"^@#(.*)({.*})#@$"
    CURRENT_MAPPING_REFERENCE = r"^<SELF\[(.*)\]>$"
    CURRENT_KEY_VALUE_REFERENCE = r"^<VALUE>$"
    CURRENT_PRODUCT_REFERENCE = r"^<URL>$"
    ENTIRE_MAP_REFERENCE = "/"

    def __init__(self, mapping_factory: Optional[EOMappingFactory] = None):
        if mapping_factory is None:
            self._mapping_factory = EOMappingFactory(default_mappings=True)
        else:
            self._mapping_factory = mapping_factory

        self._mapping_formatter_factory = MappingFormatterFactory

    def __del__(self):
        self._mapping_factory = None

    def _parse_formatter_parameters(
        self,
        formatter_parameters: dict[str, Any],
        key_value: Optional[Any],
    ) -> dict[str, Any]:
        for k, v in formatter_parameters.items():
            # get other information from the initial unparser mapping
            match = re.match(self.CURRENT_MAPPING_REFERENCE, v)
            if match:
                reference_path = match[1]
                if reference_path == self.ENTIRE_MAP_REFERENCE:
                    # if one passes "/" we get the entire map
                    formatter_parameters[k] = self._map
                else:
                    # if one passes /key/sub_key it will get the values of the sub_key
                    keys = reference_path.split("/")
                    tmp = self._map
                    while len(keys) > 0:
                        cur_key = keys.pop(0)
                        tmp = tmp[cur_key]
                    formatter_parameters[k] = tmp

            # get the value of the key identified as formmater
            match = re.match(self.CURRENT_KEY_VALUE_REFERENCE, v)
            if match:
                formatter_parameters[k] = key_value

            # get the value of the key identified as formmater
            match = re.match(self.CURRENT_PRODUCT_REFERENCE, v)
            if match:
                formatter_parameters[k] = self._url

        return formatter_parameters

    def _parse_data_mapping(self, data_mapping: list[dict[str, Any]]) -> list[dict[str, Any]]:
        parsed_data_map: list[dict[str, Any]] = list()

        for var_description in data_mapping:
            # we expect formatter of entire description dicts to have only one key
            if len(var_description) == 1:
                (k, v) = var_description.popitem()
                match = re.match(self.FORMATTER_PATTERN, k)
                if not match:
                    # a var description should have multiple keys, however in the future it
                    # may be possible to descripe a variable with one key
                    parsed_data_map.append(var_description)
                else:
                    formmater_name: str = match[1]
                    raw_formatter_parameters: dict = literal_eval(match[2])
                    parsed_formmatter_parameters = self._parse_formatter_parameters(
                        formatter_parameters=raw_formatter_parameters,
                        key_value=v,
                    )

                    formatter: AbstractMappingFormatter = self._mapping_formatter_factory.get_formmater(
                        formmater_name,
                    )

                    if formatter is not None:
                        formmater_result = formatter.format(**parsed_formmatter_parameters)
                        if isinstance(formmater_result, dict):
                            # in case only one var description is returned
                            parsed_data_map.append(formmater_result)
                        elif isinstance(formmater_result, list):
                            # in case multiple var descriptions are returned
                            parsed_data_map.extend(formmater_result)
                        else:
                            pass
            else:
                # just a normal var description
                parsed_data_map.append(var_description)

        return parsed_data_map

    def _parse_map_values(self, map: dict[str, Any]) -> dict[str, Any]:
        if isinstance(map, dict):
            for k, v in map.items():
                # apply formmater for the values
                if isinstance(v, str):
                    match = re.match(self.FORMATTER_PATTERN, v)
                    if match:
                        formmater_name: str = match[1]
                        raw_formatter_parameters: dict = literal_eval(match[2])
                        parsed_formmatter_parameters = self._parse_formatter_parameters(raw_formatter_parameters, None)

                        formatter: AbstractMappingFormatter = self._mapping_formatter_factory.get_formmater(
                            formmater_name,
                        )
                        if formatter is not None:
                            map[k] = formatter.format(**parsed_formmatter_parameters)
                elif isinstance(v, (list, dict)):
                    map[k] = self._parse_map_values(v)
                else:
                    map[k] = v

        elif isinstance(map, list):
            for i in range(len(map)):
                map[i] = self._parse_map_values(map[i])

        return map

    def _parse_map(self, map: dict[str, Any]) -> dict[str, Any]:
        parsed_map = self._parse_map_values(map)
        data_mapping = parsed_map["data_mapping"]
        parsed_data_mapping = self._parse_data_mapping(data_mapping)
        parsed_map["data_mapping"] = parsed_data_mapping

        return parsed_map

    def get_map(
        self,
        product_url: Optional[Union[AnyPath, str]] = None,
        product_type: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        if product_url is None and product_type is None:
            # TBD add error
            return None

        if isinstance(product_url, str):
            self._url: AnyPath = AnyPath(product_url)
        else:
            self._url: AnyPath = product_url

        if isinstance(product_url, str):
            product_url = AnyPath(product_url)

        if not product_url.exists():
            return None
        try:
            unparsed_map: dict[str, Any] = self._mapping_factory.get_mapping(
                file_path=product_url.basename(),
                product_type=product_type,
            )
        except Exception as e:
            breakpoint()
            return None
        self._map = unparsed_map
        parsed_map: dict[str, Any] = self._parse_map(unparsed_map)
        return parsed_map


@EOStoreFactory.register_store("safe2")
class EOSafeStore2(EOProductStore):
    DEFAULT_PARAMETERS_TRANSFORMATIONS_LIST: list[tuple[str, Callable[[EOObject, Any], EOObject]]] = [
        ("attributes", transformation_attributes),
        ("sub_array", transformation_sub_array),
        ("pack_bits", transformation_pack_bits),
        ("transpose", transformation_transpose),
        ("squeeze", transformation_squeeze),
        ("astype", transformation_astype),
        ("dimensions", transformation_dimensions),  # dimensions should be after dimension dependant tranfo
        (
            "rechunk",
            transformation_rechunk,
        ),  # rechunk should be after dimensions since it matches on the new dimensions
    ]
    DEFAULT_REVERSE_PARAMETERS_TRANSFORMATIONS_LIST: list[tuple[str, Callable[["EOObject", Any], "EOObject"]]] = [
        ("transpose", transformation_transpose),
        ("expand_dims", transformation_expand_dims),
        ("dimensions", transformation_dimensions),  # dimensions should be after dimension dependant tranfo
    ]

    def __init__(self, url: str | AnyPath, *args: Any, **kwargs: Any) -> None:
        """
        Initializes the EOSafeStore

        Parameters
        ----------
        url: str|AnyPath
            file system path to a product
        args:
            None
        kwargs:
            None

        Raises
        -------

        Returns
        -------
        """
        if isinstance(url, str):
            self.url = AnyPath(url, **kwargs)
        else:
            self.url = url
        self._status: StorageStatus = StorageStatus.CLOSE
        self._is_loaded: bool = False

    def _is_coord(self, eov_dims: list[str], coord_dims: list[str]) -> bool:
        """
        Determine if the current coordinate, give by coord_dims, is a coordinate for an EOVariable, given by eov_dims

        Parameters
        ----------
        eov_dims: list[str]
            list of EOVariable dimensions
        coord_dims: list[str]
            list of coordinate dimensions

        Raises
        -------

        Returns
        -------
        bool
        """
        for coord_dim in coord_dims:
            if coord_dim not in eov_dims:
                return False

        return True

    def _eov_assign_coords(self, eov: EOVariable) -> EOVariable:
        """
        Assign coordinate to the given EOVariable by seaching in the coords_list

        Parameters
        ----------
        eov: EOVariable
            given EOVariable

        Raises
        -------
        EOVariableAssignCoordsError

        Returns
        -------
        EOVariable
        """
        from eopf.exceptions.errors import EOVariableAssignCoordsError
        from eopf.exceptions.warnings import MappingMissingDimensionsWarning

        coords_dict = dict()

        for coord_description in self._coords_list:
            # TBD, harmonisation, attributes should be under parameters not directly under the eoeo_obj_description

            if "attributes" in coord_description and "dimensions" in coord_description["attributes"]:
                coord_dims = coord_description["attributes"]["dimensions"].split(" ")
            elif "dimensions" in coord_description["parameters"]["attributes"]:
                coord_dims = coord_description["parameters"]["attributes"]["dimensions"].split(" ")
            elif "dimensions" in coord_description["parameters"]:
                coord_dims = coord_description["parameters"]["dimensions"]
            else:
                warn(f'{coord_description["source_path"]} is missing dimensions', MappingMissingDimensionsWarning)
                return eov

            if self._is_coord(eov.dims, coord_dims):
                coord_name = coord_description["short_name"]
                coord = self._get_eo_obj(coord_description)
                if coord is not None:
                    coords_dict[coord_name] = (coord.dims, coord.data)

        try:
            data_with_coord = eov._data.assign_coords(coords_dict)
        except Exception as err:
            raise EOVariableAssignCoordsError(f'Can not assign {coords_dict} to {eov.attrs["long_name"]}: {err}')

        return eov._init_similar(data_with_coord)

    def _get_eo_obj(self, eo_obj_description: Dict[str, Any]) -> Optional["EOObject"]:
        """
        Retrieve an EOObject based on mapping description of the EObject

        Parameters
        ----------
        eo_obj_description: Dict[str, Any])
            EOObject description from the mapping

        Raises
        -------
        EOVariableAssignCoordsError
        AccessorRetrieveError

        Returns
        -------
        Optional["EOObject"]
        """
        from eopf.exceptions.errors import AccessorRetrieveError

        PATH_DELIMITER = ":"

        # retrieve file_path and var_path from mapping source_path
        # the source_path has the format file_path:var_path
        if "local_path" in eo_obj_description:
            file_path = eo_obj_description["source_path"]
            var_path = eo_obj_description["local_path"]
        elif PATH_DELIMITER in eo_obj_description["source_path"]:
            file_path, var_path = eo_obj_description["source_path"].split(PATH_DELIMITER)
        else:
            file_path = eo_obj_description["source_path"]
            var_path = ""
        product_file_path = self.url / file_path

        try:
            accessor = self._accessor_factory.get_accessor(
                file_path=product_file_path.path,
                item_format=eo_obj_description["item_format"],
            )
        except Exception as err:
            raise MappingAccessorNotFoundError(
                f'Accessor {eo_obj_description["item_format"]} can not be initialised: {err}',
            )

        # open and retrieve data with the accessor
        try:
            if accessor._status == AccessorStatus.CLOSE:
                open_kwargs = self._get_accessor_open_kwargs(eo_obj_description)
            accessor.open(**open_kwargs)
            eo_obj = accessor[var_path]
            accessor.close()
        except (FileNotFoundError, KeyError) as err:
            # optional eo_obj should not be reported as missing
            if "is_optional" in eo_obj_description and eo_obj_description["is_optional"] is True:
                return None
            else:
                raise AccessorRetrieveError(f"{err}")

        if "parameters" in eo_obj_description:
            for parameter_name, parameter_transformation in self.DEFAULT_PARAMETERS_TRANSFORMATIONS_LIST:
                try:
                    if parameter_name in eo_obj_description["parameters"]:
                        if (
                            isinstance(eo_obj_description["parameters"][parameter_name], dict)
                            and "eopf" in eo_obj_description["parameters"][parameter_name]
                        ):
                            transformation_parameters = eo_obj_description["parameters"][parameter_name]["eopf"]
                        else:
                            transformation_parameters = eo_obj_description["parameters"][parameter_name]
                        eo_obj = parameter_transformation(eo_obj, transformation_parameters)
                        if parameter_name == "attributes" and isinstance(eo_obj, EOVariable):
                            eo_obj.unscale()

                except Exception as err:
                    breakpoint()
                    raise EOStoreInvalidRequestError(
                        f"Applying parameter {parameter_name} on {eo_obj_description['short_name']} failed.",
                    ) from err

        return eo_obj

    def _get_accessor_open_kwargs(self, eo_obj_description):
        ### TBD This should be replaced in the future with the copy mapping formatter ####
        open_kwargs = dict()
        if "accessor_config" in eo_obj_description:
            # TBD need to create a function to extract recursively information from the mapping
            for k, v in eo_obj_description["accessor_config"].items():
                if isinstance(v, str):
                    keys = v.split("/")
                    tmp = self._mapping
                    while len(keys) > 0:
                        cur_key = keys.pop(0)
                        tmp = tmp[cur_key]
                    open_kwargs[k] = tmp
                else:
                    open_kwargs[k] = v

        return open_kwargs

    def __getitem__(self, key: str) -> Optional["EOObject"]:
        if key.startswith("attrs:"):
            # this is an attribute of the eop
            eo_obj_description = self._attrs_map[key]
            eo_obj = self._get_eo_obj(eo_obj_description)
            return eo_obj.attrs

        if not key.endswith("/"):
            if key in self._data_map or key in self._short_names_map:
                if key not in self._data_map:
                    key = self._short_names_map[key]
                eo_obj_description = self._data_map[key]
                eo_obj = self._get_eo_obj(eo_obj_description)
                if eo_obj is not None:
                    if isinstance(eo_obj, EOVariable):
                        return self._eov_assign_coords(eo_obj)
                    else:
                        return eo_obj
                else:
                    return None
            else:
                # TBD put a warning that the key is not known in the map
                return None
        else:
            # we do not support group get
            return None

    def open(
        self,
        mode: str = "r",
        **kwargs: Any,
    ) -> "EOProductStore":
        # this part should be replaced by mapping finding

        mapping_manager = EOPFMappingManager()
        self._mapping = mapping_manager.get_map(self.url)
        self._accessor_factory = EOAccessorFactory()
        self._attrs_map = dict()
        self._data_map = dict()
        self._short_names_map = dict()
        self._coords_list = list()

        for eo_obj_description in self._mapping["data_mapping"]:
            if ":" in eo_obj_description["source_path"]:
                file_path, _ = eo_obj_description["source_path"].split(":")
            else:
                file_path = eo_obj_description["source_path"]

            # if self._mapping["recognition"]["product_type"] in [
            #     "S02MSIL1C",
            #     "S02MSIL2A",
            #     "S01SSMOCN",
            #     "S01SIWOCN",
            #     "S01SIWSLC",
            # ]:
            #     file_path = self.url.find(file_path)[0].path
            # else:
            #     file_path = self.url.path + "/" + file_path

            target_path = eo_obj_description["target_path"]
            if target_path.startswith("attrs:"):
                self._attrs_map[target_path] = eo_obj_description
            elif "coordinates" in target_path:
                self._coords_list.append(eo_obj_description)
            else:
                self._data_map[target_path] = eo_obj_description
                self._short_names_map[eo_obj_description["short_name"]] = target_path

        self._is_open = True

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

    def load(self, name: str = "", **kwargs) -> EOProduct:
        if not self._is_loaded:
            self.open()

        attrs: Dict[str, Any] = dict()
        for key in self._attrs_map.keys():
            cur_attr = self.__getitem__(key)
            _ = self._merge_dict_attrs(attrs, cur_attr)

        self._eop = EOProduct(
            name=name,
            attrs=attrs,
            type=self._mapping["recognition"]["product_type"],
            mapping_factory=None,
            **kwargs,
        )
        for var_path in self.iter(""):
            if var_path not in self._eop:
                eov = self.__getitem__(var_path)
            if eov is not None:
                self._eop.add_variable(
                    var_path,
                    eov._data,
                )

        self._is_loaded = True
        return self._eop

    def __len__(self) -> int:
        return super().__len__()

    def is_group(self, path: str) -> bool:
        return super().is_group(path)

    def is_variable(self, path: str) -> bool:
        return super().is_variable(path)

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any]) -> None:
        return super().write_attrs(group_path, attrs)

    def __setitem__(self, __key: str, __value: EOObject) -> None:
        return super().__setitem__(__key, __value)

    def iter(self, path: str) -> Iterator[str]:
        for data_var in self._data_map:
            yield data_var


@EOStoreFactory.register_store("xarray_store")
class XarrayStore(EOProductStore):
    from numcodecs import Blosc

    DEFAULT_COMPRESSION_ALGORITHM = "zstd"
    DEFAULT_COMPRESSION_LEVEL = 3
    DEFAULT_SHUFFLE = Blosc.BITSHUFFLE
    DEFAULT_COMPRESSOR = Blosc(
        cname=DEFAULT_COMPRESSION_ALGORITHM,
        clevel=DEFAULT_COMPRESSION_LEVEL,
        shuffle=DEFAULT_SHUFFLE,
    )
    DEFAULT_ZARR_EXTENSION = ".zarr"

    def __init__(self, url: str | AnyPath, *args: Any, **kwargs: dict[str, Any]) -> None:
        """
        Initializes the XarrayStore

        Parameters
        ----------
        url: str|AnyPath
            file system path to a product
        args:
            None
        kwargs:
            None

        Raises
        -------

        Returns
        -------
        """
        if isinstance(url, str):
            self.url: AnyPath = AnyPath(url, **kwargs)
        else:
            self.url = url
        self._status: StorageStatus = StorageStatus.CLOSE
        self._is_loaded: bool = False
        self._delayed_list: list[Delayed] = list()
        self._eop: Optional[EOProduct] = None
        self._mapping: Dict[str, Any] = {}
        self._short_names_map: Dict[str, str] = {}
        self._delayed_writing: bool = True
        self._compressor: Any = None
        self._mode: OpeningMode = OpeningMode.OPEN
        self._read_zarr_kwargs: dict[str, Any] = dict()
        self._write_zarr_kwargs: dict[str, Any] = dict()
        self._eov_kwargs: dict[str, Any] = dict()

    def __getitem__(self, key: str) -> "EOObject":
        """
        Retrieves an EOVariable

        Parameters
        ----------
        key: str
            a EOProduct path as str

        Raises
        -------
        StoreNotOpenError
        EOGroupReadError
        EOVariableReadError

        Returns
        -------
        EOObject
        """
        if self._status == StorageStatus.CLOSE:
            raise StoreNotOpenError()

        if self._mode != OpeningMode.OPEN:
            warn(
                f"Functionality available only in mode: {OpeningMode.OPEN} not it current mode: {self._mode}",
                XarrayStoreWarning,
            )
            return EOVariable("")

        if key.endswith("/"):
            # with open only eov can be retrieved
            pass

        if key in self._short_names_map:
            key = self._short_names_map[key]

        var_zarray_fspath = self.url / key / ".zarray"
        var_eopath = PurePosixPath(key)
        var_name = var_eopath.name
        group_eopath = var_eopath.parent
        group_fspath = self.url / str(group_eopath)

        if not group_fspath.exists():
            raise EOGroupReadError(f"EOGroup {group_fspath.path} does not exist")

        if not var_zarray_fspath.exists():
            warn(
                f"Only EOVariables can be retrieved",
                XarrayStoreWarning,
            )
            return EOVariable("")

        try:
            ds = open_zarr(group_fspath.path, **self._read_zarr_kwargs)
            eo_obj: EOObject = EOVariable(
                name=var_name,
                data=ds[var_name],
                attrs=ds[var_name].attrs,
                **self._eov_kwargs,
            )
            ds.close()
        except Exception as err:
            raise EOVariableReadError(f"EOGroup {group_fspath.path} does not exist: {err}")

        return eo_obj

    def open(
        self,
        mode: OpeningMode = OpeningMode.OPEN,
        delayed_writing: bool = True,
        mapping_manager: EOMappingManager = EOPFMappingManager(),
        chunking: Optional[dict[str, Any]] = None,
        compressor: Any = DEFAULT_COMPRESSOR,
        **kwargs: Any,
    ) -> "EOProductStore":
        """
        Opens the store

        Parameters
        ----------
        mode: OpeningMode
            default OPEN
        delayed_writing: bool
            default True
        mapping_manager: EOMappingManager
            default EOPFMappingManager
        chunking: Optional[dict]
            chunking to be used upon reading
        compressor: ANY
            default DEFAULT_COMPRESSOR
        kwargs:
            read_zarr_kwargs: Xarray open_zarr kwargs
            write_zarr_kwargs: Xarray Dataset to_zarr kwargs

        Raises
        -------
        StoreInvalidMode

        Returns
        -------
        EOProductStore
        """
        if self._status == StorageStatus.OPEN:
            warn("Store was already opened", AlreadyOpen)
            return self

        self._mode = mode

        if mode in [OpeningMode.OPEN]:
            # in order to use the short names we have to retrieve the mapping
            self._chunking = chunking
            map = mapping_manager.get_map(self.url)
            if map is not None:
                self._mapping = map
                for eo_obj_description in map["data_mapping"]:
                    var_path = eo_obj_description["target_path"]
                    if ("coordinates" not in var_path) and ("attrs:" not in var_path):
                        self._short_names_map[eo_obj_description["short_name"]] = var_path

            # get xarray open_zarr kwargs
            if "open_zarr_kwargs" in kwargs:
                self._read_zarr_kwargs = kwargs.pop("open_zarr_kwargs")

            # get EOVariable kwargs
            if "eov_kwargs" in kwargs:
                self._eov_kwargs = kwargs.pop("eov_kwargs")

        elif mode in [OpeningMode.CREATE]:
            self._delayed_writing = delayed_writing
            self._compressor = compressor

            # get xarray to_zarr kwargs
            if "to_zarr_kwargs" in kwargs:
                self._write_zarr_kwargs = kwargs.pop("to_zarr_kwargs")

        else:
            raise StoreInvalidMode(f"{mode}")

        self._status = StorageStatus.OPEN

        return self

    def close(self) -> None:
        """
        Closes the store
        """
        if self._status == StorageStatus.CLOSE:
            warn("Store already closed", AlreadyClose)

        self._mode = OpeningMode.OPEN
        self._compressor = None
        self._delayed_writing = True
        self._is_loaded = False
        self._delayed_list = []
        self._mapping = {}
        self._short_names_map = {}
        self._chunking = {}
        self._read_zarr_kwargs = {}
        self._write_zarr_kwargs = {}
        self._eov_kwargs = {}
        if isinstance(self._eop, EOProduct):
            self._eop.close()

        self._status = StorageStatus.CLOSE

    def load(self, name: str = "", **kwargs: Any) -> Optional[EOProduct]:
        """
        Creates and returns an EOProduct

        Parameters
        ----------
        name: str
            Name of the EOProduct
        kwargs:
            eop_kwargs: EOProduct init kwargs
            eov_kwargs: EOVariable init kwargs

        Raises
        -------
        StoreNotOpenError
        StoreLoadFailure

        Returns
        -------
        Optional[EOProduct]
        """
        if self._status == StorageStatus.CLOSE:
            raise StoreNotOpenError()

        if self._mode != OpeningMode.OPEN:
            warn(
                f"Functionality available only in mode: {OpeningMode.OPEN} not it current mode: {self._mode}",
                XarrayStoreWarning,
            )
            return None

        if self._is_loaded:
            return self._eop

        # get EOProduct kwargs
        if "eop_kwargs" in kwargs:
            eop_kwargs = kwargs.pop("eop_kwargs")
            if "mapping_factory" in eop_kwargs:
                eop_mapping_factory = eop_kwargs["mapping_factory"]
        else:
            eop_mapping_factory = EOMappingFactory()
            eop_kwargs = dict()

        try:
            # read EOProduct attrs
            ds = open_zarr(self.url.path, **self._read_zarr_kwargs)
            eop_attrs = ds.attrs
            ds.close()

            # create EOProduct
            if len(self._mapping) > 0:
                type = self._mapping["recognition"]["product_type"]
            else:
                type = ""

            # create EOProduct
            self._eop = EOProduct(
                name=name,
                attrs=eop_attrs,
                type=type,
                mapping_factory=eop_mapping_factory,
                **eop_kwargs,
            )

            # iterate over each group and add groups/eovariable
            for group in self._iter_groups():
                group_fspath = AnyPath(group)
                ds = open_zarr(group_fspath.path, **self._read_zarr_kwargs)
                group_eopath = PurePosixPath(group_fspath.relpath(self.url))
                self._eop.add_group(name=str(group_eopath), attrs=ds.attrs)
                # iterate over all variables in dataset, including the coordinates
                for var_name in ds:
                    var_eopath = group_eopath / var_name
                    self._eop.add_variable(var_eopath, ds[var_name], **self._eov_kwargs)
                ds.close()

        except Exception as err:
            raise StoreLoadFailure(f"{err}")

        self._is_loaded = True
        return self._eop

    def _iter_groups(self) -> Iterator[str]:
        """
        Iterates over folders on disk and returns the paths to those representing groups as string

        Returns
        -------
        Iterator[str]
        """
        for cur_path, _, files in self.url._fs.walk(self.url.path):
            if cur_path != self.url.path:
                if ".zgroup" in files:
                    yield cur_path

    def _write_eog(self, group_fspath: AnyPath, eo_obj: EOGroup | EOProduct) -> None:
        """
        Creates and returns an EOProduct

        Parameters
        ----------
        group_fspath: Path
            group path inside the product
        eo_obj: EOObject
            EOObject to be written

        Raises
        -------
        StoreWriteFailure
        """
        data_vars: dict[str, Any] = dict()
        coords_vars: dict[str, Any] = dict()

        try:
            # building data and coordinates dict
            for var_name, var in eo_obj.variables:
                data_vars[var_name] = var._data
                for coord_name in var._data.coords:
                    if coord_name not in coords_vars:
                        coords_vars[str(coord_name)] = var._data.coords[str(coord_name)]

            # create xarray dataset with data and coords
            ds = Dataset(data_vars=data_vars, coords=coords_vars, attrs=eo_obj.attrs)

            # create writing or delayed objects
            encoding = {var_name: {"compressor": self._compressor} for var_name in ds.variables}
            if self._delayed_writing:
                delayed_zarr = delayed(
                    ds.to_zarr(
                        store=group_fspath.path,
                        group=eo_obj.name,
                        encoding=encoding,
                        **self._write_zarr_kwargs,
                    ),
                )
                self._delayed_list.append(delayed_zarr)
            else:
                ds.to_zarr(store=group_fspath.path, group=eo_obj.name, encoding=encoding, **self._write_zarr_kwargs)
            ds.close()
        except Exception as err:
            raise StoreWriteFailure(f"{err}")

        # recursiverly write sub_groups
        for _, sub_group in eo_obj.groups:
            sub_group_path = group_fspath / eo_obj.name
            self._write_eog(sub_group_path, sub_group)

    def __setitem__(self, __key: str, __value: EOObject) -> None:
        """
        Writes and EOProduct/EOGroup to disk

        Parameters
        ----------
        __key: str
            group path inside the product
        __value: EOObject
            EOObject to be written

        Raises
        -------
        StoreWriteFailure
        """
        if self._mode != OpeningMode.CREATE:
            warn(
                f"Functionality available only in mode: {OpeningMode.CREATE} not it current mode: {self._mode}",
                XarrayStoreWarning,
            )
            return

        self._delayed_list = []
        if isinstance(__value, EOProduct):
            if __key == "":
                product_name = __value.get_default_file_name_no_extension()
                product_name_with_extension = product_name + self.DEFAULT_ZARR_EXTENSION
                group_fspath: AnyPath = self.url / product_name_with_extension
                group_fspath.mkdir()
            else:
                group_fspath = self.url
            self._write_eog(group_fspath, __value)
        elif isinstance(__value, EOGroup):
            if __key != "":
                group_fspath = self.url / __key
            else:
                group_fspath = self.url
            self._write_eog(group_fspath, __value)
        else:
            warn("Only EOProducts and EOGroups can be written", XarrayStoreWarning)

        if self._delayed_writing:
            compute(self._delayed_list)
            self._delayed_list = []

    @property
    def status(self) -> StorageStatus:
        """
        Retrieve the current status (open or close) of this store

        Returns
        -------
        StorageStatus
        """
        return self._status

    @property
    def mode(self) -> OpeningMode:
        """
        Retrieve the current mode
        Returns
        -------
        StorageStatus
        """
        return self._mode

    def _zgroup_exists(self, path: str) -> bool:
        """
        Check if the path has a file .zgroup

        Parameters
        ----------
        path: Path
            path inside the product

        Returns
        -------
        bool
        """
        zgroup_fspath: AnyPath = self.url / path / ".zgroup"
        if zgroup_fspath.exists():
            return True
        else:
            return False

    def is_group(self, path: str) -> bool:
        """
        Check if the path coresponds to an EOGroup

        Parameters
        ----------
        path: Path
            path inside the product

        Returns
        -------
        bool
        """
        if self._status == StorageStatus.CLOSE:
            raise StoreNotOpenError()

        if self._mode != OpeningMode.OPEN:
            warn(
                f"Functionality available only in mode: {OpeningMode.OPEN} not it current mode: {self._mode}",
                XarrayStoreWarning,
            )
            return False

        if self._zgroup_exists(path):
            return True
        else:
            return False

    def is_variable(self, path: str) -> bool:
        """
        Check if the path coresponds to an EOVariable

        Parameters
        ----------
        path: Path
            path inside the product

        Returns
        -------
        bool
        """
        if self._status == StorageStatus.CLOSE:
            raise StoreNotOpenError()

        if self._mode != OpeningMode.OPEN:
            warn(
                f"Functionality available only in mode: {OpeningMode.OPEN} not it current mode: {self._mode}",
                XarrayStoreWarning,
            )
            return False

        if not self._zgroup_exists(path):
            return True
        else:
            return False

    def iter(self, path: str = "") -> Iterator[str]:
        """No functionality"""
        yield ""

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any]) -> None:
        """No functionality"""
        return super().write_attrs(group_path, attrs)

    def __len__(self) -> int:
        """No functionality"""
        return super().__len__()
