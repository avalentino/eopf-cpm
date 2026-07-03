"""Helpers for SAFE reader initialization, finalization, and extension loading."""

import importlib
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from xarray import DataTree


from eopf.accessor import EOAccessor
from eopf.common.file_utils import AnyPath
from eopf.exceptions.errors import StoreOpenFailure
from eopf.store.mapping_manager import EOPFMappingManager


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
        mapping_manager: EOPFMappingManager,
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
        mapping_manager: EOPFMappingManager,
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
    """Instantiate the SAFE init function configured in a mapping."""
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
    """Instantiate the SAFE finalize function configured in a mapping."""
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
    """Import external accessor modules declared in a mapping."""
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


def remove_ds_elem_with_empty_dims(ds: Any) -> Any:
    """ "
    Removes DataSet elements, variables and coordinates, that have 0 dimensions.
    Xarray zarr writer does not allow data with 0 dimensions to be written.
    """
    # remove variables with dimensions 0
    for k, v in ds.items():
        if 0 in v.data.shape:
            ds = ds.drop_vars(k)
    # remove coords with dimension 0
    for k, v in ds.coords.items():
        if 0 in v.data.shape:
            ds = ds.drop_vars(k)

    return ds


def clean_dtree(dtree: DataTree) -> DataTree:
    """Cleans a DataTee from non-standard data"""
    return dtree.map_over_datasets(remove_ds_elem_with_empty_dims)
