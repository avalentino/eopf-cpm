#
# Copyright (C) 2025 ESA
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
"""STAC-backed product metadata convention implementation."""

from logging import Logger
from types import MappingProxyType
from typing import Any, Callable, Literal, Mapping, Optional, cast, overload

from xarray import DataTree

from eopf import EOLogging, __version__
from eopf.common.constants import (
    EOCONTAINER_CATEGORY,
    EOPF_CATEGORY_ATTR,
    EOPRODUCT_CATEGORY,
    UNKNOWN_CATEGORY,
    ProductKind,
)
from eopf.common.functions_utils import validate_semver
from eopf.exceptions import InvalidProductError
from eopf.product.conveniences import get_product_id_stac_based
from eopf.product.datatree_container_validation import (
    check_eocontainer_validity,
    validate_container_against_installed_model,
)
from eopf.product.datatree_product_validation import check_eoproduct_validity, validate_product_against_installed_model
from eopf.product.datatree_stac_validation import check_stac_validity
from eopf.product.datatree_validation import AnomalyDescriptor, ValidationMode
from eopf.product.structure_convention_protocol import DefaultProductStructureConventionMixin
from eopf.product.versioning import VersionEntry


class StacProductConvention(DefaultProductStructureConventionMixin):
    """STAC-backed implementation of the CPM product convention.

    Product metadata is stored under ``dtree.attrs["stac_discovery"]`` and
    CPM structural validation uses ``DefaultProductStructureConventionMixin``.
    """

    @staticmethod
    def id(dtree: DataTree) -> Optional[str]:
        """Return the STAC item id, if present."""
        try:
            return dtree.attrs["stac_discovery"]["id"]
        except KeyError:
            return None

    @staticmethod
    def set_id(dtree: DataTree, value: str) -> None:
        """Set the STAC item id."""
        dtree.attrs.setdefault("stac_discovery", {})["id"] = value

    @staticmethod
    def product_type(dtree: DataTree) -> Optional[str]:
        """Return the STAC ``product:type`` property, if present."""
        try:
            return dtree.attrs["stac_discovery"]["properties"]["product:type"]
        except KeyError:
            return None

    @staticmethod
    def set_product_type(dtree: DataTree, value: str) -> None:
        """Set the STAC ``product:type`` property."""
        if not isinstance(value, str):
            raise TypeError("product_type must be a string")

        value = value.strip()

        if not value:
            raise ValueError("product_type cannot be empty")

        dtree.attrs.setdefault("stac_discovery", {}).setdefault("properties", {})["product:type"] = value

    @staticmethod
    def product_id(dtree: DataTree, mission_specific: str | None = None) -> str:
        """
        Return the product identifier.

        Parameters
        ----------
        mission_specific : str, optional
            Optional mission-specific discriminator forwarded to
            ``eopf.product.conveniences.get_product_id_stac_based``.

        Returns
        -------
        str
            Computed product identifier.

        Raises
        ------
        InvalidProductError
            If the product type is missing.
        """
        product_type = StacProductConvention.product_type(dtree)
        if product_type is None:
            raise InvalidProductError(
                "Product Type is mandatory to request the product_id",
            )

        return get_product_id_stac_based(
            product_type,
            dtree.attrs,
            mission_specific=mission_specific,
        )

    @staticmethod
    def product_kind(dtree: DataTree) -> ProductKind:
        """Return the CPM product category stored in ``other_metadata``."""
        other = dtree.attrs.get("other_metadata", {})
        kind = other.get(EOPF_CATEGORY_ATTR)

        if kind == EOPRODUCT_CATEGORY:
            return EOPRODUCT_CATEGORY
        if kind == EOCONTAINER_CATEGORY:
            return EOCONTAINER_CATEGORY

        # Something else
        return UNKNOWN_CATEGORY

    @staticmethod
    def set_product_kind(dtree: DataTree, value: ProductKind) -> None:
        """Set the CPM product category in ``other_metadata``."""
        dtree.attrs.setdefault("other_metadata", {})[EOPF_CATEGORY_ATTR] = cast(str, value)

    # ======================================================================
    # VERSIONING
    # ======================================================================
    @staticmethod
    def add_version_entry(dtree: DataTree, entry: VersionEntry) -> None:
        """
        Populate processing:software from a VersionEntry from versioning module.
        """
        StacProductConvention.add_processing_software_entry(dtree, "EOPF_CPM", entry.eopf_cpm_version)
        StacProductConvention.add_processing_software_entry(dtree, "COMMON_PFSD", entry.common_pfsd_version)
        StacProductConvention.add_processing_software_entry(dtree, "SPECIFIC_PFSD", entry.specific_pfsd_version)

        if entry.mapping_version is not None:
            StacProductConvention.add_processing_software_entry(dtree, "EOPF_MAPPING", entry.mapping_version)
        if entry.model_version is not None:
            StacProductConvention.add_processing_software_entry(dtree, "EOPF_MODEL", entry.model_version)

    @staticmethod
    def add_cpm_software_entry(dtree: DataTree) -> None:
        """Add the current CPM version to STAC processing software metadata."""
        StacProductConvention.add_processing_software_entry(dtree, "EOPF_CPM", __version__)

    @staticmethod
    def processing_version(dtree: DataTree) -> Optional[str]:
        """Return the STAC ``processing:version`` property, if present."""
        try:
            return dtree.attrs["stac_discovery"]["properties"]["processing:version"]
        except KeyError:
            return None

    @staticmethod
    def set_processing_version(dtree: DataTree, v: str) -> None:
        """Validate and set the STAC ``processing:version`` property."""
        validate_semver(v, "processing:version")
        dtree.attrs.setdefault("stac_discovery", {}).setdefault("properties", {})["processing:version"] = v

    @staticmethod
    def processing_software(dtree: DataTree) -> Optional[dict[str, str]]:
        """Return a copy of STAC processing software metadata, if present."""
        try:
            value = dtree.attrs["stac_discovery"]["properties"]["processing:software"]
        except KeyError:
            return None
        return dict(value)

    @staticmethod
    def add_processing_software_entry(
        dtree: DataTree,
        software_name: str,
        software_version: str,
    ) -> None:
        """Add or replace one STAC processing software entry."""
        software = StacProductConvention._get_processing_software_dict(
            dtree,
            create=True,
        )
        software[software_name] = software_version

    @staticmethod
    def remove_processing_software_entry(dtree: DataTree, software_name: str) -> None:
        """Remove one STAC processing software entry if present."""
        software = StacProductConvention._get_processing_software_dict(
            dtree,
            create=True,
        )
        software.pop(software_name, None)

    @staticmethod
    def clear_processing_software(dtree: DataTree) -> None:
        """Remove all STAC processing software entries."""
        software = StacProductConvention._get_processing_software_dict(
            dtree,
            create=True,
        )
        software.clear()

    @staticmethod
    def assets(dtree: DataTree) -> Mapping[str, Mapping[str, Any]]:
        """Return a read-only snapshot of STAC assets."""
        assets = dtree.attrs.get("stac_discovery", {}).get("assets", {})
        return MappingProxyType({k: dict(v) for k, v in assets.items()})

    @staticmethod
    def get_asset(dtree: DataTree, key: str) -> Optional[dict[str, Any]]:
        """Return a copy of one STAC asset definition, if present."""
        assets = dtree.attrs.get("stac_discovery", {}).get("assets", {})
        asset = assets.get(key)
        return None if asset is None else dict(asset)

    @staticmethod
    def set_asset(dtree: DataTree, key: str, asset: Mapping[str, Any]) -> None:
        """Create or replace one STAC asset definition."""
        if not isinstance(key, str):
            raise TypeError("Asset key must be a string")

        key = key.strip()
        if not key:
            raise ValueError("Asset key cannot be empty")

        if not isinstance(asset, Mapping):
            raise TypeError("Asset must be a mapping")

        assets = dtree.attrs.setdefault("stac_discovery", {}).setdefault("assets", {})
        assets[key] = dict(asset)

    @staticmethod
    def remove_asset(
        dtree: DataTree,
        key: str,
        *,
        missing_ok: bool = True,
    ) -> None:
        """Remove one STAC asset definition."""
        assets = dtree.attrs.get("stac_discovery", {}).get("assets", {})
        if key in assets:
            del assets[key]
        elif not missing_ok:
            raise KeyError(f"Asset '{key}' does not exist")

    @staticmethod
    def clear_assets(dtree: DataTree) -> None:
        """Remove all STAC asset definitions."""
        stac = dtree.attrs.get("stac_discovery")
        if stac is None:
            return
        stac["assets"] = {}

    @staticmethod
    def populate_assets_with_shortnames(
        dtree: DataTree,
        short_names: Mapping[str, str],
    ) -> None:
        """Populate STAC assets from a short-name-to-path mapping."""
        stac = dtree.attrs.setdefault("stac_discovery", {})
        assets = stac.setdefault("assets", {})
        for short, path in short_names.items():
            asset = assets.setdefault(short, {})
            asset["href"] = path
            asset["title"] = short

    @overload
    @staticmethod
    def _get_processing_software_dict(dtree: DataTree, *, create: Literal[True]) -> dict[str, str]: ...

    @overload
    @staticmethod
    def _get_processing_software_dict(
        dtree: DataTree,
        *,
        create: Literal[False],
    ) -> Optional[dict[str, str]]: ...

    @staticmethod
    def _get_processing_software_dict(
        dtree: DataTree,
        *,
        create: bool = False,
    ) -> dict[str, str] | None:
        """Return the mutable STAC processing software dictionary."""
        if create:
            return (
                dtree.attrs.setdefault("stac_discovery", {})
                .setdefault("properties", {})
                .setdefault("processing:software", {})
            )

        try:
            return dtree.attrs["stac_discovery"]["properties"]["processing:software"]
        except KeyError:
            return None

    # ======================================================================
    # VALIDATION
    # ======================================================================
    @staticmethod
    def is_valid_product(
        product: DataTree,
        validation_mode: Optional[ValidationMode] = None,
    ) -> tuple[bool, list[AnomalyDescriptor]]:
        """
        Returns a boolean indicating the validity of the product
        And the list of anomalies

        Parameters
        ----------
            product (DataTree): input DataTree
            validation_mode (str): selected validation mode: possible values:
                - STRUCTURE : only verify structure
                - METADATA : validate conformance with the ProductConvention (STAC/GEOZarr etc),
                  including STAC and CPM metadata rules
                - MODEL : validate against pydantic model
        Returns
        -------
            Boolean indicating whether a product is valid
            List of anomalies, empty if none found
        """
        logger = EOLogging().get_logger("eopf.product.validation")
        validation_mode = validation_mode if validation_mode is not None else ValidationMode.STRUCTURE

        anomalies: list[AnomalyDescriptor] = []
        checks_to_do: dict[ValidationMode, list[Callable[[Any, list[AnomalyDescriptor], Logger], None]]] = {
            ValidationMode.STRUCTURE: [check_eoproduct_validity],
            ValidationMode.METADATA: [check_stac_validity],
            ValidationMode.MODEL: [validate_product_against_installed_model],
            ValidationMode.NONE: [],
        }

        # try:
        for m in ValidationMode:
            if m in validation_mode:
                for check in checks_to_do[m]:
                    check(product, anomalies, logger)
        return len(anomalies) == 0, anomalies

    @staticmethod
    def is_valid_container(
        container: DataTree,
        validation_mode: Optional[ValidationMode] = None,
    ) -> tuple[bool, list[AnomalyDescriptor]]:
        """
        Returns a boolean indicating the validity of the product
        And the list of anomalies

        Parameters
        ----------
            container (EOContainer): input EOContainer
            validation_mode (str): selected validation mode: possible values:
                - STRUCTURE : only verify structure
                - METADATA : validate conformance with the ProductConvention,
                  including STAC and CPM metadata rules
                - MODEL : validate against pydantic model
        Returns
        -------
            Boolean indicating whether a product is valid
            List of anomalies, empty if none found
        """
        logger = EOLogging().get_logger("eopf.container.validation")
        validation_mode = validation_mode if validation_mode is not None else ValidationMode.STRUCTURE
        anomalies: list[AnomalyDescriptor] = []
        checks_to_do: dict[ValidationMode, list[Callable[[Any, list[AnomalyDescriptor], Logger], None]]] = {
            ValidationMode.STRUCTURE: [check_eocontainer_validity],
            ValidationMode.METADATA: [check_stac_validity],
            ValidationMode.MODEL: [validate_container_against_installed_model],
            ValidationMode.NONE: [],
        }

        # try:
        for m in ValidationMode:
            if (validation_mode & m) == m:
                for check in checks_to_do[m]:
                    check(container, anomalies, logger)
        return len(anomalies) == 0, anomalies

    # ======================================================================
    # EOQC
    # ======================================================================
    @staticmethod
    def eoqc_report_additional_info(dtree: DataTree) -> dict[str, str]:
        """Return STAC fields included in EOQC reports."""
        return {
            "start_datetime": dtree.attrs["stac_discovery"]["properties"]["start_datetime"],
            "end_datetime": dtree.attrs["stac_discovery"]["properties"]["end_datetime"],
            "relative_orbit": dtree.attrs["stac_discovery"]["properties"]["sat:relative_orbit"],
            "absolute_orbit": dtree.attrs["stac_discovery"]["properties"]["sat:absolute_orbit"],
        }
