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
"""
datatree_validation.py

EO validation implementation

"""

import os
import re
from collections.abc import Hashable
from dataclasses import dataclass
from enum import Flag, auto
from logging import Logger
from pathlib import Path
from typing import Annotated, Any, Dict, List, Literal, Optional, Pattern, Tuple
from urllib.parse import urlparse

import jsonschema
from jsonschema import ValidationError
from pydantic import BaseModel, Field, PlainSerializer, PrivateAttr, field_serializer, field_validator
from xarray import DataArray, Dataset, DataTree

from eopf.common import file_utils
from eopf.common.constants import EOCONTAINER_CATEGORY, EOPF_CPM_PATH, EOPRODUCT_CATEGORY
from eopf.common.file_utils import AnyPath
from eopf.common.functions_utils import get_all_paths_in_dict, resolve_path_in_dict
from eopf.product.datatree_cpm_extension import CPMProductAccessor  # noqa: F401

MANDATORY_TOP_ATTR_CATEGORY = ("stac_discovery", "other_metadata")

MANDATORY_STAC_ATTR = (
    "type",
    "stac_version",
    "stac_extensions",
    "id",
    "properties",
    "links",
    "assets",
    "properties/datetime",
    "properties/start_datetime",
    "properties/end_datetime",
    "properties/created",
    "properties/platform",
    "properties/instruments",
    "properties/constellation",
    "properties/mission",
    "properties/processing:version",
    "properties/processing:software",
    "properties/processing:datetime",
    "properties/processing:level",
    "properties/product:type",
    "properties/product:timeliness",
    "properties/sat:absolute_orbit",
    "properties/sat:orbit_state",
)
# STAC CONSTANTS
STAC_ITEM_SCHEMA = "stac_item_schema_v1.1.0.json"
MANDATORY_STAC_EXTENSIONS = ["eopf-stac-extension"]
KEYWORD_TO_EXTENSION = {"eopf": "eopf-stac-extension"}

################################
#  Generic functions
################################

ValidationAnomalyCategories = Literal["STRUCTURE", "STAC", "MODEL"]


class ValidationMode(Flag):
    NONE = 0
    STRUCTURE = auto()
    STAC = auto()
    MODEL = auto()
    FULL = STRUCTURE | STAC | MODEL


@dataclass
class AnomalyDescriptor:
    category: ValidationAnomalyCategories
    description: str


def append_to_anomalies(
        out_anomalies: list[AnomalyDescriptor],
        category: ValidationAnomalyCategories,
        reason: str,
        logger: Optional[Logger],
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


def is_valid(
        eop: DataTree,
        validation_mode: Optional[ValidationMode] = None,
) -> tuple[bool, List[AnomalyDescriptor]]:
    if eop.cpm.product_kind == EOPRODUCT_CATEGORY:
        from eopf.product.datatree_product_validation import is_valid_product

        return is_valid_product(eop, validation_mode=validation_mode)
    if eop.cpm.product_kind == EOCONTAINER_CATEGORY:
        from eopf.product.datatree_container_validation import is_valid_container

        return is_valid_container(eop, validation_mode=validation_mode)

    raise ValueError("Unknown product kind")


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
    required: bool = True  # attribute must be present
    dont_look_under: bool = False  # Don't look for sub node as they are instance dependent (creation date etc)
    # Optional compiled regex pattern
    value_regex: str | Pattern[str] | None = Field(
        default=None,
        description="Optional regex the attribute value must match.",
    )
    # INTERNAL normalized field — always Pattern[str] | None
    _regex_compiled: Optional[Pattern[str]] = PrivateAttr(default=None)

    @field_validator("value_regex", mode="before")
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
    def serialize_regex(self, v: str | Pattern[str] | None) -> Optional[str]:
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
        attrs_jsonschema: Optional[Dict[str, Any]],
        mode: ModelValidationMode,
        out_anomalies: list[AnomalyDescriptor],
        logger: Optional[Logger],
) -> None:
    """
    Validate attrs against the schema

    Parameters
    ----------
    eo_object : DataTree | Dataset | DataArray,
    attrs_jsonschema
    mode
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
        attrs_constraints: Optional[Dict[str, "AttributeModel"]],
        mode: ModelValidationMode,
        out_anomalies: list[AnomalyDescriptor],
        logger: Optional[Logger],
) -> None:
    """
    validate attrs when its a list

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
                        f"Attribute {attr_name} value {attr_value} is not matching the regex {constraint.value_regex} from the model",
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


def _has_oblivion_ancestors(path: str, attrs_constraints: Dict[str, "AttributeModel"]) -> bool:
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


############################################
#   STAC validation part
############################################


def check_stac_validity(
        product: DataTree,
        out_anomalies: List[AnomalyDescriptor],
        logger: Optional[Logger],
) -> None:
    """
    Check if the input product has a valid STAC.
    A generic EOProduct validation is applied for all products.
    What's more, if the product type is defined, a product validation based on the templates data structure
    is also applied.

    Parameters
    ----------
        product (DataTree): input DataTree
        validation_mode (str): selected validation mode: possible values
    """
    # STAC metadata check
    stac_utils_folder = os.path.join(EOPF_CPM_PATH, "product", "stac_extensions")

    if "stac_discovery" not in product.attrs:
        append_to_anomalies(
            out_anomalies,
            "STAC",
            "No stac_discovery dict in products attributes, cancelling STAC validation",
            logger,
        )
        return

    stac_discovery_data = product.attrs["stac_discovery"]
    if not isinstance(stac_discovery_data, dict):
        append_to_anomalies(
            out_anomalies,
            "STAC",
            "stac_discovery in products attributes is not a dict, cancelling STAC validation",
            logger,
        )
        return

    check_stac_mandatory_list(stac_discovery_data, out_anomalies, logger)
    stac_item = AnyPath(stac_utils_folder) / STAC_ITEM_SCHEMA
    validate_against_jsonschema_file(stac_item, stac_discovery_data, out_anomalies, logger)
    extensions = extract_stac_extensions(stac_discovery_data, logger)
    check_stac_extensions_list(stac_discovery_data, extensions, out_anomalies, logger)
    # Validate STAC metadata with the stac item standard schema + possible STAC extensions
    check_stac_schemas_validity(stac_discovery_data, extensions, stac_utils_folder, out_anomalies, logger)
    # Additional checks implicit on STAC:
    check_stac_geometry(stac_discovery_data, out_anomalies, logger)


def extract_stac_extensions(
        product_stac_dict: Dict[str, Any],
        logger: Optional[Logger],
) -> Dict[str, Tuple[str, str, str]]:
    """
    Check if all mandatory STAC extensions are listed in the stac_extension list


    Check also that all properties keyword are linked to its extension in the list

    Parameters
    ----------
        product_stac_dict (dict): stac_discovery metadata of the product
        path_to_stac_data (str): path to STAC standard schema and extensions
    """
    res: Dict[str, Tuple[str, str, str]] = {}
    if "stac_extensions" in product_stac_dict:
        for url in product_stac_dict["stac_extensions"]:
            parsed = urlparse(url)
            parts = parsed.path.strip("/").split("/")
            name = parts[-3]  # 'eopf-stac-extension'
            version = parts[-2]  # v1.2.0
            res[name] = (name, version, url)

    return res


def check_stac_mandatory_list(
        product_stac_dict: dict[Hashable, Any],
        out_anomalies: List[AnomalyDescriptor],
        logger: Optional[Logger],
) -> None:
    """
    Chack that list of mandatory stac extension is in the attrs

    Parameters
    ----------
    product_stac_dict
    out_anomalies
    logger

    Returns
    -------

    """
    for p in MANDATORY_STAC_ATTR:
        try:
            resolve_path_in_dict(product_stac_dict, p)
        except KeyError:
            append_to_anomalies(
                out_anomalies,
                "STAC",
                f"STAC attributes {p} not found in STAC metadatas",
                logger,
            )


def check_stac_extensions_list(
        product_stac_dict: dict[str, Any],
        extensions: Dict[str, Tuple[str, str, str]],
        out_anomalies: List[AnomalyDescriptor],
        logger: Optional[Logger],
) -> None:
    """
    Validate that used extension are in the stac list,
    validates that stac extension for used attr are here also

    Parameters
    ----------
    product_stac_dict
    extensions
    out_anomalies
    logger

    Returns
    -------

    """
    for ext in MANDATORY_STAC_EXTENSIONS:
        if ext not in extensions:
            append_to_anomalies(
                out_anomalies,
                "STAC",
                f"Mandatory extension {ext} not listed in stac_extensions",
                logger,
            )
    check_stac_extension_usage(product_stac_dict, extensions, out_anomalies, logger)


def check_stac_extension_usage(
        product_stac_dict: dict[str, Any],
        extensions: Dict[str, Tuple[str, str, str]],
        out_anomalies: List[AnomalyDescriptor],
        logger: Optional[Logger],
) -> None:
    """

    Parameters
    ----------
    product_stac_dict
    extensions
    out_anomalies
    logger

    Returns
    -------

    """
    # For each attribute, check if the latter is linked to a STAC extension, if yes
    # load the associated json schema of the extension and validate the STAC attribute according
    # to this schema
    used_extension_list = []
    for key, _ in product_stac_dict.items():
        # STAC extension validation
        if key == "properties":
            for prop_key, _ in product_stac_dict[key].items():
                if ":" in prop_key:
                    extension = prop_key.split(":")[0]
                    extension = KEYWORD_TO_EXTENSION.get(extension, extension)
                    used_extension_list.append(extension)
    ext_to_search = list(sorted(set(used_extension_list)))
    for ext in ext_to_search:
        if ext not in extensions:
            append_to_anomalies(
                out_anomalies,
                "STAC",
                f"Extension {ext} used in properties but not listed in stac_extensions",
                logger,
            )
    for ext in extensions:
        if ext not in ext_to_search:
            append_to_anomalies(
                out_anomalies,
                "STAC",
                f"Extension {ext} listed in stac_extensions but not used",
                logger,
            )


def check_stac_geometry(
        product_stac_dict: dict[str, Any],
        out_anomalies: List[AnomalyDescriptor],
        logger: Optional[Logger],
) -> None:
    """

    Parameters
    ----------
    product_stac_dict
    extensions
    out_anomalies
    logger

    Returns
    -------

    """
    if "geometry" in product_stac_dict:
        if "type" in product_stac_dict["geometry"]:
            if product_stac_dict["geometry"]["type"] == "Polygon":
                for idx, linear_ring in enumerate(product_stac_dict["geometry"]["coordinates"]):
                    if not linear_ring[0] == linear_ring[-1]:
                        append_to_anomalies(
                            out_anomalies,
                            "STAC",
                            f"Linear ring {idx} in polygon is not closed",
                            logger,
                        )


def check_stac_schemas_validity(
        product_stac_dict: dict[str, Any],
        extensions: Dict[str, Tuple[str, str, str]],
        path_to_stac_data: str,
        out_anomalies: List[AnomalyDescriptor],
        logger: Optional[Logger],
) -> None:
    """Check that all elements from the STAC data follow the STAC standards (and STAC extensions)
    Check if STAC metadata of the input product have a valid format
    Links to the STAC item specifications:
    https://github.com/radiantearth/stac-spec/blob/master/item-spec/item-spec.md#item-fields

    Corresponding jsonschema:
    https://github.com/radiantearth/stac-spec/blob/master/item-spec/json-schema/item.json

    Parameters
    ----------
        product_stac_dict (dict): stac_discovery metadata of the product
        path_to_stac_data (str): path to STAC standard schema and extensions
    """
    for name, version, url in extensions.values():
        extension_local = AnyPath(path_to_stac_data) / "extensions" / f"{name}_{version}.json"
        if not extension_local.exists():
            if logger is not None:
                logger.warning(f"Extension {extension_local.path} doesn't exist in the CPM extension folder")
            extension_local = AnyPath(url)
        validate_against_jsonschema_file(extension_local, product_stac_dict, out_anomalies, logger)


def validate_against_jsonschema_file(
        extension_file_to_validate: AnyPath,
        attrs_dict: dict[str, Any],
        out_anomalies: list[AnomalyDescriptor],
        logger: Optional[Logger],
) -> None:
    """
    validate stac dict

    Parameters
    -----------
    extension_file_to_validate: AnyPath
    attrs_dict: dict[str, Any]
    out_anomalies: list[AnomalyDescriptor]
    logger: Logger

    """
    try:
        ext = file_utils.load_json_file(extension_file_to_validate)
    except FileNotFoundError:
        append_to_anomalies(
            out_anomalies,
            "STAC",
            f"Extension {extension_file_to_validate.path} not found !!!",
            logger,
        )
        return
    try:
        jsonschema.validate(attrs_dict, ext)
    except ValidationError as e:
        append_to_anomalies(
            out_anomalies,
            "STAC",
            f"Error validating STAC metadata with extension {extension_file_to_validate.path}: {e}",
            logger,
        )


###############################
# COMMON CHECKS
###############################


def check_attributes_top_category(
        product: DataTree,
        out_anomalies: List[AnomalyDescriptor],
        logger: Optional[Logger],
) -> None:
    # Check mandatory attribute categories exist in the EOProduct
    if any(key not in product.attrs for key in MANDATORY_TOP_ATTR_CATEGORY):
        append_to_anomalies(
            out_anomalies,
            "STRUCTURE",
            f"Missing top-level attribute category from the mandatory list: {MANDATORY_TOP_ATTR_CATEGORY} found {list(product.attrs.keys())} in {product.name}:{product.path}",
            logger,
        )
