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
"""Process-wide product convention provider."""

from eopf.product.product_convention import ProductConvention

_product_convention: type[ProductConvention] | None = None
_product_convention_locked = False


def configure_product_convention(convention: type[ProductConvention]) -> None:
    """Configure the process-wide product convention.

    The convention must be configured before any code calls
    ``get_product_convention()``. Once requested, the convention is locked
    to avoid mixing metadata semantics in a single execution.
    """
    global _product_convention

    if _product_convention_locked:
        raise RuntimeError("Product convention has already been requested, can't be changed !!!")

    _product_convention = convention


def reset_product_convention() -> None:
    """Reset the process-wide product convention for a new isolated execution."""
    global _product_convention, _product_convention_locked

    _product_convention = None
    _product_convention_locked = False


def get_product_convention() -> type[ProductConvention]:
    """Return and lock the active product convention.

    ``StacProductConvention`` is used by default when no convention has
    been configured explicitly.
    """
    global _product_convention, _product_convention_locked

    if _product_convention is None:
        from eopf.product.product_stac_convention import StacProductConvention

        _product_convention = StacProductConvention
    # once someone got it, it is locked
    _product_convention_locked = True
    return _product_convention
