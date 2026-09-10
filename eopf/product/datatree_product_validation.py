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
datatree_product_validation.py

EOProduct validation implementation

"""

import re
from collections.abc import Hashable
from logging import Logger
from typing import Any

from xarray import DataArray, DataTree

from eopf import EOConfiguration
from eopf.common.file_utils import load_json_file
from eopf.product.datatree_product_model import (
    EOProductModel,
    EOVariableModel,
)
from eopf.product.datatree_validation import (
    AnomalyDescriptor,
    ModelValidationMode,
    append_to_anomalies,
    check_attributes_top_category,
    validate_attrs_against_jsonschema,
    validate_attrs_against_model,
)
from eopf.product.model_factory import EOPFModelFactory
from eopf.product.product_convention_provider import get_product_convention
from eopf.product.structure_convention_protocol import ensure_product_structure_convention

EOConfiguration().register_requested_parameter(
    name="model__alt_folder",
    param_is_optional=True,
    description="Alternative path to the folder where pydantic models are stored",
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

#   - No scalar variables (0D arrays)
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


############################################
#   Structure validation part
############################################


def check_eoproduct_validity(
    product: DataTree,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger | None,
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
        if (group.ds is None or len(group.ds.data_vars) == 0) and len(group.children) == 0:
            append_to_anomalies(
                out_anomalies,
                "STRUCTURE",
                f"Group {group.path} cannot be empty",
                logger,
            )
    # Generic check of the product structure
    for child in product.children.values():
        check_group_validity(child, out_anomalies, logger)


def check_eoproduct_groups(
    product: DataTree,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger | None,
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
    product_convention = ensure_product_structure_convention(get_product_convention())
    present_groups = set(product.children.keys())
    # -- 1. Check mandatory groups are present --
    mandatory_groups = product_convention.get_mandatory_groups()
    if mandatory_groups is not None:
        missing = [g for g in mandatory_groups if g not in present_groups]
        if missing:
            append_to_anomalies(
                out_anomalies,
                "STRUCTURE",
                f"Missing mandatory groups: {missing} in {product.name}:{product.path}",
                logger,
            )
    # -- 2. Check OPTIONAL groups correctness --
    optional_groups = product_convention.get_optional_groups()
    if optional_groups is not None:
        # optional groups appearing in the product
        optionals_present = present_groups - set(mandatory_groups or ())
        # groups that are NOT in the allowed optional list
        invalid_optionals = [g for g in optionals_present if g not in optional_groups]
        if invalid_optionals:
            append_to_anomalies(
                out_anomalies,
                "STRUCTURE",
                f"Found invalid optional groups in {product.name}:{product.path}: {invalid_optionals}. "
                f"Allowed optionals are: {optional_groups}",
                logger,
            )


def check_group_validity(
    tree: DataTree,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger | None,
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
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger | None,
) -> None:
    """
    Check if the input variable has a format matching the template

    Parameters
    ----------
        variable (DataArray): input DataArray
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

    # Check the variable attributes
    check_variable_attributes(variable, out_anomalies, logger)


def check_variable_attributes(
    variable: DataArray,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger | None,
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
    product_convention = ensure_product_structure_convention(get_product_convention())
    attr_list = list(variable.attrs.keys())
    # Check the mandatory and optional variable attributes
    mandatory_variable_attrs = product_convention.get_mandatory_variable_atts()
    _check_mandatory_variable_attributes(
        variable,
        attr_list,
        mandatory_variable_attrs,
        out_anomalies,
        logger,
    )

    optional_variable_attrs = product_convention.get_optional_variable_attrs()
    _check_optional_variable_attributes(
        variable,
        attr_list,
        mandatory_variable_attrs,
        optional_variable_attrs,
        out_anomalies,
        logger,
    )

    # Check if standard_name has unknown value
    _check_standard_name_attribute(variable, attr_list, out_anomalies, logger)


def _check_mandatory_variable_attributes(
    variable: DataArray,
    attr_list: list[str],
    mandatory_variable_attrs: tuple[str, ...] | None,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger | None,
) -> None:
    if mandatory_variable_attrs is None:
        return

    for mandat_attr in mandatory_variable_attrs:
        if mandat_attr in attr_list:
            continue
        append_to_anomalies(
            out_anomalies,
            "STRUCTURE",
            f"Mandatory attribute {mandat_attr} not present in {variable.name} variable attributes",
            logger,
        )


def _check_optional_variable_attributes(
    variable: DataArray,
    attr_list: list[str],
    mandatory_variable_attrs: tuple[str, ...] | None,
    optional_variable_attrs: tuple[str, ...] | None,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger | None,
) -> None:
    if optional_variable_attrs is None:
        return

    mandatory_variable_attrs_set = set(mandatory_variable_attrs or ())
    checked_attrs = (attr for attr in attr_list if attr not in mandatory_variable_attrs_set)
    for attr in checked_attrs:
        if attr in optional_variable_attrs:
            continue
        append_to_anomalies(
            out_anomalies,
            "STRUCTURE",
            f"""{variable.name}/{attr} not in optional variable attributes list:"""
            f"""{list(optional_variable_attrs)}""",
            logger,
        )


def _check_standard_name_attribute(
    variable: DataArray,
    attr_list: list[str],
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger | None,
) -> None:
    if "standard_name" not in attr_list:
        return
    if str(variable.attrs["standard_name"]).lower() != "unknown":
        return
    append_to_anomalies(
        out_anomalies,
        "STRUCTURE",
        f"{variable.name}/standard_name has invalid 'unknown' value",
        logger,
    )


def check_coherent_dimension_product(
    product: DataTree,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger | None,
) -> None:
    """
    Perform a full traversal of a DataTree and validate global dimension coherence.

    Rules enforced
    --------------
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
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger | None,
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
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger | None,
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
            ref_length = ref["length"]
            ref_path = ref["path"]
            ref_variable = ref["variable"]
            append_to_anomalies(
                out_anomalies,
                "STRUCTURE",
                (
                    f"Dimension '{dim}' has inconsistent lengths: "
                    f"{length} at {rel_path}/{var_name}, but "
                    f"{ref_length} at {ref_path}/{ref_variable}. "
                    "If resolutions differ, use dimension names x_10m, x_20m, etc."
                ),
                logger,
            )
        if (coords is None) != (ref["coords"] is None):
            coord_status = "missing" if coords is None else "present"
            ref_coord_status = "missing" if ref["coords"] is None else "present"
            ref_path = ref["path"]
            ref_variable = ref["variable"]
            append_to_anomalies(
                out_anomalies,
                "STRUCTURE",
                (
                    f"Dimension '{dim}' coordinate presence mismatch: "
                    f"{coord_status} at {rel_path}/{var_name}, "
                    f"but {ref_coord_status} at {ref_path}/{ref_variable}."
                ),
                logger,
            )
        if coords is not None and ref["coords"] is not None and not coords.equals(ref["coords"]):
            ref_path = ref["path"]
            ref_variable = ref["variable"]
            append_to_anomalies(
                out_anomalies,
                "STRUCTURE",
                (
                    f"Dimension '{dim}' has inconsistent coordinate values between "
                    f"{rel_path}/{var_name} and {ref_path}/{ref_variable}. "
                    "If grids differ, use different dimension names."
                ),
                logger,
            )


############################################
#   Product Contract validation part
############################################


def validate_product_against_installed_model(
    product: DataTree,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger | None,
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
    logger: Logger | None,
) -> None:
    """
    Validate a product against an :class:`EOProductModel`.

    This function verifies that the input product matches the metadata,
    variables and attribute constraints defined by the supplied model.

    Prefer ``model.attrs_schema`` for richer attribute type, value and nested
    object/list constraints. JSON Schema ignores ``EXACT``, ``AT_LEAST`` and
    ``ANY`` and applies its rules unchanged. ``model.attrs`` remains supported;
    both formats are validated when supplied together.

    See the `JSON Schema specification (Draft 2020-12)
    <https://json-schema.org/draft/2020-12>`__ and
    `Understanding JSON Schema
    <https://json-schema.org/understanding-json-schema/>`__ for examples.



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
    logger: Logger | None,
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
    logger: Logger | None,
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
    logger: Logger | None,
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
            # Build a full variable path (e.g. "/measurements/image/b01")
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
    logger: Logger | None,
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
    logger: Logger | None,
) -> None:
    """
    Validate a variable against its model

    Prefer ``model.attrs_schema`` for richer attribute type, value and nested
    object/list constraints. JSON Schema ignores ``EXACT``, ``AT_LEAST`` and
    ``ANY`` and applies its rules unchanged. ``model.attrs`` remains supported;
    both formats are validated when supplied together.

    See the `JSON Schema specification (Draft 2020-12)
    <https://json-schema.org/draft/2020-12>`__ and
    `Understanding JSON Schema
    <https://json-schema.org/understanding-json-schema/>`__ for examples.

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
