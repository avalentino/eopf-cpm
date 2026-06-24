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
"""Protocol for product metadata conventions."""

from typing import TYPE_CHECKING, Any, Optional, Protocol

from xarray import DataTree

from eopf.common.constants import ProductKind

if TYPE_CHECKING:
    from eopf.product.datatree_validation import AnomalyDescriptor, ValidationMode


class ProductConvention(Protocol):
    """Protocol implemented by product metadata conventions.

    A product convention defines where CPM stores product-level metadata
    and how convention-specific validation is performed. The active
    convention is used by the ``DataTree.cpm`` accessor.
    """

    @staticmethod
    def id(dtree: DataTree) -> Optional[str]:
        """Return the convention-specific product identifier."""
        raise NotImplementedError

    @staticmethod
    def set_id(dtree: DataTree, value: str) -> None:
        """Set the convention-specific product identifier."""
        raise NotImplementedError

    @staticmethod
    def product_type(dtree: DataTree) -> Optional[str]:
        """Return the product type stored by the convention."""
        raise NotImplementedError

    @staticmethod
    def set_product_type(dtree: DataTree, value: str) -> None:
        """Set the product type in the convention-specific metadata."""
        raise NotImplementedError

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
        raise NotImplementedError

    @staticmethod
    def product_kind(dtree: DataTree) -> ProductKind:
        """Return whether the DataTree represents a product or container."""
        raise NotImplementedError

    @staticmethod
    def set_product_kind(dtree: DataTree, value: ProductKind) -> None:
        """Set whether the DataTree represents a product or container."""
        raise NotImplementedError

    # ======================================================================
    # VERSIONING
    # ======================================================================
    @staticmethod
    def processing_version(dtree: DataTree) -> Optional[str]:
        """Return the processing version stored by the convention."""
        raise NotImplementedError

    @staticmethod
    def set_processing_version(dtree: DataTree, v: str) -> None:
        """Set the processing version in the convention-specific metadata."""
        raise NotImplementedError

    @staticmethod
    def validate_processing_version(value: str, field_name: str = "processing_version") -> None:
        """Validate a product processing version according to the convention."""
        raise NotImplementedError

    @staticmethod
    def processing_version_key(value: str) -> Any:
        """Return a comparable key used to order processing versions."""
        raise NotImplementedError

    # ======================================================================
    # VALIDATION
    # ======================================================================
    @staticmethod
    def is_valid_product(
        product: DataTree,
        validation_mode: Optional["ValidationMode"] = None,
    ) -> tuple[bool, list["AnomalyDescriptor"]]:
        raise NotImplementedError

    @staticmethod
    def is_valid_container(
        container: DataTree,
        validation_mode: Optional["ValidationMode"] = None,
    ) -> tuple[bool, list["AnomalyDescriptor"]]:
        raise NotImplementedError

    # ======================================================================
    # EOQC
    # ======================================================================
    @staticmethod
    def eoqc_report_additional_info(dtree: DataTree) -> dict[str, str]:
        """Return convention-specific metadata to include in EOQC reports."""
        raise NotImplementedError
