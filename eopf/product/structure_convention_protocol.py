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
"""Protocols and defaults for product structure conventions."""

from typing import ClassVar, Protocol, cast, runtime_checkable

from eopf.common.constants import (
    ADD_OFFSET,
    COORDINATES,
    DIMENSIONS,
    DIMENSIONS_NAME,
    DTYPE,
    EOV_IS_MASKED,
    EOV_IS_SCALED,
    FILL_VALUE,
    FLAG_MASKS,
    FLAG_MEANINGS,
    FLAG_VALUES,
    LONG_NAME,
    SCALE_FACTOR,
    SHORT_NAME,
    STANDARD_NAME,
    TARGET_DTYPE,
    UNITS,
    VALID_MAX,
    VALID_MIN,
    XARRAY_FILL_VALUE,
    ZARR_EOV_ATTRS,
)


@runtime_checkable
class ProductStructureConventionProtocol(Protocol):
    """Protocol for conventions that reuse CPM structural validation.

    Methods returning ``None`` disable validation for that structural
    element. Returning an empty tuple keeps validation enabled with an
    empty required or allowed set.
    """

    @classmethod
    def get_mandatory_attr_category(cls) -> tuple[str, ...] | None:
        """Return top-level category that must be present in a product metadata."""

    @classmethod
    def get_optional_attr_category(cls) -> tuple[str, ...] | None:
        """Return top-level category allowed in addition to mandatory categories in product metadata."""

    @classmethod
    def get_mandatory_groups(cls) -> tuple[str, ...] | None:
        """Return top-level groups that must be present in a product."""

    @classmethod
    def get_optional_groups(cls) -> tuple[str, ...] | None:
        """Return top-level groups allowed in addition to mandatory groups."""

    @classmethod
    def get_mandatory_variable_atts(cls) -> tuple[str, ...] | None:
        """Return variable attributes that must be present."""

    @classmethod
    def get_optional_variable_attrs(cls) -> tuple[str, ...] | None:
        """Return variable attributes allowed in addition to mandatory ones."""


def ensure_product_structure_convention(convention: object) -> type[ProductStructureConventionProtocol]:
    """Return ``convention`` narrowed to the structure protocol, or raise."""
    if not isinstance(convention, ProductStructureConventionProtocol):
        convention_name = getattr(convention, "__name__", type(convention).__name__)
        raise TypeError(
            f"Product convention {convention_name} must implement ProductStructureConventionProtocol "
            "to use CPM structural validation",
        )
    return cast(type[ProductStructureConventionProtocol], convention)


class StacProductStructureConventionMixin:
    """Default CPM product structure contract.

    Convention classes can inherit this mixin when they want to reuse the
    standard CPM groups and variable-attribute rules.
    """

    MANDATORY_TOP_ATTR_CATEGORY = ("stac_discovery", "other_metadata")

    OPTIONAL_TOP_ATTR_CATEGORY = ("processing_history",)

    MANDATORY_GROUPS: ClassVar[tuple[str, ...]] = ("measurements",)
    OPTIONAL_GROUPS: ClassVar[tuple[str, ...]] = ("quality", "conditions")

    MANDATORY_VARIABLE_ATTRS: ClassVar[tuple[str, ...]] = ("long_name", "short_name", "dtype")
    OPTIONAL_VARIABLE_ATTRS: ClassVar[tuple[str, ...]] = (
        "units",
        "standard_name",
        "flag_masks",
        "flag_values",
        "flag_meanings",
        "scale_factor",
        "add_offset",
        "valid_min",
        "valid_max",
        "fill_value",
        "coordinates",
        "dimensions",
        VALID_MIN,
        VALID_MAX,
        FILL_VALUE,
        ADD_OFFSET,
        SCALE_FACTOR,
        DTYPE,
        LONG_NAME,
        STANDARD_NAME,
        SHORT_NAME,
        COORDINATES,
        UNITS,
        FLAG_VALUES,
        FLAG_MASKS,
        FLAG_MEANINGS,
        DIMENSIONS,
        DIMENSIONS_NAME,
        XARRAY_FILL_VALUE,
        TARGET_DTYPE,
        EOV_IS_MASKED,
        EOV_IS_SCALED,
        ZARR_EOV_ATTRS,
    )

    @classmethod
    def get_mandatory_attr_category(cls) -> tuple[str, ...]:
        """Return top-level category that must be present in a product metadata."""
        return cls.MANDATORY_TOP_ATTR_CATEGORY

    @classmethod
    def get_optional_attr_category(cls) -> tuple[str, ...]:
        """Return top-level category allowed in addition to mandatory categories in product metadata."""
        return cls.OPTIONAL_TOP_ATTR_CATEGORY

    @classmethod
    def get_mandatory_groups(cls) -> tuple[str, ...]:
        """Return the default mandatory top-level groups."""
        return cls.MANDATORY_GROUPS

    @classmethod
    def get_optional_groups(cls) -> tuple[str, ...]:
        """Return the default optional top-level groups."""
        return cls.OPTIONAL_GROUPS

    @classmethod
    def get_mandatory_variable_atts(cls) -> tuple[str, ...]:
        """Return the default mandatory variable attributes."""
        return cls.MANDATORY_VARIABLE_ATTRS

    @classmethod
    def get_optional_variable_attrs(cls) -> tuple[str, ...]:
        """Return the default optional variable attributes."""
        return cls.OPTIONAL_VARIABLE_ATTRS
