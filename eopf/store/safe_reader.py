#
# Copyright 2026 CS - SOPRA STERIA
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""
safe.py

EOSafeStore implementation

"""

import copy
import logging
import os
from collections.abc import Hashable, MutableMapping
from pathlib import Path
from re import match
from typing import (
    Any,
    Callable,
    Dict,
    Optional,
    Tuple,
    Union,
)

from xarray import DataArray, Dataset, DataTree

from eopf.accessor import EOAccessor, EOAccessorRegistry
from eopf.accessor.abstract import AccessorStatus
from eopf.common.constants import (
    EOCONTAINER_CATEGORY,
    EOPRODUCT_CATEGORY,
    NO_PATH_MATCH,
)
from eopf.common.file_utils import AnyPath
from eopf.common.functions_utils import deep_merge_dicts
from eopf.common.xarray_utils import NONE_Array, is_None_Array
from eopf.exceptions import InvalidProductError

# Warning : do not remove this is the factory registry mechanism
from eopf.exceptions.errors import (
    AccessorInitError,
    AccessorOpenError,
    AccessorRetrieveError,
    EOStoreInvalidRequestError,
    EOVariableAssignCoordsError,
    MappingDefinitionError,
    MappingMissingError,
    StoreLoadFailure,
    StoreOpenFailure,
    StoreReadFailure,
)
from eopf.exceptions.warnings import EOSafeStoreWarning, MappingMissingDimensionsWarning
from eopf.product.product_convention_provider import get_product_convention
from eopf.product.product_stac_convention import StacProductConvention
from eopf.product.utils.dtree_transformers_utils import (
    transformation_apply_spacing,
    transformation_astype,
    transformation_attributes,
    transformation_dimensions,
    transformation_dopplerTime,
    transformation_expand_dims,
    transformation_mask_and_scale_attributes,
    transformation_pack_bits,
    transformation_rechunk,
    transformation_squeeze,
    transformation_sub_array,
    transformation_transpose,
)
from eopf.product.versioning import get_version_info
from eopf.store.abstract import EOReader
from eopf.store.constants import SAFE_EXTENSIONS
from eopf.store.mapping_manager import EOPFMappingManager
from eopf.store.reader_registry import EOReaderRegistry
from eopf.store.safe_reader_helpers import (
    EODataTreeSafeFinalize,
    EODataTreeSafeInit,
    get_finalize_function,
    get_init_function,
    load_external_accessors,
    clean_dtree,
)

logger = logging.getLogger(__name__)

TARGET_PATH_SEPARATOR = ":"
EO_PATH_SEPARATOR = "/"
COORDS_TAG = f"coords{TARGET_PATH_SEPARATOR}"
ATTRS_TAG = "attrs:"
COORDS_WITH_NAMESPACE_PATTERN = rf"^{COORDS_TAG}(\w+){TARGET_PATH_SEPARATOR}(\w+)$"
COORDS_WITHOUT_NAMESPACE_PATTERN = rf"^{COORDS_TAG}(\w+)$"
DEFAULT_COORDS_NAMESPACE = "global"
EO_OBJ_DESCRIPTION_COORDS_NAMESPACE = "coords_namespace"
ATTRS_TARGET_PATH_PATTERN = rf"^{ATTRS_TAG}([\w\./]+){TARGET_PATH_SEPARATOR}([\w+\./]+)$"
DEFAULT_ATTRS_TARGET = "/"
ATTRS_DICT_TOP_LEVEL_IDENTIFIER = "/"
DICT_PATH_DELIMITER = "/"


@EOReaderRegistry.register("safe")
class EODataTreeSafeReader(EOReader):
    """
    EOSafeStore implementation
    """

    EXTENSION = ".SAFE"
    DEFAULT_TRANSFORMERS_LIST: list[
        tuple[str, Callable[[Union[DataArray | Dataset], Any], Union[DataArray | Dataset]]]
    ] = [
        ("doppler_time", transformation_dopplerTime),
        ("attributes", transformation_attributes),
        ("mask_and_scale", transformation_mask_and_scale_attributes),
        ("astype", transformation_astype),
        ("sub_array", transformation_sub_array),
        ("pack_bits", transformation_pack_bits),
        ("transpose", transformation_transpose),
        ("squeeze", transformation_squeeze),
        ("spacing", transformation_apply_spacing),
        (
            "dimensions",
            transformation_dimensions,
        ),  # dimensions should be after dimension dependant tranfo
        (
            "rechunk",
            transformation_rechunk,
        ),  # rechunk should be after dimensions since it matches on the new dimensions
    ]
    DEFAULT_REVERSE_TRANSFORMERS_LIST: list[
        tuple[str, Callable[[Union[DataArray | Dataset], Any], Union[DataArray | Dataset]]]
    ] = [
        ("transpose", transformation_transpose),
        ("expand_dims", transformation_expand_dims),
        (
            "dimensions",
            transformation_dimensions,
        ),  # dimensions should be after dimension dependant tranfo
    ]

    def __init__(self) -> None:
        """
        Initializes the EODataTreeSafeReader internal state

        Parameters
        ----------

        Raises
        -------

        Returns
        -------
        """

        self._original_url: Optional[AnyPath] = None
        self._accessor_registry = EOAccessorRegistry()
        self._mapping: Optional[dict[str, Any]] = None
        self._attrs_map: dict[str, dict[str, Any]] = {}
        self._data_map: dict[str, Any] = {}
        self._coords_dict: dict[str, list[Any]] = {DEFAULT_COORDS_NAMESPACE: []}
        self._accessors_cache: dict[int, EOAccessor] = {}
        self._accessors_data_cache: dict[int, Union[DataArray | Dataset]] = {}
        self._eo_init_function: Optional[EODataTreeSafeInit] = None
        self._eo_finalize_function: Optional[EODataTreeSafeFinalize] = None
        self._url: Optional[AnyPath] = None

    def __reset(self) -> None:
        """
        Resets the internal state of the EODataTreeSafeReader internal state.
        Returns
        -------

        """
        self.close_accessors()
        self._original_url = None
        self._mapping = None
        self._attrs_map = {}
        self._data_map = {}
        self._coords_dict = {DEFAULT_COORDS_NAMESPACE: []}
        self._accessors_cache = {}
        self._accessors_data_cache = {}
        self._eo_init_function = None
        self._eo_finalize_function = None
        self._url = None

    def open_datatree(
        self,
        filename_or_obj: str | Path | Any,
        *,
        mapping_path: Path | str | None = "default",
        mapping_manager: EOPFMappingManager | None = None,
        name: str | None = None,
        metadata_only: bool = False,
        storage_options: dict[str, Any] | None = None,
        init_eop_kwargs: dict[str, Any] | None = None,
        finalize_eop_kwargs: dict[str, Any] | None = None,
        processing_version: str | None = None,
        mapping_version: str | None = None,
        **kwargs: Any,
    ) -> DataTree:
        """
        Open a SAFE-like product and load it as an xarray DataTree.

        This method resolves the appropriate mapping for the input product,
        initializes the root DataTree, populates it with metadata and,
        unless ``metadata_only`` is enabled, loads mapped variables and
        applies configured transformations. Optional initialization and
        finalization hooks declared by the mapping are executed when present.

        Parameters
        ----------
        filename_or_obj : str | Path | Any
            Path to the product to open. Supported inputs typically include
            SAFE or SEN3 products such as ``.SAFE``, ``.SAFE.zip``,
            ``.SEN3``, or ``.SEN3.zip``.
        mapping_path : Path | str | None, optional
            Path used to initialize an internal ``EOPFMappingManager`` when
            ``mapping_manager`` is not provided. The default is ``"default"``.

            If set to ``None``, a fully configured ``mapping_manager`` must
            be supplied.
        mapping_manager : EOPFMappingManager | None, optional
            Mapping manager used to resolve and parse mappings for the input
            product. When provided, it takes precedence over ``mapping_path``.
        name : str | None, optional
            Name of the returned root DataTree. If omitted, the name is
            derived from the input product path.
        metadata_only : bool, optional
            If ``True``, only metadata and structure are loaded. Data
            variables are not read. Default is ``False``.
        storage_options : dict[str, Any] | None, optional
            Extra keyword arguments forwarded to ``AnyPath.cast`` when
            resolving the input path.
        init_eop_kwargs : dict[str, Any] | None, optional
            Additional keyword arguments passed to the mapping-defined
            initialization hook, if present.
        finalize_eop_kwargs : dict[str, Any] | None, optional
            Additional keyword arguments passed to the mapping-defined
            finalization hook, if present.
        processing_version : str | None, optional
            Explicit processing version used during mapping resolution. If not
            provided, compatibility is determined automatically.
        mapping_version : str | None, optional
            Explicit mapping version to load. If not provided, the mapping
            manager selects the most appropriate version.
        **kwargs : Any
            Reserved for future extensions.

        Returns
        -------
        DataTree
            The loaded product as a DataTree enriched with CPM metadata.

        Raises
        ------
        ValueError
            If ``mapping_path`` is ``None`` and no ``mapping_manager`` is
            provided.
        StoreReadFailure
            If the product cannot be opened by this reader or if loading
            fails.
        """
        self._assert_stac_product_convention()
        if mapping_path is None and mapping_manager is None:
            raise ValueError("mapping_path cannot be None when mapping_manager is not provided")

        if not self.guess_can_open(filename_or_obj):
            raise StoreReadFailure(f"EOSafeStore can not read product at: {filename_or_obj}")
        try:
            self.__reset()
            mapping_manager = mapping_manager or EOPFMappingManager(mapping_path=mapping_path)
            self._prepare_open_inputs(
                filename_or_obj=filename_or_obj,
                mapping_manager=mapping_manager,
                processing_version=processing_version,
                mapping_version=mapping_version,
                storage_options=storage_options,
            )
            resolved_name = self._resolve_root_name(name)
            root = self._build_loaded_root(
                mapping_manager=mapping_manager,
                metadata_only=metadata_only,
                name=resolved_name,
                init_eop_kwargs=init_eop_kwargs,
            )
            dtree = self._finalize_loaded_root(
                root=root,
                mapping_manager=mapping_manager,
                finalize_eop_kwargs=finalize_eop_kwargs,
            )
            return clean_dtree(dtree)
        except Exception as err:
            raise StoreLoadFailure(f"{err}") from err
        finally:
            try:
                self.__reset()
            except Exception as cleanup_err:
                logger.warning(f"Cleanup failed during open_datatree: {cleanup_err}")

    def _assert_stac_product_convention(self) -> type[StacProductConvention]:

        convention = get_product_convention()
        if not issubclass(convention, StacProductConvention):
            raise StoreLoadFailure(
                "EOSafeStore requires StacProductConvention; configure it before calling open_datatree()",
            )
        return convention

    def _prepare_open_inputs(
        self,
        filename_or_obj: str | Path | Any,
        mapping_manager: EOPFMappingManager,
        processing_version: str | None,
        mapping_version: str | None,
        storage_options: dict[str, Any] | None,
    ) -> None:
        """Initialize URL and mapping state before loading a SAFE product."""
        storage_options = storage_options or {}
        self._url = AnyPath.cast(filename_or_obj, **storage_options)

        if not self.url.exists():
            raise FileNotFoundError("{self.url} does not exist")

        self._initialize_mapping(mapping_manager, processing_version, mapping_version)

    def _resolve_root_name(self, name: str | None) -> str:
        """Return the requested root name or derive it from the input path."""
        if name is not None:
            return name
        return os.path.splitext(self.url.basename)[0]

    def _build_loaded_root(
        self,
        mapping_manager: EOPFMappingManager,
        metadata_only: bool,
        name: str,
        init_eop_kwargs: dict[str, Any] | None,
    ) -> DataTree:
        """Create the root object and populate it from the mapping."""
        init_eop_kwargs = init_eop_kwargs or {}
        processing_version, product_type, _ = self._resolve_type_version()
        logger.info(f"Found product type : {product_type} with processing version: {processing_version}")

        root = self._initialize_root(
            init_eop_kwargs,
            mapping_manager,
            metadata_only,
            name,
            processing_version,
            product_type,
        )
        if root is None:
            raise StoreLoadFailure(
                "The root must be an EOContainer or EOProduct and specified in other_metadata/eopf_category",
            )

        return self.__load_fill_root(
            root,
            metadata_only,
            processing_version,
            product_type,
        )

    def _finalize_loaded_root(
        self,
        root: DataTree,
        mapping_manager: EOPFMappingManager,
        finalize_eop_kwargs: dict[str, Any] | None,
    ) -> DataTree:
        """Finalize the loaded root and attach versioning metadata."""
        finalize_eop_kwargs = finalize_eop_kwargs or {}
        processing_version, product_type, mapping_version = self._resolve_type_version()

        root = self._finalize_root(root, finalize_eop_kwargs, mapping_manager)
        root = self._fill_stac_id(root)
        root.cpm.product_type = product_type
        root.cpm.processing_version = processing_version
        root.cpm.rebuild_short_names_from_tree()
        stac_product_convention = self._assert_stac_product_convention()
        stac_product_convention.populate_assets_with_shortnames(root, root.cpm.short_names)
        self._attach_version_info(root, product_type, processing_version, mapping_version)
        logger.info(root.attrs)
        return root

    def _attach_version_info(
        self,
        root: DataTree,
        product_type: str,
        processing_version: str,
        mapping_version: str,
    ) -> None:
        """Attach product and CPM versioning metadata to the root object."""
        version_entry = get_version_info(product_type, processing_version)
        if version_entry is None:
            logger.warning(
                f"No version info found for product type {product_type} and version {processing_version}",
            )
            return

        if version_entry.mapping_version is None:
            raise ValueError(
                f"Versioning table missing mapping_version for product_type={product_type}, "
                f"processing_version={processing_version} while a mapping ({mapping_version}) was used",
            )
        if version_entry.mapping_version != mapping_version:
            logger.warning(
                f"Selected {mapping_version} does not match documented {version_entry.mapping_version} "
                f"or product type {product_type} and version {processing_version}",
            )
        stac_product_convention = self._assert_stac_product_convention()
        stac_product_convention.add_version_entry(root, version_entry)
        stac_product_convention.add_cpm_software_entry(root)

    def _initialize_mapping(
        self,
        mapping_manager: EOPFMappingManager,
        processing_version: Optional[str] = None,
        mapping_version: Optional[str] = None,
    ) -> None:
        # in order read the product we need the mapping
        self._mapping, _, new_url = mapping_manager.parse_mapping(
            self.url,
            processing_version=processing_version,
            mapping_version=mapping_version,
        )

        if new_url is not None:
            # mapping might require some pre-processing to be done on the input products
            # to avoid modifying the input pre-processing operations will carry the necessary changes
            # in a temporary directory, constructed from the original input
            self._url = new_url

        if self._mapping is None:
            raise MappingMissingError(f"No mapping found for url : {self.url}")

        try:
            # handle special cases where you need to do additional stuff such as s3 files handling etc
            self._handle_special_cases()

            # Extract internal data structures
            if self._mapping is not None:
                for eo_obj_description in self._mapping["data_mapping"]:
                    self._extract_internal_data_structure(eo_obj_description)
            # detect external accessor to load
            load_external_accessors(self._mapping)
            # Detect init and finalize functions
            self._eo_init_function = get_init_function(self._mapping)
            self._eo_finalize_function = get_finalize_function(self._mapping)

        except Exception as err:
            raise StoreOpenFailure(f"{err}") from err

    @classmethod
    def guess_can_open(cls, filename_or_obj: str | Path | Any) -> bool:
        """The given file path is readable or not by this store

        Parameters
        ----------
        filename_or_obj

            File path to check

        Returns
        -------
        bool
        """
        if not isinstance(filename_or_obj, (str, Path)):
            raise ValueError("Only str and Path supported")
        if Path(filename_or_obj).name.endswith(SAFE_EXTENSIONS):
            return True

        # special case for Sentinel 2 L0
        s2_l0_pattern = r"S2[A-Z]_OPER_MSI_L0__DS_[0-9A-Z]{4}_[0-9]{8}T[0-9]{6}_S[0-9]{8}T[0-9]{6}_N[0-9]{2}\.[0-9]{2}"
        if match(s2_l0_pattern, str(Path(filename_or_obj).name)):
            return True
        return False

    def _handle_special_cases(self) -> None:
        """
        Handles special opening cases
        Returns
        -------

        """

        # S02 products are known not to be able to run from S3 filesystem
        s02_pattern = r".*S2[A-D]_MSI.*"
        if match(s02_pattern, self.url.fs_path):
            # not all accessors are able to read from s3 storage, i.e., s02 rasterio
            # thus we download the product in a local tmp
            if not self.url.islocal():
                self._original_url = (
                    self.url
                )  # The tmp_dir is kept by this instance, is deleted then garbage collected ...
                self._url = AnyPath.cast(self.url.get(recursive=True))

    @property
    def url(self) -> AnyPath:
        if self._url is None:
            raise ValueError("Url not set")
        return self._url

    @staticmethod
    def _is_coord(eov_dims: tuple[Hashable, ...], coord_dims: list[Hashable]) -> bool:
        """
        Determine if the current coordinate, given by coord_dims, is a coordinate for a dataarray, given by eov_dims

        Parameters
        ----------
        eov_dims: list[Hashable]
            list of datatree dimensions
        coord_dims: list[Hashable]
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

    def _eov_assign_coords(self, eov: DataArray, namespace: str) -> DataArray:
        """
        Assign coordinate to the given DataArray by searching in the coords_dict

        Parameters
        ----------
        eov: DataArray
            given DataArray
        namespace: str
            coordinates namespace

        Raises
        -------
        EOVariableAssignCoordsError
        MappingDefinitionError

        Returns
        -------
        DataArray
        """

        if namespace not in self._coords_dict:
            raise MappingDefinitionError(f"Coordinates namespace: {namespace} was not defined")
        coords_dict: dict[Any, Any] = {}
        try:
            # If any coord dims is not available return original eov
            if self.__has_missing_coord_description(namespace):
                return eov

            # Extract the corresponding coords for the namespace
            coords_attrs, coords_dict = self.__eov_extract_coords(eov, namespace)

            # warn if no coordinate is assigned, probably the mapping as been defined wrong
            # pytest patches logging for better test output and stricter argument handling
            # -> doesn't accept second parameter as message
            if len(coords_dict) == 0:
                logger.debug(
                    f"DataArray with attrs:{eov.attrs}; has no coordinate assigned."
                    f"{MappingMissingDimensionsWarning.__name__}: {MappingMissingDimensionsWarning.__doc__}",
                )
                return eov

            data_with_coord = eov.assign_coords(coords_dict)
            # update coordinates attributes when empty - temporary fix for issue #543
            for coord_name, _ in data_with_coord.coords.items():
                if not data_with_coord[coord_name].attrs:
                    for key in coords_attrs[coord_name]:
                        if key == "dimensions":
                            data_with_coord[coord_name].attrs[key] = list(coords_attrs[coord_name][key])
                        else:
                            data_with_coord[coord_name].attrs[key] = coords_attrs[coord_name][key]
            return data_with_coord

        except Exception as err:
            long_name = eov.attrs["long_name"]
            raise EOVariableAssignCoordsError(
                f"Can not assign {coords_dict} to {long_name}: {err}",
            ) from err

    def __has_missing_coord_description(self, namespace: str) -> bool:
        """
        Detect if there is a missing dims definition in the coords description for the required namespace

        Parameters
        ----------
        namespace : namespace to look into

        Returns
        -------
        bool : true if has a missing dims

        """
        has_missing_coords = any(
            coord_dims is None
            for coord_dims in (
                self._resolve_dims(coord_description) for coord_description in self._coords_dict[namespace]
            )
        )
        return has_missing_coords

    def __eov_extract_coords(self, eov: DataArray, namespace: str) -> Tuple[dict[Any, Any], dict[Any, Any]]:
        coords_dict = {}
        coords_attrs: dict[Any, Any] = {}
        for coord_description in self._coords_dict[namespace]:
            coord_dims = self._resolve_dims(coord_description)
            if self._is_coord(eov.dims, coord_dims):
                eov_coord_name = self.__resolve_eov_coord_name(coord_description)
                coord = self._get_eo_obj(coord_description)
                if coord is not NONE_Array and isinstance(coord, DataArray):
                    coords_dict[eov_coord_name] = (coord_dims, coord.data)
                    coords_attrs[eov_coord_name] = coord.attrs
        return coords_attrs, coords_dict

    @staticmethod
    def __resolve_eov_coord_name(coord_description: Any) -> str:
        """
        Resolve the coord name by removing namespace
        Parameters
        ----------
        coord_description

        Returns
        -------

        """
        target_path = coord_description["target_path"]
        coord_with_namespace = match(COORDS_WITH_NAMESPACE_PATTERN, target_path)
        coord_without_namespace = match(COORDS_WITHOUT_NAMESPACE_PATTERN, target_path)
        if coord_with_namespace is not None:
            coord_name = coord_with_namespace[2]
        elif coord_without_namespace is not None:
            coord_name = coord_without_namespace[1]
        else:
            raise MappingDefinitionError(
                f"coordinates' target_path: {target_path};"
                f" need to match: {COORDS_WITH_NAMESPACE_PATTERN} "
                f"or {COORDS_WITHOUT_NAMESPACE_PATTERN}",  # noqa: E501
            )
        return coord_name

    def _resolve_dims(self, eo_obj_description: MutableMapping[str, Any]) -> list[Hashable]:
        """
        Resolve the dimensions from an eo_pbj description
        Parameters
        ----------
        eo_obj_description: MutableMapping[str, Any]

        Returns
        -------
        list[str]
        """
        if "transform" in eo_obj_description and "dimensions" in eo_obj_description["transform"]:
            if "eopf" in eo_obj_description["transform"]["dimensions"]:
                # when both the eopf and legacy safe dimensions are specified
                return eo_obj_description["transform"]["dimensions"]["eopf"]
            return eo_obj_description["transform"]["dimensions"]

        # coordinates are assigned to eov based on dimensions
        # hence, if no dimension is assigned the coord is not used
        source_path = eo_obj_description["source_path"]
        logger.warning(
            f"{source_path} is missing dimensions."
            f"{MappingMissingDimensionsWarning.__name__}: {MappingMissingDimensionsWarning.__doc__}",
        )
        return []

    def _apply_transformers(
        self,
        eo_obj_description: Dict[str, Any],
        eo_obj: Union[DataArray | Dataset],
    ) -> Union[DataArray | Dataset]:
        """
        Apply transformers to the EOVariables read by the accessors

        Parameters
        ----------
        eo_obj_description: Dict[str, Any])
            EOObject description from the mapping

        Raises
        -------
        EOStoreInvalidRequestError

        Returns
        -------
        EOObject
        """
        if "transform" not in eo_obj_description:
            return eo_obj

        for transformer_name, transformer_parameters in self.DEFAULT_TRANSFORMERS_LIST:
            try:
                if transformer_name in eo_obj_description["transform"]:
                    if (
                        isinstance(eo_obj_description["transform"][transformer_name], dict)
                        and "eopf" in eo_obj_description["transform"][transformer_name]
                    ):
                        transformation_parameters = eo_obj_description["transform"][transformer_name]["eopf"]
                    else:
                        transformation_parameters = eo_obj_description["transform"][transformer_name]
                    eo_obj = transformer_parameters(eo_obj, transformation_parameters)

            except Exception as err:
                raise EOStoreInvalidRequestError(
                    f"Applying parameter {transformer_name} on {eo_obj_description} failed due to {err}",
                ) from err

        return eo_obj

    def close_accessors(self) -> None:
        """
        Closes all open accessors in the accessors cache.

        This method iterates through all accessors in the accessors cache
        and closes any accessor that is currently in an open status.

        Returns:
            None
        """
        for accessor in self._accessors_cache.values():
            try:
                if accessor.status is AccessorStatus.OPEN:
                    accessor.close()
            except Exception as err:
                logger.warning(f"Failed to close accessor {accessor}: {err}")
                raise
        self._accessors_cache = {}
        self._accessors_data_cache = {}

    def _parse_eo_obj_description_for_legacy_attributes(
        self,
        eo_obj_description: dict[str, Any],
        eo_obj_attrs: dict[str, Any],
        file_path: str = "",
        var_path: str = "",
    ) -> dict[str, Any]:
        """
        Parses and eo_obj_description and replaces values marked as <from_legacy:legacy_attr_name>
        with the value of the attr from legacy retrieve eo_obj.attrs
        """

        for k, v in eo_obj_description.items():
            if isinstance(v, dict):
                # parse sub dictionaries
                eo_obj_description[k] = self._parse_eo_obj_description_for_legacy_attributes(
                    v,
                    eo_obj_attrs,
                    file_path=file_path,
                    var_path=var_path,
                )
            elif isinstance(v, str):
                legacy_match = match("^from_legacy_attr:(.*)$", v)
                if legacy_match is not None:
                    legacy_attribute_name = legacy_match[1]
                    if legacy_attribute_name in eo_obj_attrs:
                        eo_obj_description[k] = eo_obj_attrs[legacy_attribute_name]
                    else:
                        raise StoreLoadFailure(
                            f"{file_path}:{var_path}: Legacy attribute {legacy_attribute_name} "
                            f"can not be found in {eo_obj_attrs}!",
                        )
                else:
                    pass
            else:
                pass

        return eo_obj_description

    def _get_eo_obj(self, eo_obj_description: Dict[str, Any]) -> Union[DataArray | Dataset]:
        """
        Retrieve an DataArray | Dataset based on mapping description of the EObject

        Parameters
        ----------
        eo_obj_description: Dict[str, Any])
            EOObject description from the mapping

        Raises
        -------
        MappingAccessorNotFoundError
        AccessorOpenError
        AccessorRetrieveError

        Returns
        -------
        "DataArray | Dataset"
        """

        # retrieve file_path and var_path from mapping source_path
        # the source_path has the format file_path:var_path
        file_path, product_file_path, var_path = self.__resolve_product_file_path(eo_obj_description)

        # Is this data optional in the mapping ?
        is_optional = eo_obj_description.get("is_optional")

        if file_path == NO_PATH_MATCH:
            if is_optional:
                return NONE_Array
            raise FileNotFoundError(f"No file was found under {self.url} for eo_obj: {eo_obj_description}")

        # retrieve accessor configurations as kwargs
        # the safe store is not aware of the logic of the accessor
        # hence it will pass the accessor kwargs both to the init and open functions
        # the accessor implementation should extract the proper arguments
        accessor_config: dict[str, Any] = {}
        if "accessor_config" in eo_obj_description:
            accessor_config = eo_obj_description["accessor_config"]
        # Get the accessor
        try:
            accessor, dynamic_params, _ = self.__get_accessor(
                accessor_config,
                eo_obj_description["accessor_id"],
                product_file_path,
            )
        except AccessorInitError:
            raise
        except Exception as err:
            # optional eo_obj should not be reported as missing
            if is_optional:
                return NONE_Array
            raise AccessorOpenError(f"{err}") from err

        # retrieve data via accessor get_data
        try:
            eo_obj = self.__get_eo_obj_data(accessor, dynamic_params, eo_obj_description, file_path, var_path)
        except (FileNotFoundError, KeyError, AccessorRetrieveError) as err:
            # optional eo_obj should not be reported as missing
            if is_optional:
                return NONE_Array
            raise AccessorRetrieveError(f"{err}") from err

        # apply transformers in necessary or return the object as read by the accessor
        return self._apply_transformers(eo_obj_description, eo_obj)

    def __resolve_product_file_path(self, eo_obj_description: Dict[str, Any]) -> Tuple[str, AnyPath, str]:
        PATH_DELIMITER = ":"
        if "local_path" in eo_obj_description:
            file_path = eo_obj_description["source_path"]
            var_path = eo_obj_description["local_path"]
        elif PATH_DELIMITER in eo_obj_description["source_path"]:
            file_path, var_path = eo_obj_description["source_path"].split(PATH_DELIMITER)
        else:
            file_path = eo_obj_description["source_path"]
            var_path = ""
        product_file_path: AnyPath = self.url / file_path
        return file_path, product_file_path, var_path

    def __get_accessor(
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
        accessor_class = self._accessor_registry.get_accessor_class(
            file_path=product_file_path.fs_path,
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

    def __get_eo_obj_data(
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
                eo_obj = DataArray(
                    data=eo_obj.data,
                    attrs=eo_obj.attrs,
                    dims=eo_obj.dims,
                )
        self._accessors_data_cache[data_key] = eo_obj

        # remove attrs from accessor not retrieving attrs data
        if not eo_obj_description["target_path"].startswith("attrs:"):
            self._parse_eo_obj_description_for_legacy_attributes(
                eo_obj_description,
                eo_obj_attrs=eo_obj.attrs,
                file_path=file_path,
                var_path=var_path,
            )
            eo_obj.attrs = {}

        return eo_obj

    def _get_data(self, key: str) -> Union[DataArray, Dataset]:
        """
        Retrieve an Data based on mapping description of the EObject

        Parameters
        ----------
        key: str

        Raises
        -------
        MappingAccessorNotFoundError
        AccessorOpenError
        AccessorRetrieveError

        Returns
        -------
        Union[DataArray, Dataset]
        """

        if key.startswith(ATTRS_TAG):
            return DataArray(attrs=self._get_attrs_tag_item(key))

        if key.endswith("/"):
            logger.warning(
                f"EOSafeStore does not support EOGroup get.{EOSafeStoreWarning.__name__}: {EOSafeStoreWarning.__doc__}",
            )
            return NONE_Array

        if key not in self._data_map:
            logger.warning(
                f"{key} does not exist. {EOSafeStoreWarning.__name__}: {EOSafeStoreWarning.__doc__}",
            )
            return NONE_Array

        eo_obj_description = self._data_map[key]

        # retrieve short name from mapping and put it into transformation attributes
        if "short_name" in eo_obj_description:
            transform = eo_obj_description.setdefault("transform", {})
            attributes = transform.setdefault("attributes", {})
            attributes["short_name"] = eo_obj_description.get("short_name")

        # retrieve eo_obj based on its description
        eo_obj: Union[DataArray, Dataset] = self._get_eo_obj(eo_obj_description)

        # retrieve coords namespace
        if EO_OBJ_DESCRIPTION_COORDS_NAMESPACE in eo_obj_description:
            coords_namespace = eo_obj_description[EO_OBJ_DESCRIPTION_COORDS_NAMESPACE]
        else:
            coords_namespace = DEFAULT_COORDS_NAMESPACE

        if eo_obj is None:
            return NONE_Array

        if isinstance(eo_obj, DataArray):
            if len(eo_obj.dims) == 0:
                logger.debug(
                    f"DataArray with description:{eo_obj_description}; is missing dimensions",
                )
                return eo_obj
            return self._eov_assign_coords(eo_obj, coords_namespace)
        return eo_obj

    def _get_attrs_tag_item(self, key: str) -> dict[str, Any]:
        """
        Get an attribute only item

        Parameters
        ----------
        key

        Returns
        -------

        """
        # Resolve the paths of the target attrs
        dict_path, eo_path = self.__resolve_attrs_paths(key)
        # retrieve all necessary eo_obj descriptions
        list_eo_obj_description: list[Any] = []
        if dict_path == ATTRS_DICT_TOP_LEVEL_IDENTIFIER:
            # in case we want all attrs related that be retrieved from the specified eo_path
            for k in self._attrs_map[eo_path]:
                list_eo_obj_description.extend(self._attrs_map[eo_path][k])
        else:
            list_eo_obj_description.extend(self._attrs_map[eo_path][dict_path])
        attrs: dict[str, Any] = {}
        for eo_obj_description in list_eo_obj_description:
            dict_path = eo_obj_description["target_path"].split(TARGET_PATH_SEPARATOR)[2]
            if dict_path == ATTRS_DICT_TOP_LEVEL_IDENTIFIER:
                cur_attrs = self._get_eo_obj(eo_obj_description).attrs
                _ = deep_merge_dicts(attrs, cur_attrs)
                continue
            cur_attrs = {}
            dict_path_keys = dict_path.split(DICT_PATH_DELIMITER)
            reference = cur_attrs
            for k in dict_path_keys:
                if k == "":
                    continue
                reference.setdefault(k, {})
                reference = reference[k]

            eo_obj = self._get_eo_obj(eo_obj_description)
            for k in eo_obj.attrs:
                reference[k] = eo_obj.attrs[k]
            _ = deep_merge_dicts(attrs, cur_attrs)
        return attrs

    def __resolve_attrs_paths(self, key: str) -> Tuple[str, str]:
        """
        Resolve the path of the attrs in the eov

        Parameters
        ----------
        key

        Returns
        -------
        path in the dict, path in the eov
        """
        attrs_pattern_match = match(ATTRS_TARGET_PATH_PATTERN, key)
        if attrs_pattern_match is None:
            raise MappingDefinitionError(
                f"attributes' target_path: {key}; need to match: {ATTRS_TARGET_PATH_PATTERN}",  # noqa: E501
            )
        eo_path = attrs_pattern_match[1]
        dict_path = attrs_pattern_match[2]
        # check existence of the eo_path and dictionary path in the mapping
        if eo_path not in self._attrs_map:
            raise KeyError(
                f"attributes' eo_path: {eo_path}; is not defined in the mapping",  # noqa: E501
            )
        if dict_path not in self._attrs_map[eo_path] and dict_path != DEFAULT_ATTRS_TARGET:
            raise KeyError(
                f"attributes' dict_path: {dict_path}; is not defined in the mapping",  # noqa: E501
            )
        return dict_path, eo_path

    def _extract_internal_data_structure(self, eo_obj_description: dict[str, Any]) -> None:
        """
        extract the info for a given eo_obj_description
        Parameters
        ----------
        eo_obj_description

        Returns
        -------
        None, internal stuff are updated
        """

        target_path = eo_obj_description["target_path"]

        if target_path.startswith(ATTRS_TAG):
            # check and identify patterns of defining attrs
            attrs_pattern_match = match(ATTRS_TARGET_PATH_PATTERN, target_path)
            if attrs_pattern_match is not None:
                eo_path = attrs_pattern_match[1]
                dict_path = attrs_pattern_match[2]
            else:
                raise MappingDefinitionError(
                    f"attributes' target_path: {target_path}; need to match: {ATTRS_TARGET_PATH_PATTERN}",
                    # noqa: E501
                )
            if eo_path not in self._attrs_map:
                self._attrs_map[eo_path] = {}
            if dict_path not in self._attrs_map[eo_path]:
                self._attrs_map[eo_path][dict_path] = []
            self._attrs_map[eo_path][dict_path].append(eo_obj_description)

        elif target_path.startswith(COORDS_TAG):
            # check and identify patterns of defining coords
            coord_with_namespace = match(COORDS_WITH_NAMESPACE_PATTERN, target_path)
            coord_without_namespace = match(COORDS_WITHOUT_NAMESPACE_PATTERN, target_path)
            if coord_with_namespace is not None:
                coord_namespace = coord_with_namespace[1]
            elif coord_without_namespace is not None:
                coord_namespace = DEFAULT_COORDS_NAMESPACE
            else:
                raise MappingDefinitionError(
                    f"coordinates' target_path: {target_path}; "
                    f"need to match: {COORDS_WITH_NAMESPACE_PATTERN} or {COORDS_WITHOUT_NAMESPACE_PATTERN}",
                    # noqa: E501
                )

            # create namespace operations
            if coord_namespace not in self._coords_dict:
                self._coords_dict[coord_namespace] = []

            # add coordinate to namespace
            self._coords_dict[coord_namespace].append(eo_obj_description)
        else:
            self._data_map[target_path] = eo_obj_description

    def __load_fill_root(
        self,
        root: DataTree,
        metadata_only: bool,
        processing_version: str,
        product_type: str,
    ) -> DataTree:
        if root is None:
            raise StoreLoadFailure("root object is None !!!!")

        root.cpm.product_type = product_type
        root.cpm.processing_version = processing_version
        # determine the length of each attrs eopath
        attrs_eopath_len = {}
        for attr_key in self._attrs_map:
            key_length = len(attr_key.lstrip("/").rstrip("/").split("/"))
            attrs_eopath_len[attr_key] = key_length
        # sort the eopaths by length
        # attributes need to be processed in a hierarhical manner
        sorted_attrs_eopath_len = dict(sorted(attrs_eopath_len.items(), key=lambda item: item[1]))
        # update each eo_object with attrs
        for eo_path in sorted_attrs_eopath_len:
            if eo_path == "/":
                continue
            name = eo_path.rstrip("/").split("/")[-1]
            new_attrs = self._get_data(f"attrs:{eo_path}:/").attrs
            dtree = DataTree(name=name)
            dtree.attrs = new_attrs
            dtree.cpm.product_type = product_type
            dtree.cpm.processing_version = processing_version
            root[eo_path] = dtree
        # If has variables
        if not metadata_only:
            self.__load_fill_variables(root)
        return root

    def __load_fill_variables(self, root: DataTree) -> None:
        """
        Fill the root with variables

        Returns
        -------

        """
        if root is None:
            raise StoreLoadFailure("root object is None !!!!")
        # add each variable to the EOProduct
        for var_path in self._data_map:
            if root.get(var_path) is None:
                eov = self._get_data(var_path)
                if isinstance(eov, DataArray) and not is_None_Array(eov):
                    root[var_path] = eov

    def _resolve_type_version(self) -> Tuple[str, str, str]:
        processing_version = ""
        product_type = ""
        mapping_version = ""
        # determine EOProduct type, version, and mapping version
        if self._mapping is not None:
            product_type = self._mapping["product_type"]
            processing_version = self._mapping["processing_version"]
            mapping_version = self._mapping["mapping_version"]
        return processing_version, product_type, mapping_version

    def _initialize_root(
        self,
        eop_kwargs: dict[str, Any],
        eop_mapping_manager: EOPFMappingManager,
        metadata_only: bool,
        name: str,
        processing_version: str,
        product_type: str,
    ) -> DataTree:
        root_obj = self._get_data("attrs:/:/")

        if self._eo_init_function is not None:
            logger.info(f"Applying init function from {self._eo_init_function}")
            dtree = self._eo_init_function.init(
                url=self.url,
                name=name,
                product_type=product_type,
                processing_version=processing_version,
                attrs=root_obj.attrs,
                mapping=self._mapping,
                mapping_manager=eop_mapping_manager,
                metadata_only=metadata_only,
                **eop_kwargs,
            )
        else:
            dtree = DataTree(name=name)
            dtree.cpm.product_type = product_type
            dtree.cpm.processing_version = processing_version
            dtree.attrs = copy.copy(root_obj.attrs)
        return dtree

    def _finalize_root(
        self,
        root: DataTree,
        eop_kwargs: Any,
        eop_mapping_manager: EOPFMappingManager,
    ) -> DataTree:
        if root is None:
            raise StoreLoadFailure("root object is None !!!!")
        if self._eo_finalize_function is None:
            return root
        logger.info(
            f"Applying finalizing  function from {self._eo_finalize_function}",
        )
        return self._eo_finalize_function.finalize(
            eop=root,
            url=self.url,
            mapping=self._mapping,
            mapping_manager=eop_mapping_manager,
            **eop_kwargs,
        )

    def _fill_stac_id(self, eo_object: DataTree) -> DataTree:
        """
        fill the stac if with the default filename

        Parameters
        ----------
        eo_object

        Returns
        -------

        """
        if eo_object.cpm.product_kind == EOCONTAINER_CATEGORY:
            for sub in eo_object.children.values():
                self._fill_stac_id(sub)
        elif eo_object.cpm.product_kind == EOPRODUCT_CATEGORY:
            try:
                stac_id = eo_object.cpm.product_id()
                eo_object.attrs["stac_discovery"]["id"] = stac_id
            except InvalidProductError as e:
                logger.warning(f"Can't compute stac Id : {e} for product {eo_object.name}")
        return eo_object
