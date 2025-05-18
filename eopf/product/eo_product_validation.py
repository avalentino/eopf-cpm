import os
import re
from dataclasses import dataclass
from enum import Flag, auto
from logging import Logger
from typing import Any, Callable, Dict, List, Literal, Optional, Tuple, Union
from urllib.parse import urlparse

import dask.array as da
import jsonschema
import numpy as np
from jsonschema.exceptions import ValidationError
from pydantic import BaseModel, Field, field_validator

from eopf import EOConfiguration, EOLogging
from eopf.common import file_utils
from eopf.common.constants import EOPF_CPM_PATH
from eopf.common.file_utils import AnyPath, load_json_file
from eopf.common.functions_utils import (
    get_all_paths_in_dict,
    nested_dict_from_paths,
    resolve_path_in_dict,
)
from eopf.product.eo_group import EOGroup
from eopf.product.eo_product import EOProduct
from eopf.product.eo_variable import EOVariable

EOConfiguration().register_requested_parameter(
    name="model__folder",
    default_value=os.path.join(EOPF_CPM_PATH.path, "product", "models"),
    param_is_optional=True,
    description="path to the folder where pydantic models are stored",
)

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

# Definition of mandatory and optional elements
MANDATORY_GROUPS = ("measurements",)
OPTIONAL_GROUPS = ("quality", "conditions")

MANDATORY_VARIABLE_ATTRS = ("long_name", "short_name", "dtype")
OPTIONAL_VARIABLE_ATTRS = (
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
)

# STAC CONSTANTS
STAC_ITEM_SCHEMA = "stac_item_schema_v1.1.0.json"
MANDATORY_STAC_EXTENSIONS = ["eopf-stac-extension"]
KEYWORD_TO_EXTENSION = {"eopf": "eopf-stac-extension"}


# ------------------------------------ EOPRODUCT validation rules ------------------------------------

# ---------- Summary of the workflow for product validation

#   * Whatever the input product, we apply the following:
#     - A "generic validation" which checks that all mandatory
#       elements are present + some basic rules
#     (e.g. a group cannot be empty,...)
#     - A metadata validation (to validate STAC metadata + other metadata)


# ---------- Validation rules for EOGroup:

#   - An EOGroup cannot be empty (must contain at least one sub group or variable)
#   - An EOGroup cannot contain other elements than EOGroups, EOVariables and attributes
#   (this rule is already verified through the setitem method of the EOProduct)
#   - Mandatory groups: measurements
#   - Possible groups: quality and conditions
#   - It is possible to have two groups
#   - Group attributes can be empty

# ---------- Validation rules for EOVariables:

#   - No scalar variables (= no scalar with empty dimensions + no scalar with dimensions “one”)
#   - Variable attributes cannot be empty (mandatory variables required)
#   - Mandatory variable attributes: long_name, short_name
#   - Possible variable attributes: units, standard_name, flag_masks, flag_values, flag_meanings, scale_factor,
#     add_offset, valid_min,
#     valid_max, fill_value, coordinates, dimensions

# ---------- Validation for top-level attributes in an EOPRoduct

# * STAC metadata:
#   - Generic validation:
# 	    . Mandatory STAC extensions in stac_extensions list: eopf, stac base 1.1.0
#       . Verify list of extensions : if one is missing or not used in the properties
#       . Validate against extensions schemas listed
#   - If the schema is available in the CPM install it will use it else it will download it

# * Other metadata:
# 	- Generic validation: No particular restrictions
#   - Template validation: other metadata should respect the template

ValidationAnomalyCategories = Literal["STRUCTURE", "STAC", "MODEL"]


class ValidationMode(Flag):

    STRUCTURE = auto()
    STAC = auto()
    MODEL = auto()


@dataclass
class AnomalyDescriptor:
    category: ValidationAnomalyCategories
    description: str


def is_valid_product(
    product: EOProduct,
    validation_mode: Optional[ValidationMode] = None,
) -> tuple[bool, List[AnomalyDescriptor]]:
    """
    Returns a boolean indicating the validity of the product
    And the list of anomalies

    Parameters
    ----------
        product (EOProduct): input EOProduct
        validation_mode (str): selected validation mode: possible values:
            - STRUCTURE : only verify structure
            - STAC : STAC attr validation
            - MODEL : validate against pydantic model
    Returns
    -------
        Boolean indicating whether a product is valid
        List of anomalies, empty if none found
    """
    logger = EOLogging().get_logger("eopf.product.validation")
    validation_mode = validation_mode if validation_mode is not None else ValidationMode.STRUCTURE

    anomalies: List[AnomalyDescriptor] = []
    checks_to_do: dict[ValidationMode, List[Callable[[Any, List[AnomalyDescriptor], Logger], None]]] = {
        ValidationMode.STRUCTURE: [check_eoproduct_validity],
        ValidationMode.STAC: [check_stac_validity],
        ValidationMode.MODEL: [check_model_validity],
    }

    # try:
    for m in ValidationMode:
        if m in validation_mode:
            for check in checks_to_do[m]:
                check(product, anomalies, logger)
    return len(anomalies) == 0, anomalies
    # except Exception as e:
    #    return (False, anomalies)


def append_to_anomalies(
    out_anomalies: list[AnomalyDescriptor],
    category: ValidationAnomalyCategories,
    reason: str,
    logger: Logger,
) -> None:
    out_anomalies.append(
        AnomalyDescriptor(
            category,
            reason,
        ),
    )
    logger.debug(reason)


############################################
#   Structure validation part
############################################


def check_eoproduct_validity(product: EOProduct, out_anomalies: List[AnomalyDescriptor], logger: Logger) -> None:
    """
    Check if the input product has a valid format.
    A generic EOProduct validation is applied for all products.
    What's more, if the product type is defined, a product validation based on the templates data structure
    is also applied.

    Parameters
    ----------
        product (EOProduct): input EOProduct
        validation_mode (str): selected validation mode: possible values
    """
    # ----------------- Generic checks
    # Check the mandatory and possible top-level groups
    if any(key not in product for key in MANDATORY_GROUPS):
        append_to_anomalies(
            out_anomalies,
            "STRUCTURE",
            f"Mandatory groups {MANDATORY_GROUPS} not present in the current product",
            logger,
        )
    if any(key not in OPTIONAL_GROUPS for key in [opt_key for opt_key in product if opt_key not in MANDATORY_GROUPS]):
        append_to_anomalies(
            out_anomalies,
            "STRUCTURE",
            f"Optional groups must be in the list: {OPTIONAL_GROUPS}",
            logger,
        )
    # Check mandatory attribute categories exist in the EOProduct
    if any(key not in product.attrs for key in MANDATORY_TOP_ATTR_CATEGORY):
        append_to_anomalies(
            out_anomalies,
            "STRUCTURE",
            f"Missing top-level attribute category from the mandatory list: {MANDATORY_TOP_ATTR_CATEGORY}",
            logger,
        )
    # Check that top-level groups are not empty
    for group_name, group in product.groups:
        if len(list(group)) == 0:
            append_to_anomalies(out_anomalies, "STRUCTURE", f"Group {group.path} cannot be empty", logger)
    # Generic check of the product structure
    for group in [group_data[1] for group_data in list(product.groups)]:
        check_group_validity(group, out_anomalies, logger)


def check_group_validity(group: EOGroup, out_anomalies: List[AnomalyDescriptor], logger: Logger) -> None:
    """
    Check if the input group has a valid format. Only a generic validation is done
    (the structure and the rules are verified).
    Parameters
    ----------
        group (EOGroup): input EOGroup
    """
    eoproduct_elem_list = [group[0] for group in list(group.groups)] + [var[0] for var in list(group.variables)]

    for sub_group in [group_data[1] for group_data in list(group.groups)]:
        # Check that subgroups are not empty
        if len(list(sub_group)) == 0:
            delimiter = "/"
            append_to_anomalies(
                out_anomalies,
                "STRUCTURE",
                f"Group {delimiter.join( list(sub_group.relative_path) + [sub_group.name],)} cannot be empty",
                logger,
            )
    for elem_name in eoproduct_elem_list:
        # Check variable format validity
        if isinstance(group[elem_name], EOGroup):
            check_group_validity(group[elem_name], out_anomalies, logger)  # type: ignore

        # Check subgroup format validity
        elif isinstance(group[elem_name], EOVariable):
            check_variable_validity(group[elem_name], out_anomalies, logger)  # type: ignore


def check_variable_validity(variable: EOVariable, out_anomalies: List[AnomalyDescriptor], logger: Logger) -> None:
    """
    Check if the input variable has a format matching the template

    Parameters
    ----------
        variable (EOVariable): input EOVariable
    """

    # ---------- Generic checks
    if variable.data.size == 0:
        append_to_anomalies(out_anomalies, "STRUCTURE", f"Data of EOVariable {variable.path} cannot be a empty", logger)
    if variable.data.size == 1:
        append_to_anomalies(
            out_anomalies,
            "STRUCTURE",
            f"Data of EOVariable {variable.path} cannot be a scalar",
            logger,
        )
    # Check variable attributes
    attr_list = list(variable.attrs.keys())

    # Check the mandatory and optional variable attributes
    for mandat_attr in MANDATORY_VARIABLE_ATTRS:
        if mandat_attr not in attr_list:
            append_to_anomalies(
                out_anomalies,
                "STRUCTURE",
                f"Mandatory attribute {mandat_attr} not present in {variable.name} variable attributes",
                logger,
            )
    # This needs to be simplified
    for attr in [opt_attr for opt_attr in attr_list if opt_attr not in MANDATORY_VARIABLE_ATTRS]:
        if attr not in OPTIONAL_VARIABLE_ATTRS:
            append_to_anomalies(
                out_anomalies,
                "STRUCTURE",
                f"""{variable.path}/{attr} not in optional variable attributes list:"""
                f"""{list(OPTIONAL_VARIABLE_ATTRS)}""",
                logger,
            )


############################################
#   STAC validation part
############################################


def check_stac_validity(product: EOProduct, out_anomalies: List[AnomalyDescriptor], logger: Logger) -> None:
    """
    Check if the input product has a valid STAC.
    A generic EOProduct validation is applied for all products.
    What's more, if the product type is defined, a product validation based on the templates data structure
    is also applied.

    Parameters
    ----------
        product (EOProduct): input EOProduct
        validation_mode (str): selected validation mode: possible values
    """
    # STAC metadata check
    stac_utils_folder = os.path.join(EOPF_CPM_PATH.path, "product", "stac_extensions")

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


def extract_stac_extensions(product_stac_dict: Dict[str, Any], logger: Logger) -> Dict[str, Tuple[str, str, str]]:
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
    product_stac_dict: dict[str, Any],
    out_anomalies: List[AnomalyDescriptor],
    logger: Logger,
) -> None:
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
    logger: Logger,
) -> None:
    for ext in MANDATORY_STAC_EXTENSIONS:
        if ext not in extensions:
            append_to_anomalies(
                out_anomalies,
                "STAC",
                f"Mandatory extension {ext} not listed in stac_extensions",
                logger,
            )
    # For each attribute, check if the latter is linked to a STAC extension, if yes
    # load the associated json schema of the extension and validate the STAC attribute according
    # to this schema
    used_extension_list = []
    for key, val in product_stac_dict.items():
        # STAC extension validation
        if key == "properties":
            for prop_key, prop_val in product_stac_dict[key].items():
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

    return


def check_stac_schemas_validity(
    product_stac_dict: dict[str, Any],
    extensions: Dict[str, Tuple[str, str, str]],
    path_to_stac_data: str,
    out_anomalies: List[AnomalyDescriptor],
    logger: Logger,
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
            extension_local = AnyPath(url)
        validate_against_jsonschema_file(extension_local, product_stac_dict, out_anomalies, logger)


def validate_against_jsonschema_file(
    extension_file_to_validate: AnyPath,
    product_stac_dict: dict[str, Any],
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger,
) -> None:
    # Check if the attribute validates the jsonschema
    try:
        ext = file_utils.load_json_file(extension_file_to_validate)
    except FileNotFoundError:
        append_to_anomalies(out_anomalies, "STAC", f"Extension {extension_file_to_validate.path} not found !!!", logger)
        return
    try:
        jsonschema.validate(product_stac_dict, ext)
    except ValidationError as e:
        append_to_anomalies(
            out_anomalies,
            "STAC",
            f"Error validating STAC metadata with extension {extension_file_to_validate.path}: {e}",
            logger,
        )


############################################
#   Contract validation part
############################################

"""
ModelValidationMode = Literal["EXACT", "AT_LEAST", "ANY"]
-> EXACT : must exactly match the model, no extra variable
-> AT_LEAST: must contains and validate at least the model, extra elements authorized
-> ANY: Will validate the model constraints on existing elements. an have more or less elements than the model

"""
ModelValidationMode = Literal["EXACT", "AT_LEAST", "ANY"]


class AttributeModel(BaseModel):
    required: bool = True  # attribute must be present


class EOVariableModel(BaseModel):
    dtype: str
    dims: List[str]
    required: bool = True

    @field_validator("dtype", mode="before")
    def normalize_dtype(cls, v: Any) -> str:
        return np.dtype(v).name if isinstance(v, (np.dtype, type)) else str(v)


class EOProductModel(BaseModel):
    product_type_regex: str
    variables: Dict[str, "EOVariableModel"] = Field(default_factory=dict)
    attrs: Dict[str, "AttributeModel"] = Field(default_factory=dict)
    # Will retain a jsonschema
    attrs_schema: Optional[Dict[str, Any]] = None


def validate_product_against_model(
    product: EOProduct,
    model: EOProductModel,
    mode: ModelValidationMode,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger,
) -> None:
    if product.product_type is None:
        append_to_anomalies(
            out_anomalies,
            "MODEL",
            "Input product type is None",
            logger,
        )
    elif not re.fullmatch(model.product_type_regex, product.product_type):
        append_to_anomalies(
            out_anomalies,
            "MODEL",
            f"Wrong product type detected on product {product.product_type} doesn't match {model.product_type_regex}",
            logger,
        )
    var_list = []
    for var in product.walk():
        if isinstance(var, EOVariable):
            var_list.append(var.path)
            if var.path in model.variables:
                validate_variable(var, model.variables[var.path], mode, out_anomalies, logger)

            elif mode == "EXACT":
                append_to_anomalies(
                    out_anomalies,
                    "MODEL",
                    f"Variable {var.path} not found in model but is in {product.name}",
                    logger,
                )
    if mode == "EXACT" or mode == "AT_LEAST":
        for var_path, var_constraint in model.variables.items():
            if var_path not in var_list and var_constraint.required:
                append_to_anomalies(
                    out_anomalies,
                    "MODEL",
                    f"Variable {var_path} not found in product {product.name}",
                    logger,
                )
    validate_attrs_schema(product, model.attrs_schema, mode, out_anomalies, logger)
    validate_attrs_list(product, model.attrs, mode, out_anomalies, logger)


def validate_variable(
    variable: EOVariable,
    model: EOVariableModel,
    mode: ModelValidationMode,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger,
) -> None:
    if str(variable.dtype) != model.dtype:
        append_to_anomalies(
            out_anomalies,
            "MODEL",
            f"Wrong dtype detected on variable {variable.name}: {variable.dtype} != {model.dtype}",
            logger,
        )
    if list(variable.dims) != model.dims:
        append_to_anomalies(
            out_anomalies,
            "MODEL",
            f"Wrong dims detected on variable {variable.name} : {list(variable.dims)} != {model.dims}",
            logger,
        )


def validate_attrs_schema(
    eo_object: Union[EOGroup, EOVariable],
    attrs_jsonschema: Optional[Dict[str, Any]],
    mode: ModelValidationMode,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger,
) -> None:
    if attrs_jsonschema:
        try:
            jsonschema.validate(eo_object.attrs, schema=attrs_jsonschema)
        except ValidationError as e:
            append_to_anomalies(out_anomalies, "MODEL", f"Error validating schema on {e}", logger)


def validate_attrs_list(
    eo_object: Union[EOGroup, EOVariable],
    attrs_constraints: Dict[str, "AttributeModel"],
    mode: ModelValidationMode,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger,
) -> None:
    for attr_name, constraint in attrs_constraints.items():
        try:
            resolve_path_in_dict(eo_object.attrs, attr_name)
        except KeyError:
            if constraint.required and (mode == "EXACT" or mode == "AT_LEAST"):
                append_to_anomalies(
                    out_anomalies,
                    "MODEL",
                    f"Attribute {attr_name} not available in {eo_object.name}",
                    logger,
                )


def check_model_validity(product: EOProduct, out_anomalies: List[AnomalyDescriptor], logger: Logger) -> None:
    """
    Check if the input product is valid against it's model.
    .

    Parameters
    ----------
        product (EOProduct): input EOProduct
        validation_mode (str): selected validation mode: possible values
    """
    # STAC metadata check
    logger.debug("Validating model of the EOProduct...")
    models_folder = EOConfiguration().get("model__folder")
    if product.product_type is None:
        append_to_anomalies(out_anomalies, "MODEL", f"No product type found in product {product.name}", logger)
        return

    model_local = AnyPath.cast(models_folder) / f"{product.product_type}.json"
    if not model_local.exists():
        append_to_anomalies(
            out_anomalies,
            "MODEL",
            f"No product type model {model_local.path} found in folder {models_folder}",
            logger,
        )
        return

    data = load_json_file(model_local)
    loaded = EOProductModel(**data)
    #
    validate_product_against_model(product, loaded, "EXACT", out_anomalies, logger)


##############################################
# Model utility functions
################################################


def product_to_model(product: EOProduct) -> EOProductModel:

    return EOProductModel(
        product_type_regex=product.product_type if product.product_type is not None else ".*",
        attrs={p: AttributeModel() for p in get_all_paths_in_dict(product.attrs)},
        variables={
            p.path: EOVariableModel(dims=list(p.dims), dtype=(str(p.dtype) if p.dtype is not None else "float64"))
            for p in product.walk()
            if isinstance(p, EOVariable)
        },
    )


def product_to_model_json_file(product: EOProduct, filepath: AnyPath) -> None:
    with filepath.open("w") as f:
        f.write(product_to_model(product).model_dump_json(indent=4, exclude_unset=True))


def model_to_product(model: EOProductModel) -> EOProduct:

    result = EOProduct(
        product_type=model.product_type_regex,
        name="TOBEDEFINED",
        attrs=nested_dict_from_paths(list(model.attrs.keys())),
    )
    for gr_name, constraint in model.variables.items():

        result[gr_name] = EOVariable(
            dims=tuple(constraint.dims),
            data=da.zeros([50] * len(constraint.dims), dtype=constraint.dtype, chunks=[10] * len(constraint.dims)),
        )
        var = result[gr_name]
        var_parent = var.parent
        if isinstance(var, EOVariable) and isinstance(var_parent, EOGroup):
            for dim in constraint.dims:
                var_parent[dim] = EOVariable(
                    dims=(dim,),
                    data=da.arange(50, dtype="int16", chunks=(10,)),
                )
            var.assign_coords({dim: var_parent[dim] for dim in constraint.dims})

    return result
