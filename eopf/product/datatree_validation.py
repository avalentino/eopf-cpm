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
datatree_validation.py

EO validation implementation

"""

import re
from dataclasses import dataclass
from enum import Flag, auto
from logging import Logger
from pathlib import Path
from re import Pattern
from typing import Annotated, Any, Literal

import jsonschema
from jsonschema import ValidationError
from pydantic import BaseModel, Field, PlainSerializer, PrivateAttr, field_serializer, field_validator
from xarray import DataArray, Dataset, DataTree

from eopf.common.functions_utils import get_all_paths_in_dict, resolve_path_in_dict
from eopf.product.datatree_cpm_accessor import CPMProductAccessor  # noqa: F401
from eopf.product.structure_convention_protocol import (
    StacProductStructureConventionMixin,
    ensure_product_structure_convention,
)

################################
#  Generic functions
################################

ValidationAnomalyCategories = Literal["STRUCTURE", "METADATA", "MODEL"]
MANDATORY_TOP_ATTR_CATEGORY = StacProductStructureConventionMixin.MANDATORY_TOP_ATTR_CATEGORY


class ValidationMode(Flag):
    """Bit flags selecting which validation families to run."""

    NONE = 0
    STRUCTURE = auto()
    METADATA = auto()
    MODEL = auto()
    FULL = STRUCTURE | METADATA | MODEL


@dataclass
class AnomalyDescriptor:
    category: ValidationAnomalyCategories
    description: str


def append_to_anomalies(
    out_anomalies: list[AnomalyDescriptor],
    category: ValidationAnomalyCategories,
    reason: str,
    logger: Logger | None,
) -> None:
    """
    Append to the anomaly list

    Parameters
    ----------
    out_anomalies
    category
    reason
    logger

    Returns
    -------

    """
    out_anomalies.append(
        AnomalyDescriptor(
            category,
            reason,
        ),
    )
    if logger is not None:
        logger.debug(reason)


############################################
#   Contract validation part
############################################

# -------------------------------------------------------------------------------------------------------------
# ModelValidationMode = Literal["EXACT", "AT_LEAST", "ANY"]
# -> EXACT : must exactly match the model, no extra variable
# -> AT_LEAST: must contains and validate at least the model, extra elements authorized
# -> ANY: Will validate the model constraints on existing elements. an have more or less elements than the model
# -------------------------------------------------------------------------------------------------------------


Regex = Annotated[re.Pattern[str], PlainSerializer(lambda p: p.pattern, return_type=str)]

ModelValidationMode = Literal["EXACT", "AT_LEAST", "ANY"]


class AttributeModel(BaseModel):
    """Presence and regex constraints for an attribute addressed by dictionary path.

    This format remains supported. Prefer the containing model's
    ``attrs_schema`` for richer type, value and nested object/list constraints.
    JSON Schema ignores ``EXACT``, ``AT_LEAST`` and ``ANY`` and applies its
    rules unchanged. If both formats are supplied, both are validated.

    See the `JSON Schema specification (Draft 2020-12)
    <https://json-schema.org/draft/2020-12>`__ and
    `Understanding JSON Schema
    <https://json-schema.org/understanding-json-schema/>`__ for examples.
    """

    required: bool = True  # attribute must be present
    dont_look_under: bool = False  # Don't look for sub node as they are instance dependent (creation date etc)
    # Optional compiled regex pattern
    value_regex: str | Pattern[str] | None = Field(
        default=None,
        description="Optional regex the attribute value must match.",
    )
    # INTERNAL normalized field — always Pattern[str] | None
    _regex_compiled: Pattern[str] | None = PrivateAttr(default=None)

    @field_validator("value_regex", mode="before")
    @classmethod
    def validate_regex_input(cls, v: object) -> object:
        """Allow string, compiled regex, or None. Normalization happens in model_post_init."""
        if v is None or isinstance(v, (str, re.Pattern)):
            return v
        raise TypeError(f"value_regex must be str or Pattern, not {type(v)}")

    def model_post_init(self, __context: Any) -> None:
        """Normalize value_regex → compiled Pattern[str] into _regex_compiled."""
        vr = self.value_regex
        if vr is None:
            self._regex_compiled = None
        elif isinstance(vr, re.Pattern):
            self._regex_compiled = vr
        else:
            # str → compile
            self._regex_compiled = re.compile(vr)

    @field_serializer("value_regex")
    def serialize_regex(self, v: str | Pattern[str] | None) -> str | None:
        if v is None:
            return None
        return v.pattern if isinstance(v, re.Pattern) else v

    def is_valid_attr_value(self, value: object) -> bool:
        """
        Validate a Zarr attribute value using the compiled regex.
        """
        pattern = self._regex_compiled  # ALWAYS Pattern[str] | None → mypy OK
        if pattern is None:
            return True
        return pattern.fullmatch(str(value)) is not None


def validate_attrs_against_jsonschema(
    eo_object: DataTree | Dataset | DataArray,
    attrs_jsonschema: dict[str, Any] | None,
    mode: ModelValidationMode,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger | None,
) -> None:
    """
    Validate attributes against JSON Schema, the preferred constraint format.

    JSON Schema provides type, enumeration, bound and nested object/list
    constraints. Its rules apply unchanged, independently of ``EXACT``,
    ``AT_LEAST`` and ``ANY``. In particular, ``required``,
    ``additionalProperties`` and ``minItems`` are not relaxed by the mode.

    See the `JSON Schema specification (Draft 2020-12)
    <https://json-schema.org/draft/2020-12>`__ and
    `Understanding JSON Schema
    <https://json-schema.org/understanding-json-schema/>`__ for examples.

    Parameters
    ----------
    eo_object : DataTree | Dataset | DataArray,
    attrs_jsonschema
    mode
        Accepted for interface consistency but not used by this validator.
    out_anomalies
    logger

    Returns
    -------

    """
    if attrs_jsonschema:
        try:
            jsonschema.validate(eo_object.attrs, schema=attrs_jsonschema)
        except ValidationError as e:
            append_to_anomalies(out_anomalies, "MODEL", f"Error validating schema on {e}", logger)


def validate_attrs_against_model(
    eo_object: DataTree | Dataset | DataArray,
    attrs_constraints: dict[str, "AttributeModel"] | None,
    mode: ModelValidationMode,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger | None,
) -> None:
    """
    Validate dictionary-path attribute constraints using the supplied mode.

    This format remains supported. Prefer ``attrs_schema`` for richer type,
    value and nested object/list constraints. JSON Schema validation ignores
    ``EXACT``, ``AT_LEAST`` and ``ANY`` and applies its own rules unchanged.
    When both formats are supplied, both validations run.

    See the `JSON Schema specification (Draft 2020-12)
    <https://json-schema.org/draft/2020-12>`__ and
    `Understanding JSON Schema
    <https://json-schema.org/understanding-json-schema/>`__ for examples.

    Parameters
    ----------
    eo_object : DataTree | Dataset | DataArray,
    attrs_constraints
    mode
    out_anomalies
    logger

    Returns
    -------

    """
    available_in_products = []
    if attrs_constraints is not None:
        # Validate the attrs constraints
        for attr_name, constraint in attrs_constraints.items():
            try:
                attr_value = resolve_path_in_dict(eo_object.attrs, attr_name)
                if not constraint.is_valid_attr_value(attr_value):
                    append_to_anomalies(
                        out_anomalies,
                        "MODEL",
                        f"Attribute {attr_name} value {attr_value} is not matching the regex "
                        f"{constraint.value_regex} from the model",
                        logger,
                    )
                available_in_products.append(attr_name)
            except KeyError:
                if constraint.required and mode in ("EXACT", "AT_LEAST"):
                    append_to_anomalies(
                        out_anomalies,
                        "MODEL",
                        f"Attribute {attr_name} not available in {eo_object.name} but is in model",
                        logger,
                    )
    # Validate the attrs content has exactly what is needed in the constraints
    if mode == "EXACT":
        _validate_unwanted_attrs_against_model(attrs_constraints, eo_object, logger, out_anomalies)


def _validate_unwanted_attrs_against_model(
    attrs_constraints: dict[str, AttributeModel] | None,
    eo_object: DataTree | Dataset | DataArray,
    logger: Logger | None,
    out_anomalies: list[AnomalyDescriptor],
) -> None:
    for p in get_all_paths_in_dict(eo_object.attrs):
        if attrs_constraints is not None:
            # it is in constraints nothing to report
            if p in attrs_constraints:
                continue
            # One of the ancestor is in the constraints and ask not to check underneath
            if _has_oblivion_ancestors(p, attrs_constraints):
                continue
        append_to_anomalies(
            out_anomalies,
            "MODEL",
            f"Attribute {p} not found in model but is in {type(eo_object).__name__} : {eo_object.name}",
            logger,
        )


def _has_oblivion_ancestors(path: str, attrs_constraints: dict[str, "AttributeModel"]) -> bool:
    """
    Find an ancestor to this path that says not to look under it
    Parameters
    ----------
    path
    attrs_constraints

    Returns
    -------

    """
    r_path = Path(path)
    for ancestor in [r_path, *r_path.parents]:
        str_anc = str(ancestor)
        if str_anc in attrs_constraints and attrs_constraints[str_anc].dont_look_under:
            return True
    return False


###############################
# COMMON CHECKS
###############################


def check_attributes_top_category(
    product: DataTree,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger | None,
) -> None:
    """Validate mandatory top-level attribute categories."""
    from eopf.product.product_convention_provider import get_product_convention

    # Check mandatory attribute categories exist in the EOProduct
    product_convention = ensure_product_structure_convention(get_product_convention())
    mandatory_attr_category = product_convention.get_mandatory_attr_category()
    if mandatory_attr_category is None:
        mandatory_attr_category_set = set()
    else:
        mandatory_attr_category_set = set(mandatory_attr_category)
    if mandatory_attr_category is not None and any(key not in product.attrs for key in mandatory_attr_category):
        append_to_anomalies(
            out_anomalies,
            "STRUCTURE",
            f"Missing top-level attribute category from the mandatory list: {mandatory_attr_category} "
            f"found {list(product.attrs.keys())} in {product.name}:{product.path}",
            logger,
        )
    optional_attr_category = product_convention.get_optional_attr_category()
    if optional_attr_category is None:
        return
    invalid_attr_category = [
        attr_category
        for attr_category in product.attrs
        if attr_category not in mandatory_attr_category_set and attr_category not in optional_attr_category
    ]
    if invalid_attr_category:
        append_to_anomalies(
            out_anomalies,
            "STRUCTURE",
            f"Found invalid top-level attribute categories in {product.name}:{product.path}: "
            f"{invalid_attr_category}. Allowed optionals are: {optional_attr_category}",
            logger,
        )
