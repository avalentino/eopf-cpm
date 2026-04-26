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
from typing import Optional, cast

from xarray import DataTree

from eopf.common.constants import (
    EOCONTAINER_CATEGORY,
    EOPF_CATEGORY_ATTR,
    EOPRODUCT_CATEGORY,
    UNKNOWN_CATEGORY,
    ProductKind,
)
from eopf.common.functions_utils import validate_semver
from eopf.exceptions import InvalidProductError
from eopf.product.conveniences import get_product_id
from eopf.product.convention import ProductConvention


class StacProductConvention(ProductConvention):
    @staticmethod
    def product_type(dtree: DataTree) -> Optional[str]:
        try:
            return dtree.attrs["stac_discovery"]["properties"]["product:type"]
        except KeyError:
            return None

    @staticmethod
    def set_product_type(dtree: DataTree, value: str) -> None:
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
            ``eopf.product.conveniences.get_product_id``.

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
            raise InvalidProductError("Product Type is mandatory to request the product_id")

        return get_product_id(
            product_type,
            dtree.attrs,
            mission_specific=mission_specific,
        )

    @staticmethod
    def product_kind(dtree: DataTree) -> ProductKind:
        """
        Returns one of:
            - "eoproduct"
            - "eocontainer"
            - "unknown"

        The default is "eoproduct" unless explicitly set otherwise.
        """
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
        dtree.attrs.setdefault("other_metadata", {})[EOPF_CATEGORY_ATTR] = cast(str, value)

    # ======================================================================
    # VERSIONING
    # ======================================================================
    @staticmethod
    def processing_version(dtree: DataTree) -> Optional[str]:
        try:
            return dtree.attrs["stac_discovery"]["properties"]["processing:version"]
        except KeyError:
            return None

    @staticmethod
    def set_processing_version(dtree: DataTree, v: str) -> None:
        validate_semver(v, "processing:version")
        dtree.attrs.setdefault("stac_discovery", {}).setdefault("properties", {})["processing:version"] = v
