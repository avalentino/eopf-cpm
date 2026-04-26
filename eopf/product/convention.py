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
from typing import TYPE_CHECKING, Optional, Protocol

from xarray import DataTree

from eopf.common.constants import EOCONTAINER_CATEGORY, ProductKind

if TYPE_CHECKING:
    from eopf.product.datatree_validation import ValidationMode


class ProductConvention(Protocol):
    @staticmethod
    def product_type(dtree: DataTree) -> Optional[str]: ...
    @staticmethod
    def set_product_type(dtree: DataTree, value: str) -> None: ...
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
        ...

    @staticmethod
    def product_kind(dtree: DataTree) -> ProductKind: ...
    @staticmethod
    def set_product_kind(dtree: DataTree, value: ProductKind) -> None: ...

    # ======================================================================
    # VERSIONING
    # ======================================================================
    @staticmethod
    def processing_version(dtree: DataTree) -> Optional[str]: ...
    @staticmethod
    def set_processing_version(dtree: DataTree, v: str) -> None: ...
