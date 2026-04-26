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
datatree_product_validation.py

EOProduct validation implementation

"""

import re
from logging import Logger
from pathlib import Path
from typing import Any, Callable, Dict, Hashable, List, Optional

import dask.array as da
import numpy as np
import xarray
from pydantic import BaseModel, field_validator
from xarray import DataArray, DataTree

from eopf import EOConfiguration, EOLogging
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
    PROCESSING_HISTORY_ATTR,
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
from eopf.common.file_utils import load_json_file
from eopf.common.functions_utils import get_all_paths_in_dict, nested_dict_from_paths, validate_semver
from eopf.product.datatree_stac_validation import check_stac_validity
from eopf.product.datatree_validation import (
    AnomalyDescriptor,
    AttributeModel,
    ModelValidationMode,
    ValidationMode,
    append_to_anomalies,
    check_attributes_top_category,
    validate_attrs_against_jsonschema,
    validate_attrs_against_model,
)
from eopf.product.model_factory import EOPFModelFactory

EOConfiguration().register_requested_parameter(
    name="model__alt_folder",
    param_is_optional=True,
    description="Alternative path to the folder where pydantic models are stored",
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
    EOV_IS_SCALED,
    EOV_IS_MASKED,
    ZARR_EOV_ATTRS,
)


# ------------------------------------ EOPRODUCT validation rules ------------------------------------

# ---------- Summary of the workflow for product validation

#   * Whatever the input product, we apply the following:
#     - A "generic validation" which checks that all mandatory
#       elements are present + some basic rules
#     (e.g. a group cannot be empty,...)
#     - A metadata validation (to validate STAC metadata + other metadata)


# ---------- Validation rules for Tree Node:

#   - A DataSet can not be empty on the tree leafs
#   - Mandatory node: measurements
#   - Possible groups: quality and conditions
#   - It is possible to have two groups
#   - Group attributes can be empty

# ---------- Validation rules for DataArrays:

#   - No scalar variables (= no scalar with empty dimensions + no scalar with dimensions “one”)
#   - Variable attributes cannot be empty (mandatory variables required)
#   - Mandatory variable attributes: long_name, short_name
#   - Possible variable attributes: units, standard_name, flag_masks, flag_values, flag_meanings, scale_factor,
#     add_offset, valid_min,
#     valid_max, fill_value, coordinates, dimensions

# ---------- Validation for top-level attributes in an EOProduct

# * STAC metadata:
#   - Generic validation:
# 	    . Mandatory STAC extensions in stac_extensions list: eopf, stac base 1.1.0
#       . Verify list of extensions : if one is missing or not used in the properties
#       . Validate against extensions schemas listed
#   - If the schema is available in the CPM install it will use it else it will download it

# * Other metadata:
# 	- Generic validation: No particular restrictions
#   - Template validation: other metadata should respect the template


def is_valid_product(
    product: DataTree,
    validation_mode: Optional[ValidationMode] = None,
) -> tuple[bool, List[AnomalyDescriptor]]:
    """
    Returns a boolean indicating the validity of the product
    And the list of anomalies

    Parameters
    ----------
        product (DataTree): input DataTree
        validation_mode (str): selected validation mode: possible values:
            - STRUCTURE : only verify structure
            - CONFORMANCE : validate conformance with the ProductConvention (STAC/GEOZarr etc),
              including STAC and CPM metadata rules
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
        ValidationMode.CONFORMANCE: [check_stac_validity],
        ValidationMode.MODEL: [validate_product_against_installed_model],
        ValidationMode.NONE: [],
    }

    # try:
    for m in ValidationMode:
        if m in validation_mode:
            for check in checks_to_do[m]:
                check(product, anomalies, logger)
    return len(anomalies) == 0, anomalies


############################################
#   Structure validation part
############################################


def check_eoproduct_validity(
    product: DataTree,
    out_anomalies: List[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Check if the input product has a valid format.
    A generic DataTree validation is applied for all products.
    What's more, if the product type is defined, a product validation based on the templates data structure
    is also applied.

    Parameters
    ----------
    product: input DataTree
    out_anomalies: list of anomalies to fill
    logger: logger to use

    """
    # ----------------- Generic checks
    # Check the mandatory and possible top-level groups
    check_eoproduct_groups(product, out_anomalies, logger)
    # Check that the top categories are allowed
    check_attributes_top_category(product, out_anomalies, logger)
    # Check that top-level groups are not empty
    for group in product.children.values():
        if len(group.children) == 0:
            append_to_anomalies(
                out_anomalies,
                "STRUCTURE",
                f"Group {group.path} cannot be empty",
                logger,
            )
    # Generic check of the product structure
    for _, child in product.children.items():
        check_group_validity(child, out_anomalies, logger)


def check_eoproduct_groups(
    product: DataTree,
    out_anomalies: List[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Check if the product groups contains the mandatory and allowed optional and nothing else
    Parameters
    ----------
    product
    out_anomalies
    logger

    Returns
    -------

    """
    # Top-level group names in the DataTree
    present_groups = set(product.children.keys())
    # -- 1. Check mandatory groups are present --
    missing = [g for g in MANDATORY_GROUPS if g not in present_groups]
    if missing:
        append_to_anomalies(
            out_anomalies,
            "STRUCTURE",
            f"Missing mandatory groups: {missing} in {product.name}:{product.path}",
            logger,
        )
    # -- 2. Check OPTIONAL groups correctness --
    # optional groups appearing in the product
    optionals_present = present_groups - set(MANDATORY_GROUPS)
    # groups that are NOT in the allowed optional list
    invalid_optionals = [g for g in optionals_present if g not in OPTIONAL_GROUPS]
    if invalid_optionals:
        append_to_anomalies(
            out_anomalies,
            "STRUCTURE",
            f"Found invalid optional groups in {product.name}:{product.path}: {invalid_optionals}. Allowed optionals are: {OPTIONAL_GROUPS}",
            logger,
        )


def check_group_validity(
    tree: DataTree,
    out_anomalies: list[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Validate all nodes (groups) and variables in a DataTree.
    Uses subtree_with_keys for full traversal.
    """

    for rel_path, node in tree.subtree_with_keys:
        # ----------------------------------------------------
        # Skip root for "empty group" checks (optional)
        # ----------------------------------------------------
        if rel_path != "":
            is_empty = (node.ds is None or len(node.ds.data_vars) == 0) and len(node.children) == 0

            if is_empty:
                append_to_anomalies(
                    out_anomalies,
                    "STRUCTURE",
                    f"Group at '{rel_path}' (name='{node.name}') cannot be empty  in {tree.name}:{tree.path}",
                    logger,
                )

        # ----------------------------------------------------
        # Validate variables in this node's dataset
        # ----------------------------------------------------
        if node.ds is not None:
            for var_name, dar in node.ds.data_vars.items():
                check_variable_validity(
                    dar,
                    rel_path=rel_path,
                    var_name=str(var_name),
                    out_anomalies=out_anomalies,
                    logger=logger,
                )


def check_variable_validity(
    variable: DataArray,
    rel_path: str,
    var_name: str,
    out_anomalies: List[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Check if the input variable has a format matching the template

    Parameters
    ----------
        variable (EOVariable): input EOVariable
    """

    # ---- Reject true scalars (0D)
    if variable.ndim == 0:
        append_to_anomalies(
            out_anomalies,
            "STRUCTURE",
            f"Variable '{var_name}' in '{rel_path}' is a scalar (0D array).",
            logger,
        )
        return

    # ---- Reject empty arrays (lazy-safe!)
    if any(dim_size == 0 for dim_size in variable.sizes.values()):
        append_to_anomalies(
            out_anomalies,
            "STRUCTURE",
            f"Variable '{var_name}' in '{rel_path}' has an empty dimension: {dict(variable.sizes)}",
            logger,
        )
        return

    # ---- Reject single-value arrays (size == 1)
    if variable.size == 1:
        append_to_anomalies(
            out_anomalies,
            "STRUCTURE",
            (
                f"Variable '{var_name}' in '{rel_path}' contains only one value "
                f"(size == 1), invalid for EO measurements."
            ),
            logger,
        )
    # Check the variable attributes
    check_variable_attributes(variable, out_anomalies, logger)


def check_variable_attributes(
    variable: DataArray,
    out_anomalies: List[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """

    Parameters
    ----------
    variable : variable to check
    out_anomalies : list of anomalies to append to
    logger : logger to use

    Returns
    -------

    """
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
                f"""{variable.name}/{attr} not in optional variable attributes list:"""
                f"""{list(OPTIONAL_VARIABLE_ATTRS)}""",
                logger,
            )
    # Check if standard_name has unknown value
    if "standard_name" in attr_list and str(variable.attrs["standard_name"]).lower() == "unknown":
        append_to_anomalies(
            out_anomalies,
            "STRUCTURE",
            f"{variable.name}/standard_name has invalid 'unknown' value",
            logger,
        )


def check_coherent_dimension_product(
    product: DataTree,
    out_anomalies: List[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Perform a full traversal of a DataTree and validate global dimension coherence.

    Rules enforced:
    ---------------
    1. No variable may reuse the same dimension name twice.
       Example: dims=("x", "x") → anomaly.

    2. If two variables share the same dimension *name*, then that dimension
       must have consistent:
         - length
         - presence of coordinates (either all have coords or none)
         - coordinate values (must be identical)

    3. If the product intentionally mixes resolutions, different dimension *names*
       must be used (e.g. x_10m, x_20m). Length mismatches are treated as anomalies.

    Parameters
    ----------
    product : DataTree
        The tree containing datasets and variables to validate.
    out_anomalies : List[AnomalyDescriptor]
        Mutable list into which anomalies are appended.
    logger : Optional[Logger]
        Logger for structured reporting (may be None).
    """

    dim_info: dict[Hashable, dict[str, Any]] = {}

    for rel_path, node in product.subtree_with_keys:
        if node.ds is None:
            continue

        for var_name, dar in node.ds.data_vars.items():
            _check_duplicate_dims(dar, rel_path, str(var_name), out_anomalies, logger)
            _process_variable_dims(
                dar,
                rel_path,
                str(var_name),
                dim_info,
                out_anomalies,
                logger,
            )


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------


def _check_duplicate_dims(
    dar: DataArray,
    rel_path: str,
    var_name: str,
    out_anomalies: List[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Check that a single DataArray does not reuse a dimension name.

    Parameters
    ----------
    dar : DataArray
        The variable to inspect.
    rel_path : str
        Path of the dataset within the DataTree.
    var_name : str
        Name of the variable being inspected.
    out_anomalies : List[AnomalyDescriptor]
        Output anomaly list.
    logger : Optional[Logger]
        Logger for structured reporting.
    """
    if len(set(dar.dims)) != len(dar.dims):
        append_to_anomalies(
            out_anomalies,
            "STRUCTURE",
            (f"Variable '{var_name}' at '{rel_path}' reuses the same dimension name more than once: dims={dar.dims}"),
            logger,
        )


def _process_variable_dims(
    dar: DataArray,
    rel_path: str,
    var_name: str,
    dim_info: dict[Hashable, dict[str, Any]],
    out_anomalies: List[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Process all dimensions of a variable and compare them against the global dimension registry.

    Performs:
    - First-occurrence registration of a dimension name.
    - Length consistency checks.
    - Coordinate presence consistency checks.
    - Coordinate value consistency checks.

    Parameters
    ----------
    dar : DataArray
        Variable whose dimensions are being validated.
    rel_path : str
        Path of the variable in the DataTree.
    var_name : str
        Name of the variable.
    dim_info : dict
        Registry storing the first observed state for each dimension name.
        Keys are dimension names, values are dicts containing "length",
        "coords", "path", and "variable".
    out_anomalies : List[AnomalyDescriptor]
        Output anomaly list.
    logger : Optional[Logger]
        Logger for structured reporting.
    """

    for dim in dar.dims:
        length = dar.sizes[dim]
        coords = dar.coords.get(dim)

        if dim not in dim_info:
            dim_info[dim] = {
                "length": length,
                "coords": coords,
                "path": rel_path,
                "variable": var_name,
            }
            continue

        ref = dim_info[dim]
        if length != ref["length"]:
            append_to_anomalies(
                out_anomalies,
                "STRUCTURE",
                (
                    f"Dimension '{dim}' has inconsistent lengths: "
                    f"{length} at {rel_path}/{var_name}, but "
                    f"{ref['length']} at {ref['path']}/{ref['variable']}. "
                    "If resolutions differ, use dimension names x_10m, x_20m, etc."
                ),
                logger,
            )
        if (coords is None) != (ref["coords"] is None):
            append_to_anomalies(
                out_anomalies,
                "STRUCTURE",
                (
                    f"Dimension '{dim}' coordinate presence mismatch: "
                    f"{'missing' if coords is None else 'present'} at {rel_path}/{var_name}, "
                    f"but {'missing' if ref['coords'] is None else 'present'} "
                    f"at {ref['path']}/{ref['variable']}."
                ),
                logger,
            )
        if coords is not None and ref["coords"] is not None and not coords.equals(ref["coords"]):
            append_to_anomalies(
                out_anomalies,
                "STRUCTURE",
                (
                    f"Dimension '{dim}' has inconsistent coordinate values between "
                    f"{rel_path}/{var_name} and {ref['path']}/{ref['variable']}. "
                    "If grids differ, use different dimension names."
                ),
                logger,
            )


############################################
#   Product Contract validation part
############################################


class EOVariableModel(BaseModel):
    """
    Pydantic model for variable validation
    """

    dtype: Optional[str] = None
    dims: Optional[List[str]] = None
    attrs: Optional[Dict[str, "AttributeModel"]] = None
    # Will retain a jsonschema
    attrs_schema: Optional[Dict[str, Any]] = None
    required: bool = True

    @field_validator("dtype", mode="before")
    def normalize_dtype(cls, v: Any) -> Optional[str]:
        return np.dtype(v).name if isinstance(v, (np.dtype, type)) else str(v) if v is not None else None


class EOProductModel(BaseModel):
    """
    Pydantic model describing constraints for an EOProduct ``DataTree``.

    Notes
    -----
    This model is used in different validation contexts:

    - final published product validation
    - intermediate/internal product validation
    - nested product validation inside containers

    The model therefore remains flexible:

    - ``product_type=None`` means no type constraint
    - ``product_version=None`` means no version constraint
    - ``model_version`` is metadata about the validation model itself and is
      not compared against the validated product

    Matching semantics depend on the validation context:


    """

    product_type: str | None = None
    processing_version: str | None = None
    model_version: str | None = None

    variables: Optional[Dict[str, "EOVariableModel"]] = None
    attrs: Optional[Dict[str, "AttributeModel"]] = None
    attrs_schema: Optional[Dict[str, Any]] = None
    required: bool = True

    @field_validator("product_type")
    @classmethod
    def _validate_product_type(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()
        if not value:
            raise ValueError("product_type cannot be empty")

        return value

    @field_validator("processing_version", "model_version")
    @classmethod
    def _validate_semver(cls, value: str | None) -> str | None:
        if value is None:
            return value
        validate_semver(value)
        return value


def validate_product_against_installed_model(
    product: DataTree,
    out_anomalies: List[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Validate a product against its resolved installed model.

    The model is resolved from the configured model repository using the
    product ``product_type`` and ``product_version`` metadata, then loaded
    and applied to the input container.


    Parameters
    ----------
    product
        Input EOProduct Datatree to validate.
    out_anomalies
        Output anomaly list.
    logger
        Logger used to emit diagnostics.

    Returns
    -------
    None
        Detected issues are appended to ``out_anomalies``.
    """

    if product.cpm.product_type is None:
        append_to_anomalies(
            out_anomalies,
            "MODEL",
            f"No product type found in product {product.name}",
            logger,
        )
        return

    if product.cpm.processing_version is None:
        append_to_anomalies(
            out_anomalies,
            "MODEL",
            f"No processing_version found in product '{product.name}' for product_type={product.cpm.product_type}",
            logger,
        )
        return

    try:
        model_factory = EOPFModelFactory()
        model_local = model_factory.get_model_path(
            product_type=product.cpm.product_type,
            processing_version=product.cpm.processing_version,
        )
    except Exception as exc:
        append_to_anomalies(
            out_anomalies,
            "MODEL",
            str(exc),
            logger,
        )
        return

    if logger is not None:
        logger.debug(f"Found model file: {model_local}")
    data = load_json_file(model_local)
    loaded = EOProductModel(**data)
    validate_product_against_model(product, loaded, "EXACT", out_anomalies, logger)


def validate_product_against_model(
    product: DataTree,
    model: EOProductModel,
    mode: ModelValidationMode,
    out_anomalies: list[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Validate a product against an :class:`EOProductModel`.

    This function verifies that the input product matches the metadata,
    variables and attribute constraints defined by the supplied model.



    Additional checks
    -----------------
    After metadata checks, the function validates:

    - declared variables
    - required variables
    - attributes against JSON schema rules
    - attributes against explicit attribute model definitions

    Parameters
    ----------
    product : DataTree
        Product to validate.

    model : EOProductModel
        Validation model describing expected structure and metadata.

    mode : ModelValidationMode
        Validation strictness / anomaly handling mode.

    out_anomalies : list[AnomalyDescriptor]
        Output list populated with detected anomalies.

    logger : Logger | None
        Optional logger used to emit validation diagnostics.


    Returns
    -------
    None
        Detected issues are appended to ``out_anomalies``.
    """
    _validate_product_type(product, model, out_anomalies, logger)
    _validate_product_version(product, model, out_anomalies, logger)
    var_list: list[str] = validate_product_variables_against_model(product, model, mode, out_anomalies, logger)
    validate_required_variables_against_model(product, var_list, model, mode, out_anomalies, logger)
    validate_attrs_against_jsonschema(product, model.attrs_schema, mode, out_anomalies, logger)
    validate_attrs_against_model(product, model.attrs, mode, out_anomalies, logger)


def _validate_product_type(
    product: DataTree,
    model: EOProductModel,
    out_anomalies: list["AnomalyDescriptor"],
    logger: Optional[Logger],
) -> None:
    if model.product_type is None:
        return

    if product.cpm.product_type is None:
        append_to_anomalies(
            out_anomalies,
            "MODEL",
            "Input product type is None",
            logger,
        )
        return

    if re.fullmatch(model.product_type, product.cpm.product_type) is None:
        append_to_anomalies(
            out_anomalies,
            "MODEL",
            f"Wrong product type detected on product {product.cpm.product_type} "
            f"doesn't match {model.product_type} on product {product.name}",
            logger,
        )


def _validate_product_version(
    product: DataTree,
    model: EOProductModel,
    out_anomalies: list["AnomalyDescriptor"],
    logger: Optional[Logger],
) -> None:
    if model.processing_version is not None:
        if product.cpm.processing_version is None:
            append_to_anomalies(
                out_anomalies,
                "MODEL",
                "Input product version is None",
                logger,
            )
        elif product.cpm.processing_version != model.processing_version:
            append_to_anomalies(
                out_anomalies,
                "MODEL",
                f"Wrong product version detected on product {product.cpm.processing_version} "
                f"doesn't match model {model.processing_version} on product {product.name}",
                logger,
            )


def validate_product_variables_against_model(
    product: DataTree,
    model: EOProductModel,
    mode: ModelValidationMode,
    out_anomalies: list[AnomalyDescriptor],
    logger: Optional[Logger],
) -> list[str]:
    """

    Parameters
    ----------
    product
    model
    mode
    out_anomalies
    logger

    Returns
    -------

    """

    var_paths: list[str] = []

    # Normalize model variables mapping
    model_vars: dict[str, Any] = model.variables or {}

    exact_mode = mode == "EXACT"

    # Traverse the whole tree once
    for rel_path, node in product.subtree_with_keys:
        ds = node.ds
        if ds is None:
            continue

        # rel_path is "" at root, "measurements/image", etc.
        base_path = "" if rel_path == "" else f"/{rel_path}"

        for (
            var_name,
            dar,
        ) in ds.data_vars.items():  # dar = DataArray, avoid clashing with dask.array "da"
            # Build a full path similar to old EOVariable.path (e.g. "/measurements/image/b01")
            full_path = f"{base_path}/{var_name}" if base_path else f"/{var_name}"

            var_paths.append(full_path)

            model_spec = model_vars.get(full_path)

            if model_spec is not None:
                # Variable exists in the model → validate it
                validate_variable(
                    variable=dar,
                    model=model_spec,
                    mode=mode,
                    out_anomalies=out_anomalies,
                    logger=logger,
                )
            elif exact_mode:
                # In EXACT mode, extra variables (present in product but not in model) are not allowed
                append_to_anomalies(
                    out_anomalies,
                    "MODEL",
                    (f"Variable '{full_path}' is present in product '{product.name}' but is not defined in the model."),
                    logger,
                )
    return var_paths


def validate_required_variables_against_model(
    product: DataTree,
    var_list: list[str],
    model: EOProductModel,
    mode: ModelValidationMode,
    out_anomalies: list[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """

    Parameters
    ----------
    product
    var_list
    model
    mode
    out_anomalies
    logger

    Returns
    -------

    """
    if mode in ("EXACT", "AT_LEAST") and model.variables is not None:
        for var_path, var_constraint in model.variables.items():
            if var_path not in var_list and var_constraint.required:
                append_to_anomalies(
                    out_anomalies,
                    "MODEL",
                    f"Variable {var_path} not found in product {product.name} but defined in model",
                    logger,
                )


def validate_variable(
    variable: DataArray,
    model: EOVariableModel,
    mode: ModelValidationMode,
    out_anomalies: list[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Validate a variable against its model

    Parameters
    ----------
    variable
    model
    mode
    out_anomalies
    logger

    Returns
    -------

    """
    var_name = variable.name or "<unnamed>"

    # --- dtype check ---
    if model.dtype is not None:
        # Normalize to string for comparison, but allow numpy dtypes / aliases
        actual_dtype = str(variable.dtype)
        expected_dtype = str(model.dtype)
        if actual_dtype != expected_dtype:
            append_to_anomalies(
                out_anomalies,
                "MODEL",
                f"Wrong dtype detected on variable '{var_name}': {actual_dtype} != {expected_dtype}",
                logger,
            )

    # --- dims check (order-sensitive, like xarray) ---
    if model.dims is not None:
        actual_dims = list(variable.dims)
        expected_dims = list(model.dims)
        if actual_dims != expected_dims:
            append_to_anomalies(
                out_anomalies,
                "MODEL",
                f"Wrong dims detected on variable '{var_name}': {actual_dims} != {expected_dims}",
                logger,
            )

    validate_attrs_against_jsonschema(variable, model.attrs_schema, mode, out_anomalies, logger)
    validate_attrs_against_model(variable, model.attrs, mode, out_anomalies, logger)


################################################
# EOProduct Model utility functions
################################################


def product_to_model(product: DataTree) -> EOProductModel:
    """
    Generate an :class:`EOProductModel` from a DataTree-based product.

    This helper is intended to bootstrap a validation model from an existing
    product. The generated model reflects the current product metadata and
    structure, but may still require manual cleanup or broadening afterwards
    depending on the intended usage.

    In particular:
    - ``product_type`` is copied as-is from the product when available
    - ``product_version`` is copied as-is from the product when available
    - missing metadata is left unconstrained with ``None``

    The returned model is therefore suitable as a starting point for:
    - final product models
    - intermediate processing product models
    - shared container child product models

    Parameters
    ----------
    product
        Input product.

    Returns
    -------
    EOProductModel
        Generated product model.
    """
    product_type: str | None = product.cpm.product_type
    product_version: str | None = product.cpm.processing_version

    product_attrs_model = {path: AttributeModel() for path in get_all_paths_in_dict(dict(product.attrs))}

    variables_model = _fill_variables_model(product)

    model = EOProductModel(
        product_type=product_type,
        processing_version=product_version,
        attrs=product_attrs_model,
        variables=variables_model,
    )

    return _post_process_model(model)


def _fill_variables_model(product: DataTree) -> dict[str, EOVariableModel]:
    # ---- variable-level models ----
    variables_model: dict[str, EOVariableModel] = {}

    # Walk whole tree and collect DataArrays
    for rel_path, node in product.subtree_with_keys:
        ds = node.ds
        if ds is None:
            continue

        base_path = "" if rel_path == "" else f"/{rel_path}"

        for var_name, dar in ds.data_vars.items():  # dar = DataArray
            # Build EO-style full path: "/measurements/image/b01"
            full_path = f"{base_path}/{var_name}" if base_path else f"/{var_name}"

            variables_model[full_path] = EOVariableModel(
                dims=[str(d) for d in dar.dims],
                dtype=str(dar.dtype) if dar.dtype is not None else "float64",
                attrs={p: AttributeModel() for p in get_all_paths_in_dict(dict(dar.attrs))},
            )
    return variables_model


def _post_process_model(model: EOProductModel) -> EOProductModel:
    """
    Post process function after automatic constrained model generation to modify some points that we know are not
    fixed from one product to another but the product is still valid (exemple: Processing_History might differ
    between two products, but they still valid)

    Parameters
    ----------
    model

    Returns
    -------
    model updated

    """
    new_attrs = {}
    if model.attrs is None:
        return model
    for p, v in model.attrs.items():
        if "processing_history" in p:
            continue
        if "stac_discovery/properties/processing:software" in p:
            continue
        new_attrs[p] = v
    new_attrs["processing_history"] = AttributeModel(required=False, dont_look_under=True)
    new_attrs["stac_discovery/properties/processing:software"] = AttributeModel(required=False, dont_look_under=True)
    new_attrs["other_metadata/eopf_category"] = AttributeModel(value_regex="eocontainer|eoproduct")
    model.attrs = new_attrs

    if model.variables is not None:
        for _, vv in model.variables.items():
            new_attrs = {}
            if vv.attrs is None:
                return model
            for pp, a in vv.attrs.items():
                # Make optional the attr declared as optional in PDFS
                if pp in OPTIONAL_VARIABLE_ATTRS:
                    new_attrs[pp] = AttributeModel(required=False, dont_look_under=a.dont_look_under)
                    continue
                new_attrs[pp] = a
            vv.attrs = new_attrs

    return model


def product_to_model_json_file(product: DataTree, filepath: Path) -> None:
    """
    Convert a product to a json model

    Parameters
    ----------
    product
    filepath

    Returns
    -------

    """
    with filepath.open("w") as f:
        f.write(product_to_model(product).model_dump_json(indent=4, exclude_unset=True))


def model_to_product(model: EOProductModel) -> DataTree:
    """
    Generate a dummy product from an :class:`EOProductModel`.

    This helper is primarily intended for testing, bootstrapping and
    model-oriented workflows. The generated product reflects the model
    metadata and structure, but it is not meant to represent a fully
    meaningful scientific product.

    The function:

    - creates a DataTree skeleton
    - populates product metadata when available
    - creates placeholder attributes from the model
    - creates dummy variables and coordinates from variable constraints

    Parameters
    ----------
    model
        Input product model.

    Returns
    -------
    DataTree
        Generated dummy product.
    """
    attrs_to_use = {} if model.attrs is None else model.attrs
    attrs = nested_dict_from_paths(list(attrs_to_use.keys()))
    _post_process_product_attrs(attrs)

    result = DataTree(name="TOBEDEFINED")
    result.attrs = attrs

    if model.product_type is not None:
        result.cpm.product_type = model.product_type

    if model.processing_version is not None:
        result.cpm.processing_version = model.processing_version

    if model.variables is not None:
        for var_path, constraint in model.variables.items():
            _model_to_variable(constraint, var_path, result)
    return result


def _post_process_product_attrs(attrs: dict[str, Any]) -> dict[str, Any]:
    """
    Normalize attribute structures generated from a model.

    This helper adjusts a few known cases where automatic attribute tree
    generation is not sufficient, in particular for metadata that must
    remain mappings such as ``processing_history`` and
    ``stac_discovery.properties.processing:software``.

    Parameters
    ----------
    attrs
        Attribute dictionary generated from model paths.

    Returns
    -------
    dict[str, Any]
        Normalized attribute dictionary.
    """
    if PROCESSING_HISTORY_ATTR in attrs and not isinstance(attrs[PROCESSING_HISTORY_ATTR], dict):
        attrs[PROCESSING_HISTORY_ATTR] = {}
    props = attrs.setdefault("stac_discovery", {}).setdefault("properties", {})
    software = props.setdefault("processing:software", {})

    if not isinstance(software, dict):
        props["processing:software"] = {}
    return attrs


def _ensure_node(root: DataTree, path: str) -> DataTree:
    """
    Ensure that a DataTree node exists at the given path.

    Parameters
    ----------
    root
        Root tree.
    path
        Absolute or relative tree path.

    Returns
    -------
    DataTree
        Existing or newly created node at the requested path.
    """
    if path in ("", "/"):
        return root

    node = root
    parts = [p for p in path.strip("/").split("/") if p]
    for part in parts:
        if part in node.children:
            node = node.children[part]
        else:
            child = DataTree(name=part)
            node[part] = child
            node = child
    return node


def _model_to_variable(constraint: EOVariableModel, var_path: str, result: DataTree) -> None:
    """
    Insert a dummy variable into a DataTree according to an
    :class:`EOVariableModel`.

    If dimensions are defined, matching dummy coordinates are also created.

    Parameters
    ----------
    constraint
        Variable model.
    var_path
        Full path of the variable inside the DataTree.
    result
        Output DataTree to populate.

    Returns
    -------
    None
    """
    # -------------------------------
    # 1. Build dims / shape / chunks
    # -------------------------------
    if constraint.dims is not None and len(constraint.dims) > 0:
        dims_to_use: tuple[str, ...] | None = tuple(constraint.dims)
        ndim = len(dims_to_use) if dims_to_use is not None else 1
    else:
        # No dims in model → single dimension of length 50, no named dims
        dims_to_use = None
        ndim = 1

    size_to_use = [50] * ndim
    chunks_to_use = [10] * ndim

    dtype_to_use = constraint.dtype if constraint.dtype is not None else "float64"
    attrs_to_use = {} if constraint.attrs is None else constraint.attrs
    nested_attrs = nested_dict_from_paths(list(attrs_to_use.keys()))

    # -------------------------------
    # 2. Resolve parent node & var name
    # -------------------------------
    parent_path, _, var_name = var_path.strip("/").rpartition("/")
    node = _ensure_node(result, parent_path)

    # -------------------------------
    # 3. Create dummy DataArray
    # -------------------------------
    data = da.zeros(size_to_use, dtype=dtype_to_use, chunks=chunks_to_use)

    # Use model dims explicitly
    dar = xarray.DataArray(
        data,
        dims=dims_to_use,
        name=var_name,
        attrs=nested_attrs,
    )

    # -------------------------------
    # 4. Ensure dataset & (optionally) coords
    # -------------------------------
    ds = node.ds if node.ds is not None else xarray.Dataset()

    # Only create coordinates if the model has explicit dims
    if dims_to_use is not None:
        for dim, length in zip(dims_to_use, size_to_use):
            if dim not in ds.coords:
                coord_data = da.arange(length, dtype="int16", chunks=(chunks_to_use[0],))
                coord_da = xarray.DataArray(coord_data, dims=(dim,), name=dim)
                ds = ds.assign_coords({dim: coord_da})

    # Assign variable into dataset
    ds = ds.assign({var_name: dar})
    node.ds = ds
