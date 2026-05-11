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
validation.py

Processing Unit input/output validation

"""

import re
from pathlib import Path
from typing import (
    Any,
    Iterable,
    cast,
)

from xarray import DataTree

from eopf import EOLogging
from eopf.common.constants import EOCONTAINER_CATEGORY, EOPRODUCT_CATEGORY
from eopf.computing.types import AuxiliaryDataFile, DataType, MappingAuxiliary, MappingDataType, is_iterable
from eopf.computing.validation_core import (
    _append_to_computing_anomalies,
    _match_regex_key,
    _validate_adfs,
    _validate_inputs,
    _validate_kwargs,
    _validate_outputs,
    raise_if_anomalies,
)
from eopf.computing.validation_model import (
    AdfRegexSpec,
    AdfSpec,
    ComputingAnomalyDescriptor,
    DataTypeModel,
    EOProcessingModel,
    ModeConfig,
    ParameterSpec,
    ParameterValueType,
)
from eopf.exceptions.errors import EOComputingModelError
from eopf.product.datatree_container_validation import (
    container_to_model,
)
from eopf.product.datatree_product_validation import product_to_model


##################################################
# Actual validation part
##################################################
def validate_run_parameters(
    processing_model: "EOProcessingModel",
    inputs: "MappingDataType",
    mode: str | None = None,
    adfs: "MappingAuxiliary | None" = None,
    validate_product_model: bool = False,
    raises: bool = True,
    **kwargs: Any,
) -> list[ComputingAnomalyDescriptor]:
    """
    Validate a full processor call (inputs, ADFs and parameters) against a processing model.

    This function is the main entry point to ensure that all user-provided data
    matches the declared contract of a processor before execution.

    It performs the following checks:
        - Input keys and occurrence constraints (regex, min/max)
        - Input types (product/container, iterable vs single)
        - Optional structural validation of products/containers
        - ADF keys and occurrence constraints
        - ADF structure (if specified in the model)
        - Runtime parameters (presence, type, constraints)

    Parameters
    ----------
    processing_model : eopf.computing.validation_model.EOProcessingModel
        The processing model describing the expected inputs, outputs, ADFs and parameters.

    inputs : MappingDataType
        Mapping of input names to data objects (typically xarray DataTree).
        Keys are matched against regex patterns defined in the model.

    mode : str | None, optional
        Processing mode to validate against.
        If None, the model's default mode is used.

    adfs : MappingAuxiliary | None, optional
        Mapping of ADF names to AuxiliaryDataFile objects.
        If None, an empty mapping is assumed.

    validate_product_model : bool, default=False
        If True, performs deep validation of input products/containers against their
        declared EOProductModel or EOContainerModel (structure, variables, attributes).

        If False, only type-level validation is performed.

    raises : bool, default=False
        If True, raises an EOComputingModelError if any validation anomaly is detected.

        If False, returns the list of detected anomalies instead of raising.

    **kwargs : Any
        Additional runtime parameters passed to the processor.
        These are validated against the declared ParameterSpec of the selected mode.

    Returns
    -------
    list[ComputingAnomalyDescriptor]
        List of detected anomalies (empty if validation is successful).

        Each anomaly contains:
            - category: one of {"INPUT", "ADF", "OUTPUT", "PARAMETER"}
            - description: human-readable explanation of the issue

    Raises
    ------
    EOComputingModelError
        If `raises=True` and at least one validation anomaly is detected.

        The exception message aggregates all detected issues.

    Notes
    -----
    - Generators (one-shot iterables) are treated as opaque and are not consumed
      during validation to preserve streaming behavior.
    - All anomalies are collected before raising to provide a complete error report.
    - This function does not execute the processor, it only validates inputs.

    Examples
    --------
    Basic usage:

    >>> validate_run_parameters(
    ...     model,
    ...     inputs={"in1": product},
    ...     adfs={"calibration": adf},
    ...     chunk=128,
    ... )

    Collect anomalies without raising:

    >>> anomalies = validate_run_parameters(
    ...     model,
    ...     inputs={"wrong": product},
    ...     raises=False,
    ... )
    >>> for a in anomalies:
    ...     (a.description)

    Strict validation with exception:

    >>> validate_run_parameters(
    ...     model,
    ...     inputs={"wrong": product},
    ...     raises=True,
    ... )

    """

    logger = EOLogging().get_logger("eopf.computing.validation")
    mode = regularize_mode(processing_model, mode)
    adfs = adfs or {}

    mode_config = processing_model.modes_config[mode]

    computing_anomalies: list[ComputingAnomalyDescriptor] = []

    # --- validate inputs ---
    _validate_inputs(mode_config.inputs, inputs, validate_product_model, computing_anomalies, logger)

    # --- validate ADFs ---
    _validate_adfs(mode_config.adfs, adfs, computing_anomalies, logger)

    # --- validate kwargs ---
    _validate_kwargs(mode_config.parameters, kwargs, computing_anomalies, logger)

    # -- raise if asked --
    if raises:
        raise_if_anomalies(computing_anomalies)

    # --- return anomalies --
    return computing_anomalies


def validate_output_models(
    processing_model: "EOProcessingModel",
    outputs: "MappingDataType",
    mode: str | None = None,
    validate_product_model: bool = False,
    raises: bool = True,
) -> list[ComputingAnomalyDescriptor]:
    """
    Validate processor outputs against the declared processing model.

    This function ensures that the outputs produced by a processing unit
    conform to the expected schema defined in the selected mode of the
    `EOProcessingModel`.

    It performs the following checks:
        - Output keys match declared regex patterns
        - Occurrence constraints (min_occurs / max_occurs)
        - Output types (product/container, iterable vs single)
        - Optional structural validation of products/containers

    Parameters
    ----------
    processing_model : eopf.computing.validation_model.EOProcessingModel
        The processing model describing expected outputs for each mode.

    outputs : MappingDataType
        Mapping of output names to data objects (typically xarray DataTree).
        Keys are matched against regex patterns defined in the model.

    mode : str | None, optional
        Processing mode to validate against.
        If None, the model's default mode is used.

    validate_product_model : bool, default=False
        If True, performs deep validation of output products/containers against
        their declared EOProductModel or EOContainerModel (structure, variables, attributes).

        If False, only type-level validation is performed.

    raises : bool, default=False
        If True, raises an EOComputingModelError if any validation anomaly is detected.

        If False, returns the list of detected anomalies instead of raising.

    Returns
    -------
    list[ComputingAnomalyDescriptor]
        List of detected anomalies (empty if validation is successful).

        Each anomaly contains:
            - category: "OUTPUT"
            - description: human-readable explanation of the issue

    Raises
    ------
    EOComputingModelError
        If `raises=True` and at least one validation anomaly is detected.

    Notes
    -----
    - If an output is iterable, its contents are **not validated** by this function.
      It is the responsibility of the processing unit to validate elements during
      consumption (e.g., streaming or lazy evaluation).
    - Generators (one-shot iterables) are treated as opaque and are not consumed.
    - All anomalies are collected before raising to provide a complete error report.

    Examples
    --------
    Basic usage:

    >>> validate_output_models(
    ...     model,
    ...     outputs={"out": product},
    ... )

    Collect anomalies without raising:

    >>> anomalies = validate_output_models(
    ...     model,
    ...     outputs={"wrong": product},
    ...     raises=False,
    ... )
    >>> for a in anomalies:
    >>>     print(a.description)

    Strict validation:

    >>> validate_output_models(
    ...     model,
    ...     outputs={"wrong": product},
    ...     raises=True,
    ... )
    """
    logger = EOLogging().get_logger("eopf.computing.validation")
    mode = regularize_mode(processing_model, mode)

    mode_config = processing_model.modes_config[mode]
    computing_anomalies: list[ComputingAnomalyDescriptor] = []
    # --- validate inputs ---
    _validate_outputs(mode_config.outputs, outputs, validate_product_model, computing_anomalies, logger)

    # -- raise if asked --
    if raises:
        raise_if_anomalies(computing_anomalies)

    # --- return anomalies --
    return computing_anomalies


def validate_input_models(
    processing_model: "EOProcessingModel",
    inputs: "MappingDataType",
    mode: str | None = None,
    validate_product_model: bool = False,
    raises: bool = True,
) -> list[ComputingAnomalyDescriptor]:
    """
    Validate processor inputs against the declared processing model.

    This function checks that the provided inputs conform to the schema
    defined for the selected mode of the `EOProcessingModel`.

    It performs the following checks:
        - Input keys match declared regex patterns
        - Occurrence constraints (min_occurs / max_occurs)
        - Input types (product/container, iterable vs single)
        - Optional structural validation of products/containers

    Parameters
    ----------
    processing_model : eopf.computing.validation_model.EOProcessingModel
        The processing model describing expected inputs for each mode.

    inputs : MappingDataType
        Mapping of input names to data objects (typically xarray DataTree).
        Keys are matched against regex patterns defined in the model.

    mode : str | None, optional
        Processing mode to validate against.
        If None, the model's default mode is used.

    validate_product_model : bool, default=False
        If True, performs deep validation of input products/containers against
        their declared EOProductModel or EOContainerModel (structure, variables, attributes).

        If False, only type-level validation is performed.

    raises : bool, default=False
        If True, raises an EOComputingModelError if any validation anomaly is detected.

        If False, returns the list of detected anomalies instead of raising.

    Returns
    -------
    list[ComputingAnomalyDescriptor]
        List of detected anomalies (empty if validation is successful).

        Each anomaly contains:
            - category: "INPUT"
            - description: human-readable explanation of the issue

    Raises
    ------
    EOComputingModelError
        If `raises=True` and at least one validation anomaly is detected.

    Notes
    -----
    - If an input is iterable, its contents are **not validated** by this function.
      It is the responsibility of the processing unit to validate elements during
      consumption.
    - Generators (one-shot iterables) are treated as opaque and are not consumed.
    - All anomalies are collected before raising to provide a complete error report.

    Examples
    --------
    Basic usage:

    >>> validate_input_models(
    ...     model,
    ...     inputs={"in1": product},
    ... )

    Collect anomalies without raising:

    >>> anomalies = validate_input_models(
    ...     model,
    ...     inputs={"wrong": product},
    ...     raises=False,
    ... )
    >>> for a in anomalies:
    >>>     print(a.description)

    Strict validation:

    >>> validate_input_models(
    ...     model,
    ...     inputs={"wrong": product},
    ...     raises=True,
    ... )
    """
    logger = EOLogging().get_logger("eopf.computing.validation")
    mode = regularize_mode(processing_model, mode)
    mode_config = processing_model.modes_config[mode]
    computing_anomalies: list[ComputingAnomalyDescriptor] = []
    # --- validate inputs ---
    _validate_inputs(mode_config.inputs, inputs, validate_product_model, computing_anomalies, logger)
    # -- raise if asked --
    if raises:
        raise_if_anomalies(computing_anomalies)

    # --- return anomalies --
    return computing_anomalies


def validate_input_keys(
    processing_model: "EOProcessingModel",
    input_keys: list[str],
    mode: str | None = None,
    raises: bool = True,
) -> list[ComputingAnomalyDescriptor]:
    """
    Validate input names against the processing model without inspecting data.

    This function verifies that the provided input keys:
        - Match at least one declared regex pattern
        - Satisfy occurrence constraints (min_occurs / max_occurs)

    It does **not** validate the actual input values (types, structure, etc.),
    only the presence and naming of inputs.

    Parameters
    ----------
    processing_model : eopf.computing.validation_model.EOProcessingModel
        The processing model describing expected inputs for each mode.

    input_keys : list[str]
        List of input names provided by the user.

    mode : str | None, optional
        Processing mode to validate against.
        If None, the model's default mode is used.

    raises : bool, default=False
        If True, raises an EOComputingModelError if any validation anomaly is detected.

        If False, returns the list of detected anomalies instead of raising.

    Returns
    -------
    list[ComputingAnomalyDescriptor]
        List of detected anomalies (empty if validation is successful).

        Each anomaly contains:
            - category: "INPUT"
            - description: human-readable explanation of the issue

    Raises
    ------
    EOComputingModelError
        If `raises=True` and at least one validation anomaly is detected.

    Notes
    -----
    - This function is useful for early validation (e.g., CLI parsing, workflow orchestration)
      before loading or constructing actual data objects.
    - Regex patterns defined in the model are matched using `re.fullmatch`.

    Examples
    --------
    Valid input keys:

    >>> validate_input_keys(model, ["in1"])

    Missing required input:

    >>> validate_input_keys(model, [], raises=True)

    Unexpected input key:

    >>> validate_input_keys(model, ["unknown"], raises=True)

    Collect anomalies without raising:

    >>> anomalies = validate_input_keys(model, ["bad"])
    >>> for a in anomalies:
    >>>     print(a.description)
    """
    logger = EOLogging().get_logger("eopf.computing.validation")

    mode = regularize_mode(processing_model, mode)

    input_model = processing_model.modes_config[mode].inputs

    computing_anomalies: list[ComputingAnomalyDescriptor] = []
    # --- validate input keys ---
    for user_key in input_keys:
        matched = _match_regex_key(user_key, input_model)
        if not matched:
            _append_to_computing_anomalies(
                computing_anomalies,
                "INPUT",
                f"Unexpected input name '{user_key}' — no declared regex matches it.",
                logger,
            )

    # --- Check for missing declared inputs ---
    for pattern, spec in input_model.items():
        # Find all user inputs that match this declared pattern
        matches = [k for k in input_keys if re.fullmatch(pattern, k)]
        count = len(matches)

        if count < spec.min_occurs:
            _append_to_computing_anomalies(
                computing_anomalies,
                "INPUT",
                f"Missing inputs matching pattern '{pattern}' — found {count}, requires at least {spec.min_occurs}",
                logger,
            )

        if spec.max_occurs is not None and count > spec.max_occurs:
            _append_to_computing_anomalies(
                computing_anomalies,
                "INPUT",
                f"Too many inputs matching pattern '{pattern}' — found {count}, max allowed is {spec.max_occurs}",
                logger,
            )
    # -- raise if asked --
    if raises:
        raise_if_anomalies(computing_anomalies)

    # --- return anomalies --
    return computing_anomalies


def validate_adf_models(
    processing_model: "EOProcessingModel",
    adfs: "MappingAuxiliary",
    mode: str | None = None,
    raises: bool = True,
) -> list[ComputingAnomalyDescriptor]:
    """
    Validate Auxiliary Data Files (ADFs) against the processing model.

    This function checks that the provided ADFs conform to the schema
    defined for the selected mode of the `EOProcessingModel`.

    It performs the following validations:
        - ADF names match declared regex patterns
        - Occurrence constraints (min_occurs / max_occurs)
        - (Optionally) ADF structure and metadata if extended validation is defined

    Parameters
    ----------
    processing_model : eopf.computing.validation_model.EOProcessingModel
        The processing model describing expected ADFs for each mode.

    adfs : MappingAuxiliary
        Mapping of ADF names to ADF objects (e.g., AuxiliaryDataFile or similar).
        Keys are matched against regex patterns defined in the model.

    mode : str | None, optional
        Processing mode to validate against.
        If None, the model's default mode is used.

    raises : bool, default=False
        If True, raises an EOComputingModelError if any validation anomaly is detected.

        If False, returns the list of detected anomalies instead of raising.

    Returns
    -------
    list[ComputingAnomalyDescriptor]
        List of detected anomalies (empty if validation is successful).

        Each anomaly contains:
            - category: "ADF"
            - description: human-readable explanation of the issue

    Raises
    ------
    EOComputingModelError
        If `raises=True` and at least one validation anomaly is detected.

    Notes
    -----
    - Only ADF names and occurrence constraints are validated by default.
    - Deep validation of ADF content (e.g., file format, metadata, parameters)
      should be implemented at the processing unit level if needed.
    - Regex patterns defined in the model are matched using `re.fullmatch`.

    Examples
    --------
    Valid ADFs:

    >>> validate_adf_models(model, {"machin1": adf_obj})

    Missing required ADF:

    >>> validate_adf_models(model, {}, raises=True)

    Unexpected ADF key:

    >>> validate_adf_models(model, {"unknown": adf_obj}, raises=True)

    Collect anomalies without raising:

    >>> anomalies = validate_adf_models(model, {"bad": adf_obj})
    >>> for a in anomalies:
    >>>     print(a.description)
    """
    logger = EOLogging().get_logger("eopf.computing.validation")
    mode = regularize_mode(processing_model, mode)

    computing_anomalies: list[ComputingAnomalyDescriptor] = []
    mode_config = processing_model.modes_config[mode]
    # --- validate inputs ---
    _validate_adfs(mode_config.adfs, adfs, computing_anomalies, logger)

    # -- raise if asked --
    if raises:
        raise_if_anomalies(computing_anomalies)

    # --- return anomalies --
    return computing_anomalies


def validate_adf_keys(
    processing_model: "EOProcessingModel",
    adf_keys: list[str],
    mode: str | None = None,
    raises: bool = True,
) -> list[ComputingAnomalyDescriptor]:
    """
    Validate ADF names against the processing model without inspecting their content.

    This function verifies that the provided ADF keys:
        - Match at least one declared regex pattern
        - Satisfy occurrence constraints (min_occurs / max_occurs)

    It does **not** validate the actual ADF objects (content, structure, metadata),
    only their presence and naming.

    Parameters
    ----------
    processing_model : eopf.computing.validation_model.EOProcessingModel
        The processing model describing expected ADFs for each mode.

    adf_keys : list[str]
        List of ADF names provided by the user.

    mode : str | None, optional
        Processing mode to validate against.
        If None, the model's default mode is used.

    raises : bool, default=False
        If True, raises an EOComputingModelError if any validation anomaly is detected.

        If False, returns the list of detected anomalies instead of raising.

    Returns
    -------
    list[ComputingAnomalyDescriptor]
        List of detected anomalies (empty if validation is successful).

        Each anomaly contains:
            - category: "ADF"
            - description: human-readable explanation of the issue

    Raises
    ------
    EOComputingModelError
        If `raises=True` and at least one validation anomaly is detected.

    Notes
    -----
    - This function is useful for early validation (e.g., CLI parsing, workflow orchestration)
      before loading actual ADF objects.
    - Regex patterns defined in the model are matched using `re.fullmatch`.

    Examples
    --------
    Valid ADF keys:

    >>> validate_adf_keys(model, ["machin1"])

    Missing required ADF:

    >>> validate_adf_keys(model, [], raises=True)

    Unexpected ADF key:

    >>> validate_adf_keys(model, ["unknown"], raises=True)

    Collect anomalies without raising:

    >>> anomalies = validate_adf_keys(model, ["bad"])
    >>> for a in anomalies:
    >>>     print(a.description)
    """
    logger = EOLogging().get_logger("eopf.computing.validation")
    mode = regularize_mode(processing_model, mode)
    computing_anomalies: list[ComputingAnomalyDescriptor] = []
    adfs_model = processing_model.modes_config[mode].adfs
    # --- validate input keys ---
    for user_key in adf_keys:
        matched = _match_regex_key(user_key, adfs_model)
        if not matched:
            _append_to_computing_anomalies(
                computing_anomalies,
                "ADF",
                f"Unexpected adf name '{user_key}' — no declared regex matches it.",
                logger,
            )

    # --- Check for missing declared inputs ---
    for pattern, spec in adfs_model.items():
        # Find all user inputs that match this declared pattern
        matches = [k for k in adf_keys if re.fullmatch(pattern, k)]
        count = len(matches)

        if count < spec.min_occurs:
            _append_to_computing_anomalies(
                computing_anomalies,
                "ADF",
                f"Missing adf matching pattern '{pattern}' — found {count}, requires at least {spec.min_occurs}",
                logger,
            )

        if spec.max_occurs is not None and count > spec.max_occurs:
            _append_to_computing_anomalies(
                computing_anomalies,
                "ADF",
                f"Too many adfs matching pattern '{pattern}' — found {count}, max allowed is {spec.max_occurs}",
                logger,
            )
    # -- raise if asked --
    if raises:
        raise_if_anomalies(computing_anomalies)

    # --- return anomalies --
    return computing_anomalies


def get_mandatory_input_list(model: EOProcessingModel, mode: str | None = None) -> list[str]:
    """
    Return the list of mandatory input patterns for a given processing mode.

    This function extracts all input keys (regex patterns) declared in the
    processing model that require at least one occurrence (`min_occurs > 0`).

    Parameters
    ----------
    model : EOProcessingModel
        The processing model containing input specifications.

    mode : str | None, optional
        Processing mode to inspect.
        If None, the model's default mode is used.

    Returns
    -------
    list[str]
        List of input regex patterns that are mandatory for the selected mode.

    Raises
    ------
    EOComputingModelError
        If the provided mode is not part of the model.

    Notes
    -----
    - Returned values are **regex patterns**, not concrete input names.
    - A pattern is considered mandatory if `min_occurs > 0`.
    - This function does not inspect actual inputs, only the model definition.

    Examples
    --------
    >>> get_mandatory_input_list(model)
    ['in1']

    >>> get_mandatory_input_list(model, mode="fast")
    ['in1']
    """
    mode = regularize_mode(model, mode)
    mandatory_list: list[str] = []
    for iname, ispec in model.modes_config[mode].inputs.items():
        if ispec.min_occurs > 0:
            mandatory_list.append(iname)
    return mandatory_list


def get_mandatory_adf_list(model: EOProcessingModel, mode: str | None = None) -> list[str]:
    """
    Return the list of mandatory ADF patterns for a given processing mode.

    This function extracts all ADF keys (regex patterns) declared in the
    processing model that require at least one occurrence (`min_occurs > 0`).

    Parameters
    ----------
    model : EOProcessingModel
        The processing model containing ADF specifications.

    mode : str | None, optional
        Processing mode to inspect.
        If None, the model's default mode is used.

    Returns
    -------
    list[str]
        List of ADF regex patterns that are mandatory for the selected mode.

    Raises
    ------
    EOComputingModelError
        If the provided mode is not part of the model.

    Notes
    -----
    - Returned values are **regex patterns**, not concrete ADF names.
    - A pattern is considered mandatory if `min_occurs > 0`.
    - If no ADFs are defined for the mode, an empty list is returned.
    - This function does not inspect actual ADFs, only the model definition.

    Examples
    --------
    >>> get_mandatory_adf_list(model)
    ['machin.*']

    >>> get_mandatory_adf_list(model, mode="accurate")
    []
    """
    mode = regularize_mode(model, mode)
    mandatory_list: list[str] = []
    if model.modes_config[mode].adfs is None:
        return mandatory_list
    for iname, ispec in model.modes_config[mode].adfs.items():
        if ispec.min_occurs > 0:
            mandatory_list.append(iname)
    return mandatory_list


def get_provided_output_list(model: EOProcessingModel, mode: str | None = None) -> list[str]:
    """
    Return the list of declared output patterns for a given processing mode.

    This function extracts all output keys (regex patterns) declared in the
    processing model that are expected to be produced (`min_occurs > 0`).

    Parameters
    ----------
    model : EOProcessingModel
        The processing model containing output specifications.

    mode : str | None, optional
        Processing mode to inspect.
        If None, the model's default mode is used.

    Returns
    -------
    list[str]
        List of output regex patterns expected to be produced in the selected mode.

    Raises
    ------
    EOComputingModelError
        If the provided mode is not part of the model.

    Notes
    -----
    - Returned values are **regex patterns**, not concrete output names.
    - A pattern is considered "provided" if `min_occurs > 0`.
    - This function reflects what the processor is expected to emit, not what it actually returns.

    Examples
    --------
    >>> get_provided_output_list(model)
    ['out']

    >>> get_provided_output_list(model, mode="accurate")
    []
    """
    mode = regularize_mode(model, mode)
    provided_list: list[str] = []
    for iname, ispec in model.modes_config[mode].outputs.items():
        if ispec.min_occurs > 0:
            provided_list.append(iname)
    return provided_list


def regularize_mode(model: EOProcessingModel | None, mode: str | None) -> str:
    """
    Resolve and validate the processing mode.

    This helper determines which mode should be used based on the provided
    `model` and `mode` arguments, and ensures that the resulting mode is valid.

    Parameters
    ----------
    model : EOProcessingModel | None
        The processing model defining available modes.

        - If None, no validation is performed and the mode is returned as-is
          (or "default" if mode is None).
        - If provided, the mode is validated against `model.available_modes`.

    mode : str | None
        Requested processing mode.

        - If None:
            - Returns the model's `default_mode` if a model is provided
            - Returns "default" if model is None
        - If provided:
            - Returned as-is if valid
            - Raises if not part of available modes

    Returns
    -------
    str
        The resolved and validated processing mode.

    Raises
    ------
    EOComputingModelError
        If a model is provided and the resolved mode is not in
        `model.available_modes`.

    Notes
    -----
    - This function is used internally by all validation entry points to ensure
      consistent mode handling.
    - When `model is None`, the function acts as a simple fallback resolver
      without validation.

    Examples
    --------
    With model:

    >>> regularize_mode(model, None)
    'fast'

    >>> regularize_mode(model, 'accurate')
    'accurate'

    >>> regularize_mode(model, 'invalid')
    EOComputingModelError

    Without model:

    >>> regularize_mode(None, None)
    'default'

    >>> regularize_mode(None, 'custom')
    'custom'
    """
    if model is None:
        return "default" if mode is None else mode
    mode = model.default_mode if mode is None else mode
    if mode not in model.available_modes:
        modes_str = ", ".join(model.available_modes)
        raise EOComputingModelError(f"Not accepted mode : {mode} , possibles:  {modes_str}")
    return mode


#############################
# Tools
#############################


def get_model_from_params(
    inputs: "MappingDataType",
    mode: str,
    adfs: "MappingAuxiliary | None" = None,
    **kwargs: Any,
) -> "EOProcessingModel":
    """
    Build an EOProcessingModel from runtime inputs, ADFs, and parameters.

    This helper infers a minimal processing model by inspecting:
    - input data types (product/container, iterable or single)
    - ADF structure (path suffix and available adf_params keys)
    - parameter primitive types (int, float, str, bool)

    It is intended for offline usage (e.g. debugging, prototyping, or schema generation),
    not for strict production validation.

    Parameters
    ----------
    inputs : MappingDataType
        Mapping of input names to data objects (DataTree or iterable of DataTree).
    mode : str
        Processing mode name to associate with the generated model.
    adfs : MappingAuxiliary | None
        Mapping of ADF names to AuxiliaryDataFile instances.
    **kwargs : Any
        Runtime parameters passed to the processor.

    Returns
    -------
    EOProcessingModel
        A processing model describing the inferred schema.
    """
    input_models = _get_inputs_model_from_params(inputs)

    adfs_models: dict[str, AdfRegexSpec] = {}
    if adfs is not None:
        for key, adf in adfs.items():
            adfs_models[key] = _infer_adf_spec(adf)

    param_models: dict[str, ParameterSpec] = {}
    for key, value in kwargs.items():
        if key == "validation_mode":
            continue
        param_models[key] = _infer_parameter_spec(value)

    return EOProcessingModel(
        available_modes=[mode],
        default_mode=mode,
        modes_config={
            mode: ModeConfig(
                inputs=input_models,
                adfs=adfs_models,
                parameters=param_models,
            ),
        },
    )


##################################################
# Internal tools functions
##################################################


def _get_inputs_model_from_params(
    inputs: "MappingDataType",
) -> dict[str, DataTypeModel]:
    """
    Infer input DataTypeModel definitions from runtime input values.

    Determines:
    - whether each input is iterable or single
    - whether it represents a product or a container
    - the associated validation model (EOProductModel / EOContainerModel)

    For iterable inputs, only the first element is inspected.

    Parameters
    ----------
    inputs : MappingDataType
        Mapping of input names to runtime values.

    Returns
    -------
    dict[str, DataTypeModel]
        Inferred input schema.
    """
    input_models: dict[str, DataTypeModel] = {}

    for key, value in inputs.items():
        if is_iterable(value):
            iterable_value = cast(Iterable[DataTree], value)
            try:
                item = next(iter(iterable_value))
            except StopIteration as exc:
                raise EOComputingModelError(f"Cannot infer model from empty iterable input '{key}'") from exc

            input_models[key] = _infer_data_type_model(item, value_is_iterable=True)
        else:
            single_value = cast(DataTree, value)
            input_models[key] = _infer_data_type_model(single_value, value_is_iterable=False)

    return input_models


def _infer_data_type_model(value: "DataType", *, value_is_iterable: bool = False) -> DataTypeModel:
    """
    Infer a DataTypeModel from a single data instance.

    Parameters
    ----------
    value : DataType
        DataTree-like object with CPM metadata.
    value_is_iterable : bool
        Whether the input is expected to be iterable.

    Returns
    -------
    DataTypeModel
        Inferred datatype model.

    Raises
    ------
    EOComputingModelError
        If the product kind is unknown.
    """
    if value.cpm.product_kind == EOPRODUCT_CATEGORY:
        return DataTypeModel(
            type="product",
            spec=product_to_model(value),
            is_iterable=value_is_iterable,
        )
    if value.cpm.product_kind == EOCONTAINER_CATEGORY:
        return DataTypeModel(
            type="container",
            spec=container_to_model(value),
            is_iterable=value_is_iterable,
        )
    raise EOComputingModelError(f"Only {EOPRODUCT_CATEGORY} and {EOCONTAINER_CATEGORY} allowed")


def _infer_parameter_spec(value: Any) -> ParameterSpec:
    """
    Infer a ParameterSpec from a runtime parameter value.

    Only the primitive type is inferred (int, float, str, bool).
    No constraints such as bounds, allowed values, or patterns are inferred.

    Parameters
    ----------
    value : Any
        Runtime parameter value.

    Returns
    -------
    ParameterSpec
        Inferred parameter specification.
    """
    value_type: ParameterValueType | None

    if isinstance(value, bool):
        value_type = "bool"
    elif isinstance(value, int):
        value_type = "int"
    elif isinstance(value, float):
        value_type = "float"
    elif isinstance(value, str):
        value_type = "str"
    else:
        value_type = None

    return ParameterSpec(
        required=True,
        value_type=value_type,
    )


def _infer_adf_spec(adf: "AuxiliaryDataFile") -> AdfRegexSpec:
    """
    Infer an AdfRegexSpec from an AuxiliaryDataFile instance.

    The inferred specification includes:
    - a path pattern based on the file extension (if available)
    - required adf_params keys based on provided metadata

    This inference is conservative and does not enforce:
    - path existence
    - strict path formats beyond suffix matching

    Parameters
    ----------
    adf : AuxiliaryDataFile
        Auxiliary data file instance.

    Returns
    -------
    AdfRegexSpec
        Inferred ADF specification.
    """
    required_adf_params = sorted((adf.adf_params or {}).keys())

    suffix = Path(adf.path).suffix if adf.path else ""
    path_pattern = rf".*{re.escape(suffix)}$" if suffix else None

    return AdfRegexSpec(
        spec=AdfSpec(
            path_pattern=path_pattern,
            required_adf_params=required_adf_params,
        ),
    )
