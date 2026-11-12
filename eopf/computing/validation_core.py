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
validation_core.py

Processing Unit input/output validation internal functions

"""

import re
from collections.abc import Mapping
from logging import Logger
from typing import Any

from xarray import DataTree

from eopf.common.constants import EOCONTAINER_CATEGORY, EOPRODUCT_CATEGORY
from eopf.computing.types import AuxiliaryDataFile, DataType, MappingAuxiliary, MappingDataType, is_iterable
from eopf.computing.validation_model import (
    AdfRegexSpec,
    ComputingAnomalyCategories,
    ComputingAnomalyDescriptor,
    DataTypeModel,
    ParameterSpec,
)
from eopf.exceptions.errors import EOComputingModelError
from eopf.product.datatree_container_model import EOContainerModel
from eopf.product.datatree_product_model import EOProductModel
from eopf.product.datatree_validation import AnomalyDescriptor


def _append_to_computing_anomalies(
    computing_anomalies: list[ComputingAnomalyDescriptor],
    category: ComputingAnomalyCategories,
    reason: str,
    logger: Logger | None,
) -> None:
    """
    Append to the anomaly list

    Parameters
    ----------
    computing_anomalies
    category
    reason
    logger

    Returns
    -------

    """
    computing_anomalies.append(
        ComputingAnomalyDescriptor(
            category,
            reason,
        ),
    )
    if logger is not None:
        logger.debug(reason)


def raise_if_anomalies(computing_anomalies: list[ComputingAnomalyDescriptor]) -> None:
    """
    Raise a EOComputingAnomalyDescriptor if anomaly is detected
    Parameters
    ----------
    computing_anomalies

    Returns
    -------

    """
    if computing_anomalies:
        details = "; ".join(f"{anom.category}: {anom.description}" for anom in computing_anomalies)
        raise EOComputingModelError(f"Parameters are not valid against schema. {details}")


def _validate_adfs(
    adfs_model: dict[str, AdfRegexSpec],
    adfs: "MappingAuxiliary",
    computing_anomalies: list[ComputingAnomalyDescriptor],
    logger: Logger,
) -> None:
    """
    Internal helper to validate ADF keys and occurrence constraints.

    Checks that:
        - Provided ADF names match declared regex patterns
        - Required ADFs are present (min_occurs)
        - Maximum occurrences are not exceeded (max_occurs)

    Parameters
    ----------
    adfs_model : dict[str, AdfRegexSpec]
        Declared ADF specifications (regex -> spec).

    adfs : MappingAuxiliary
        Provided ADF mapping.

    computing_anomalies : list[ComputingAnomalyDescriptor]
        List to append detected anomalies.

    logger : Logger
        Logger used for debug messages.
    """
    for adf_name, adf_value in adfs.items():
        _validate_single_adf(adf_name, adf_value, adfs_model, computing_anomalies, logger)

    # --- Check for missing declared adfs ---
    for pattern, spec in adfs_model.items():
        # Find all user inputs that match this declared pattern
        matches = [k for k in adfs if re.fullmatch(pattern, k)]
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


def _validate_single_adf(
    adf_name: str,
    adf_value: Any,
    adfs_model: dict[str, AdfRegexSpec],
    computing_anomalies: list[ComputingAnomalyDescriptor],
    logger: Logger,
) -> None:
    """
    Validate a single adf

    Parameters
    ----------
    adf_name
    adf_value
    adfs_model
    computing_anomalies
    logger

    Returns
    -------

    """
    matched = _match_regex_key(adf_name, adfs_model)
    if not matched:
        _append_to_computing_anomalies(
            computing_anomalies,
            "ADF",
            f"Unexpected adf name '{adf_name}' — no declared regex matches it.",
            logger,
        )
        return
    _, adf_regex_spec = matched
    spec = adf_regex_spec.spec

    if not isinstance(adf_value, AuxiliaryDataFile):
        _append_to_computing_anomalies(
            computing_anomalies,
            "ADF",
            f"ADF '{adf_name}' must be an AuxiliaryDataFile, got {type(adf_value).__name__}.",
            logger,
        )
        return

    if not isinstance(adf_value.path, str):
        _append_to_computing_anomalies(
            computing_anomalies,
            "ADF",
            f"ADF '{adf_name}' must define an str path.",
            logger,
        )
    elif adf_value.path == "":
        _append_to_computing_anomalies(
            computing_anomalies,
            "ADF",
            f"ADF '{adf_name}' must define a non-empty path.",
            logger,
        )
    else:
        if spec.path_pattern is not None and re.fullmatch(spec.path_pattern, adf_value.path) is None:
            _append_to_computing_anomalies(
                computing_anomalies,
                "ADF",
                f"ADF '{adf_name}' path '{adf_value.path}' does not match required pattern '{spec.path_pattern}'.",
                logger,
            )
    adf_params = adf_value.adf_params or {}
    for required_param in spec.required_adf_params:
        if required_param not in adf_params:
            _append_to_computing_anomalies(
                computing_anomalies,
                "ADF",
                f"ADF '{adf_name}' is missing required adf_params entry '{required_param}'.",
                logger,
            )


def _validate_inputs(
    input_model: dict[str, "DataTypeModel"],
    inputs: "MappingDataType",
    validate_product_model: bool,
    computing_anomalies: list[ComputingAnomalyDescriptor],
    logger: Logger,
) -> None:
    """
    Internal helper to validate input keys, types and structure.

    Checks that:
        - Input names match declared regex patterns
        - Iterable vs single value constraints are respected
        - Values are of expected type (DataTree)
        - Optional product/container model validation is applied

    Parameters
    ----------
    input_model : dict[str, DataTypeModel]
        Declared input specifications (regex -> spec).

    inputs : MappingDataType
        Provided inputs mapping.

    validate_product_model : bool
        Whether to validate product/container structure against model.

    computing_anomalies : list[ComputingAnomalyDescriptor]
        List to append detected anomalies.

    logger : Logger
        Logger used for debug messages.
    """

    for user_key, value in inputs.items():
        matched = _match_regex_key(user_key, input_model)
        if not matched:
            _append_to_computing_anomalies(
                computing_anomalies,
                "INPUT",
                f"Unexpected input name '{user_key}' — no declared regex matches it.",
                logger,
            )
            continue
        _, spec = matched
        expected_type = DataTree  # No longer other types
        if is_iterable(value):
            if not spec.is_iterable:
                _append_to_computing_anomalies(
                    computing_anomalies,
                    "INPUT",
                    f"Input name '{user_key}' — can't be iterable.",
                    logger,
                )
                continue
        else:
            if spec.is_iterable:
                _append_to_computing_anomalies(
                    computing_anomalies,
                    "INPUT",
                    f"Input name '{user_key}' — must be iterable and is a single element.",
                    logger,
                )
                continue
            _validate_single_input(
                user_key,
                value,
                spec,
                expected_type,
                validate_product_model,
                computing_anomalies,
                logger,
            )

    _validate_missing_inputs(input_model, inputs, computing_anomalies, logger)


def _validate_single_input(
    user_key: str,
    value: Any,
    spec: "DataTypeModel",
    expected_type: type,
    validate_product_model: bool,
    computing_anomalies: list[ComputingAnomalyDescriptor],
    logger: Logger,
) -> None:
    """
    Validate a single input

    Parameters
    ----------
    user_key
    value
    spec
    expected_type
    validate_product_model

    Returns
    -------

    """
    if not isinstance(value, expected_type):
        _append_to_computing_anomalies(
            computing_anomalies,
            "INPUT",
            f"Input '{user_key}' must be a single {expected_type.__name__}",
            logger,
        )
    if validate_product_model and isinstance(value, DataTree):
        _validate_data_type(spec.spec, user_key, value, computing_anomalies, logger, "INPUT")


def _validate_missing_inputs(
    input_model: dict[str, "DataTypeModel"],
    inputs: "MappingDataType",
    computing_anomalies: list[ComputingAnomalyDescriptor],
    logger: Logger,
) -> None:
    """
    Test for missing input in the input dict compared to the model list
    Parameters
    ----------
    input_model
    inputs

    Returns
    -------

    """
    for pattern, spec in input_model.items():
        matches = [k for k in inputs if re.fullmatch(pattern, k)]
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


def _validate_outputs(
    output_model: dict[str, "DataTypeModel"],
    outputs: "MappingDataType",
    validate_product_model: bool,
    computing_anomalies: list[ComputingAnomalyDescriptor],
    logger: Logger,
) -> None:
    """Validate user outputs against declared output model."""

    for user_key, value in outputs.items():
        _, spec = _get_pattern_and_spec_output(user_key, output_model, computing_anomalies, logger)
        expected_type = DataTree
        if spec is None:
            continue
        if is_iterable(value):
            if not spec.is_iterable:
                _append_to_computing_anomalies(
                    computing_anomalies,
                    "OUTPUT",
                    f"Output name '{user_key}' — can't be iterable.",
                    logger,
                )
                continue
        else:
            if spec.is_iterable:
                _append_to_computing_anomalies(
                    computing_anomalies,
                    "OUTPUT",
                    f"Output name '{user_key}' — must be iterable and is a single element.",
                    logger,
                )
                continue
            _validate_single_output(
                user_key,
                value,
                spec,
                expected_type,
                validate_product_model,
                computing_anomalies,
                logger,
            )

    _validate_missing_outputs(output_model, outputs, computing_anomalies, logger)


def _get_pattern_and_spec_output(
    user_key: str,
    output_model: dict[str, "DataTypeModel"],
    computing_anomalies: list[ComputingAnomalyDescriptor],
    logger: Logger,
) -> tuple[str, "DataTypeModel | None"]:
    matched = _match_regex_key(user_key, output_model)
    if not matched:
        _append_to_computing_anomalies(
            computing_anomalies,
            "OUTPUT",
            f"Unexpected output name '{user_key}' — no declared regex matches it.",
            logger,
        )
        return user_key, None
    return matched


def _validate_single_output(
    user_key: str,
    value: Any,
    spec: "DataTypeModel",
    expected_type: type,
    validate_product_model: bool,
    computing_anomalies: list[ComputingAnomalyDescriptor],
    logger: Logger,
) -> None:
    if not isinstance(value, expected_type):
        _append_to_computing_anomalies(
            computing_anomalies,
            "OUTPUT",
            f"Output '{user_key}' must be a single {expected_type.__name__}",
            logger,
        )
    if validate_product_model and isinstance(value, DataTree):
        _validate_data_type(spec.spec, user_key, value, computing_anomalies, logger, "OUTPUT")


def _validate_missing_outputs(
    output_model: dict[str, "DataTypeModel"],
    outputs: "MappingDataType",
    computing_anomalies: list[ComputingAnomalyDescriptor],
    logger: Logger,
) -> None:
    for pattern, spec in output_model.items():
        matches = [k for k in outputs if re.fullmatch(pattern, k)]
        count = len(matches)

        if count < spec.min_occurs:
            _append_to_computing_anomalies(
                computing_anomalies,
                "OUTPUT",
                f"Missing outputs matching pattern '{pattern}' — found {count}, requires at least {spec.min_occurs}",
                logger,
            )
        if spec.max_occurs is not None and count > spec.max_occurs:
            _append_to_computing_anomalies(
                computing_anomalies,
                "OUTPUT",
                f"Too many outputs matching pattern '{pattern}' — found {count}, max allowed is {spec.max_occurs}",
                logger,
            )


def _validate_kwargs(
    attr_model: dict[str, ParameterSpec],
    function_kwargs: Any,
    computing_anomalies: list[ComputingAnomalyDescriptor],
    logger: Logger,
) -> None:
    """
        Ensure **kwargs match the mode's declared parameter specifications.

    Checks:
    - unexpected parameters
    - missing required parameters
    - parameter primitive type
    - allowed values
    - numeric bounds
    - regex pattern for strings
    """

    # Check for unexpected function_kwargs
    for key in function_kwargs:
        if key not in attr_model:
            _append_to_computing_anomalies(
                computing_anomalies,
                "PARAMETER",
                f"Unexpected parameter '{key}' for mode.",
                logger,
            )

    # Check for missing required params
    for key, spec in attr_model.items():
        if spec.required and key not in function_kwargs:
            _append_to_computing_anomalies(
                computing_anomalies,
                "PARAMETER",
                f"Missing required parameter '{key}'.",
                logger,
            )
    # Check declared parameters
    for key, spec in attr_model.items():
        if key not in function_kwargs:
            if spec.required:
                _append_to_computing_anomalies(
                    computing_anomalies,
                    "PARAMETER",
                    f"Missing required parameter '{key}'.",
                    logger,
                )
            continue
        _validate_single_kwarg(key, function_kwargs[key], spec, computing_anomalies, logger)


def _validate_single_kwarg(
    key: str,
    value: Any,
    spec: ParameterSpec,
    computing_anomalies: list[ComputingAnomalyDescriptor],
    logger: Logger,
) -> None:
    """
    Ensure kwarg value match the mode's declared parameter specifications.

    Checks:
    - parameter primitive type
    - allowed values
    - numeric bounds
    - regex pattern for strings

    Parameters
    ----------
    attr_model
    function_kwargs
    computing_anomalies
    logger

    Returns
    -------

    """
    type_map: dict[str, tuple[type, ...]] = {
        "int": (int,),
        "float": (int, float),
        "str": (str,),
        "bool": (bool,),
    }

    # Type validation
    if spec.value_type is not None:
        expected_types = type_map[spec.value_type]

        # bool is a subclass of int in Python, so guard int/float explicitly
        if spec.value_type in {"int", "float"} and isinstance(value, bool):
            valid_type = False
        else:
            valid_type = isinstance(value, expected_types)

        if not valid_type:
            expected_name = spec.value_type
            _append_to_computing_anomalies(
                computing_anomalies,
                "PARAMETER",
                f"Parameter '{key}' must be of type {expected_name}, got {type(value).__name__}.",
                logger,
            )
            return

    _validate_single_kwarg_numeric(computing_anomalies, key, logger, spec, value)

    _validate_single_kwarg_value(computing_anomalies, key, logger, spec, value)


def _validate_single_kwarg_numeric(
    computing_anomalies: list[ComputingAnomalyDescriptor],
    key: str,
    logger: Logger,
    spec: ParameterSpec,
    value: bool | Any,
) -> None:
    # Numeric range validation
    if spec.min_value is not None or spec.max_value is not None:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if spec.min_value is not None and value < spec.min_value:
                _append_to_computing_anomalies(
                    computing_anomalies,
                    "PARAMETER",
                    f"Parameter '{key}' must be >= {spec.min_value}, got {value!r}.",
                    logger,
                )
            if spec.max_value is not None and value > spec.max_value:
                _append_to_computing_anomalies(
                    computing_anomalies,
                    "PARAMETER",
                    f"Parameter '{key}' must be <= {spec.max_value}, got {value!r}.",
                    logger,
                )


def _validate_single_kwarg_value(
    computing_anomalies: list[ComputingAnomalyDescriptor],
    key: str,
    logger: Logger,
    spec: ParameterSpec,
    value: bool | float | Any,
) -> None:
    # String regex validation
    if spec.pattern is not None:
        if not isinstance(value, str):
            _append_to_computing_anomalies(
                computing_anomalies,
                "PARAMETER",
                f"Parameter '{key}' must be a string to validate against pattern '{spec.pattern}'.",
                logger,
            )
        elif re.fullmatch(spec.pattern, value) is None:
            _append_to_computing_anomalies(
                computing_anomalies,
                "PARAMETER",
                f"Parameter '{key}' value '{value}' does not match pattern '{spec.pattern}'.",
                logger,
            )
    # Allowed values validation
    if spec.allowed_values is not None and value not in spec.allowed_values:
        _append_to_computing_anomalies(
            computing_anomalies,
            "PARAMETER",
            f"Parameter '{key}' must be one of {spec.allowed_values!r}, got {value!r}.",
            logger,
        )


def _match_regex_key(key: str, specs: Mapping[str, Any]) -> tuple[str, Any] | None:
    """
    Try to find a (pattern, spec) in 'specs' whose regex matches 'key'.
    Returns (pattern, spec) or None if no match.
    """
    for pattern, spec in specs.items():
        if re.fullmatch(pattern, key):
            return pattern, spec
    return None


def _validate_data_type(
    model: EOProductModel | EOContainerModel,
    input_name: str,
    product: "DataType",
    computing_anomalies: list[ComputingAnomalyDescriptor],
    logger: Logger,
    category: ComputingAnomalyCategories,
) -> None:
    """
    Validate that the datatype(product, container ...) validate it's model
    Parameters
    ----------

    product :  product datatype to validate
    input_name : input name for logging



    Returns
    -------

    """
    out_anom: list[AnomalyDescriptor] = []
    if product.cpm.product_kind == EOPRODUCT_CATEGORY:
        from eopf.product.datatree_product_validation import validate_product_against_model

        if not isinstance(model, EOProductModel):
            _append_to_computing_anomalies(
                computing_anomalies,
                category,
                f"Container model found while the data is a product for product : {input_name}",
                logger,
            )
            return
        validate_product_against_model(
            model=model,
            product=product,
            mode="AT_LEAST",
            logger=logger,
            out_anomalies=out_anom,
        )
    elif product.cpm.product_kind == EOCONTAINER_CATEGORY:
        from eopf.product.datatree_container_validation import validate_container_against_model

        if not isinstance(model, EOContainerModel):
            _append_to_computing_anomalies(
                computing_anomalies,
                category,
                f"Product model found while the data is a container for product : {input_name}",
                logger,
            )
            return
        validate_container_against_model(
            model=model,
            container=product,
            mode="AT_LEAST",
            logger=logger,
            out_anomalies=out_anom,
        )
    else:
        _append_to_computing_anomalies(
            computing_anomalies,
            category,
            f"Unknown product kind for product : {input_name}",
            logger,
        )
        return

    for anom in out_anom:
        _append_to_computing_anomalies(
            computing_anomalies,
            category,
            f"Invalid Product {input_name}: {anom.category} : {anom.description}",
            logger,
        )
