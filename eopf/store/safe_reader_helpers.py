import importlib
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Tuple, Union

from xarray import DataArray, Dataset, DataTree

from eopf.accessor import EOAccessor, EOAccessorRegistry
from eopf.accessor.abstract import AccessorStatus
from eopf.common.file_utils import AnyPath
from eopf.exceptions.errors import AccessorInitError, StoreOpenFailure
from eopf.store.mapping_manager import EOPFAbstractMappingManager


class EOSafeReaderAccessorHandler:
    """ """

    def __init__(self) -> None:
        self._accessor_factory = EOAccessorRegistry()
        self._accessors_cache: dict[int, EOAccessor] = {}
        self._accessors_data_cache: dict[int, Union[DataArray | Dataset]] = {}

    def close_accessors(self) -> None:
        """
        Closes all open accessors in the accessors cache.

        This method iterates through all accessors in the accessors cache
        and closes any accessor that is currently in an open status.

        Returns:
            None
        """
        for _, accessor in self._accessors_cache.items():
            if accessor.status is AccessorStatus.OPEN:
                accessor.close()
        self._accessors_cache = {}
        self._accessors_data_cache = {}

    def get_accessor(
        self,
        accessor_config: Dict[str, Any],
        accessor_id: str,
        product_file_path: AnyPath,
    ) -> Tuple[EOAccessor, Dict[str, Any], bool]:
        """
        Get the accessor and the corresponding dynamic config
        Parameters
        ----------
        accessor_config
        accessor_id
        product_file_path

        Returns
        -------

        """
        # determine the accessor to be used
        accessor_class = self._accessor_factory.get_accessor_class(
            file_path=product_file_path.path,
            accessor_id=accessor_id,
        )
        # init the accessor
        accessor_config, dynamic_params = accessor_class.trim_params(accessor_config)
        accessor_key = hash(str(product_file_path) + str(accessor_class) + str(sorted(accessor_config.items())))
        if accessor_key not in self._accessors_cache:
            try:
                accessor = accessor_class(product_file_path, **accessor_config)
            except Exception as err:
                raise AccessorInitError(f"{err}") from err
            accessor.open(**{**accessor_config, **dynamic_params})
            self._accessors_cache[accessor_key] = accessor
            return accessor, dynamic_params, False
        accessor = self._accessors_cache[accessor_key]
        return accessor, dynamic_params, True

    def get_accessor_data(
        self,
        accessor: EOAccessor,
        dynamic_params: dict[str, Any],
        eo_obj_description: dict[str, Any],
        file_path: str,
        var_path: Any,
    ) -> Union[DataArray, Dataset]:
        """
        Extract the data from the accessor and apply post modification
        Parameters
        ----------
        accessor
        dynamic_params : parameters for accessor that need to be given for each data extraction.
                        See EOAccessor.trim_params
        eo_obj_description
        file_path
        var_path

        Returns
        -------

        """
        data_key = hash(
            str(accessor.__class__)
            + str(dynamic_params.items())
            + str(eo_obj_description.items())
            + str(file_path)
            + str(var_path),
        )
        if data_key in self._accessors_data_cache:
            return self._accessors_data_cache[data_key]

        eo_obj: Union[DataArray | Dataset] = accessor.get_data(var_path, **dynamic_params)

        # remove legacy coords from data
        if isinstance(eo_obj, DataArray):
            if len(eo_obj.coords) > 0:
                # we should drop all coordinates, however as reported
                # in issue 555 drop does not really drop legacy coords
                eo_obj = DataArray(data=eo_obj.data)
        self._accessors_data_cache[data_key] = eo_obj
        return eo_obj


class EODataTreeSafeInit(ABC):
    """
    Init class abstract to fill the init_function section in the mappings

    .. code-block:: JSON
      :emphasize-lines: 6,7,8

        {
                "recognition": {
                    "filename_pattern": "test_product.SEN3",
                    "product_type": "new_product_type"
                },
                "init_function": {
                    "module" : "tests.store.fake_init_function",
                    "class" : "default_init_function"
                },
                "finalize_function": {
                    "module" : "tests.store.fake_init_function",
                    "function" : "default_finalize_function"
                },
                "data_mapping": [
                    ]
        }

    """

    @abstractmethod
    def init(
        self,
        url: AnyPath,
        name: str,
        attrs: Dict[str, Any],
        product_type: str,
        processing_version: str,
        mapping: Optional[dict[str, Any]],
        mapping_manager: EOPFAbstractMappingManager,
        **eop_kwargs: Any,
    ) -> DataTree:
        """

        Parameters
        ----------
        url : AnyPath, path to the product on disc
        name : name of the product
        attrs : attribute dict loaded from the attr section in the mapping
        product_type : product type
        processing_version : processing version
        mapping : Optional[dict[str, Any]] origin mapping
        mapping_manager : EOPFMappingManager
        eop_kwargs : other kwargs passed to the load call in eop_kwargs

        Returns
        -------
        A datatree
        """


class EODataTreeSafeFinalize(ABC):
    """
    Finalize class abstract to fill the finalize_function section in the mappings

    .. code-block:: JSON
      :emphasize-lines: 10,11,12

        {
                "recognition": {
                    "filename_pattern": "test_product.SEN3",
                    "product_type": "new_product_type"
                },
                "init_function": {
                    "module" : "tests.store.fake_init_function",
                    "class" : "default_init_function"
                },
                "finalize_function": {
                    "module" : "tests.store.fake_init_function",
                    "function" : "default_finalize_function"
                },
                "data_mapping": {
                }
        }

    """

    @abstractmethod
    def finalize(
        self,
        eop: DataTree,
        url: AnyPath,
        mapping: Optional[dict[str, Any]],
        mapping_manager: EOPFAbstractMappingManager,
        **eop_kwargs: Any,
    ) -> DataTree:
        """

        Parameters
        ----------
        eop: DataTree input eoproduct to finalize
        url : AnyPath, path to the product on disc
        mapping : Optional[dict[str, Any]] origin mapping
        mapping_manager : EOPFMappingManager
        eop_kwargs : other kwargs passed to the load call in eop_kwargs

        Returns
        -------
        DataTree
        """


def get_init_function(mapping: dict[str, Any] | None) -> None | EODataTreeSafeInit:
    # detect eo init function
    if mapping is not None and "init_function" in mapping:
        module_name: str = mapping["init_function"]["module"]
        # python function to import from the module
        class_name: str = mapping["init_function"]["class"]
        try:
            module = importlib.import_module(module_name)
            try:
                init_class = getattr(module, class_name)
            except AttributeError as exc:
                raise StoreOpenFailure(
                    f"Class {class_name} not found in module {module_name} for init function",
                ) from exc
        except (
            ImportError,
            ModuleNotFoundError,
            SyntaxError,
            AttributeError,
            PermissionError,
            ValueError,
            TypeError,
            OSError,
            NameError,
        ) as e:
            raise StoreOpenFailure(f"Error while importing module {module_name} : {type(e)} {e}") from e
        if not issubclass(init_class, EODataTreeSafeInit):
            raise StoreOpenFailure(f"{init_class} is not implementing EODataTreeSafeInit")

        return init_class()
    return None


def get_finalize_function(
    mapping: dict[str, Any] | None,
) -> None | EODataTreeSafeFinalize:
    # detect eo finalize function
    if mapping is not None and "finalize_function" in mapping:
        module_name = mapping["finalize_function"]["module"]
        # python function to import from the module
        class_name = mapping["finalize_function"]["class"]
        try:
            module = importlib.import_module(module_name)
            try:
                finalize_class = getattr(module, class_name)
            except AttributeError as exc:
                raise StoreOpenFailure(
                    f"Class {class_name} not found in module {module_name} for finalize function",
                ) from exc
        except (
            ImportError,
            ModuleNotFoundError,
            SyntaxError,
            AttributeError,
            PermissionError,
            ValueError,
            TypeError,
            OSError,
            NameError,
        ) as e:
            raise StoreOpenFailure(f"Error while importing module {module_name} : {type(e)} {e}") from e
        if not issubclass(finalize_class, EODataTreeSafeFinalize):
            raise StoreOpenFailure(f"{finalize_class} is not implementing EODataTreeSafeFinalize")
        return finalize_class()
    return None


def load_external_accessors(mapping: dict[str, Any]) -> None:
    # load external eoaccessor
    if mapping is not None and "external_accessors" in mapping:
        external_accessors: list[dict[str, str]] = mapping["external_accessors"]
        for ext_accessor in external_accessors:
            module_name: str = ext_accessor["module"]
            # python function to import from the module
            class_name: str = ext_accessor["class"]
            try:
                module = importlib.import_module(module_name)
                try:
                    accessor_class = getattr(module, class_name)
                except AttributeError as exc:
                    raise StoreOpenFailure(
                        f"Class {class_name} not found in module {module_name} for external accessors function",
                    ) from exc
            except (
                ImportError,
                ModuleNotFoundError,
                SyntaxError,
                AttributeError,
                PermissionError,
                ValueError,
                TypeError,
                OSError,
                NameError,
            ) as e:
                raise StoreOpenFailure(f"Error while importing module {module_name} : {type(e)} {e}") from e
            if not issubclass(accessor_class, EOAccessor):
                raise StoreOpenFailure(f"{accessor_class} is not implementing EOAccessor")
