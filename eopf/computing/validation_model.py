"""Pydantic models for EO processing validation configuration."""

import re
from dataclasses import dataclass
from typing import Any, Literal, Self, cast

from pydantic import BaseModel, Field, model_validator

from eopf.common.pydantic_helpers import BaseRegexSpec
from eopf.exceptions.errors import EOComputingModelError
from eopf.product.datatree_container_model import EOContainerModel
from eopf.product.datatree_product_model import EOProductModel


class DataTypeModel(BaseRegexSpec):
    """Model describing an input or output data type specification.

    For attribute constraints in ``spec``, prefer ``attrs_schema`` over
    ``attrs`` for richer type, value and nested object/list validation.
    JSON Schema ignores ``EXACT``, ``AT_LEAST`` and ``ANY`` and applies its
    own rules unchanged. Both attribute formats remain supported and are
    checked when supplied together.

    See the `JSON Schema specification (Draft 2020-12)
    <https://json-schema.org/draft/2020-12>`__ and
    `Understanding JSON Schema
    <https://json-schema.org/understanding-json-schema/>`__ for examples.
    """

    type: Literal["product", "container"]
    spec: EOProductModel | EOContainerModel
    is_iterable: bool = False

    @model_validator(mode="before")
    @classmethod
    def discriminate_spec(cls, values: dict[str, Any]) -> dict[str, Any]:
        """Pick the right model for 'spec' depending on 'type'."""
        data_type = values.get("type")
        spec = values.get("spec", {})

        if data_type == "product":
            values["spec"] = EOProductModel.model_validate(spec)
        elif data_type == "container":
            values["spec"] = EOContainerModel.model_validate(spec)
        else:
            raise EOComputingModelError(f"Unknown type: {data_type}")

        return values


class AdfSpec(BaseModel):
    """Model describing auxiliary data file validation constraints."""

    required: bool = Field(
        default=True,
        description="Whether this auxiliary data file is mandatory for the selected processing mode.",
    )
    path_pattern: str | None = Field(
        default=None,
        description=(
            "Regular expression that the AuxiliaryDataFile.path value must match. "
            "If None, no path pattern validation is applied."
        ),
    )
    required_adf_params: list[str] = Field(
        default_factory=list,
        description="List of keys that must be present in AuxiliaryDataFile.adf_params.",
    )


ParameterValueType = Literal["int", "float", "str", "bool"]


class ParameterSpec(BaseModel):
    """Define an optional runtime keyword parameter."""

    required: bool = Field(
        default=True,
        description="Whether this parameter is mandatory for the selected processing mode.",
    )
    value_type: ParameterValueType | None = Field(
        default=None,
        description="Expected primitive type of the parameter value. If None, no type enforcement is applied.",
    )
    allowed_values: list[Any] | None = Field(
        default=None,
        description="List of allowed values for the parameter. If provided, the parameter value must be one of these. "
        "Overrides pattern",
    )
    min_value: float | None = Field(
        default=None,
        description="Minimum numeric value (inclusive) allowed for the parameter. Only applies to numeric types.",
    )
    max_value: float | None = Field(
        default=None,
        description="Maximum numeric value (inclusive) allowed for the parameter. Only applies to numeric types.",
    )
    pattern: str | None = Field(
        default=None,
        description="Regular expression that the parameter value must match. Only applies to string values.",
    )

    @model_validator(mode="after")
    def validate_constraints(self) -> Self:
        """Validate consistency of parameter value constraints."""
        if self.allowed_values is not None and self.pattern is not None:
            raise EOComputingModelError("ParameterSpec 'allowed_values' and 'pattern' cannot be used together.")

        if self.pattern is not None and self.value_type not in (None, "str"):
            raise EOComputingModelError("ParameterSpec 'pattern' can only be used with value_type='str'.")

        self._validate_min_max_constraints()

        return self

    def _validate_min_max_constraints(self) -> None:
        if (self.min_value is not None or self.max_value is not None) and self.value_type not in (None, "int", "float"):
            raise EOComputingModelError(
                "ParameterSpec 'min_value' and 'max_value' can only be used with value_type='int' or 'float'.",
            )

        if self.min_value is not None and self.max_value is not None and self.min_value > self.max_value:
            raise EOComputingModelError("ParameterSpec 'min_value' cannot be greater than 'max_value'.")


class AdfRegexSpec(BaseRegexSpec):
    """Regex-selectable auxiliary data file specification."""

    spec: AdfSpec = Field(..., description="ADF specification")


class ModeConfig(BaseModel):
    """Validation configuration for one processing mode."""

    inputs: dict[str, DataTypeModel] = Field(
        default_factory=dict,
        description="Inputs required for this mode (keys may be regex)",
    )
    adfs: dict[str, AdfRegexSpec] = Field(
        default_factory=dict,
        description="ADFs required for this mode (keys may be regex)",
    )
    outputs: dict[str, DataTypeModel] = Field(
        default_factory=dict,
        description="Outputs generated in this mode (keys may be regex)",
    )
    parameters: dict[str, ParameterSpec] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_regex_keys(self) -> Self:
        """Ensure all dict keys are valid regex patterns."""
        for group_name, mapping in [
            ("inputs", self.inputs),
            ("adfs", self.adfs),
            ("outputs", self.outputs),
        ]:
            for key in cast(dict[str, Any], mapping):
                try:
                    re.compile(key)
                except re.error as exc:
                    raise EOComputingModelError(f"Invalid regex in {group_name}: {key}") from exc
        return self


class EOProcessingModel(BaseModel):
    """Top-level validation model for processing modes.

    Prefer ``attrs_schema`` for attribute constraints in embedded product,
    container and variable specifications. JSON Schema provides richer type,
    value and nested object/list constraints than ``attrs``. It ignores
    ``EXACT``, ``AT_LEAST`` and ``ANY``; its rules apply unchanged.
    ``attrs`` remains supported, and both formats are checked when supplied
    together. This preference does not replace runtime ``ParameterSpec`` rules.

    See the `JSON Schema specification (Draft 2020-12)
    <https://json-schema.org/draft/2020-12>`__ and
    `Understanding JSON Schema
    <https://json-schema.org/understanding-json-schema/>`__ for examples.
    """

    available_modes: list[str] = Field(..., description="All supported processing modes")
    default_mode: str = Field(..., description="Default processing mode")
    modes_config: dict[str, ModeConfig] = Field(..., description="Per-mode configuration")

    @model_validator(mode="after")
    def validate_modes(self) -> Self:
        """Validate default mode and per-mode configuration consistency."""
        if self.default_mode not in self.available_modes:
            raise EOComputingModelError("default_mode must be one of available_modes")
        if self.default_mode not in self.modes_config:
            raise EOComputingModelError("modes must include a config for default_mode")
        missing_modes = set(self.available_modes) - set(self.modes_config.keys())
        if missing_modes:
            formatted_missing_modes = ", ".join(missing_modes)
            raise EOComputingModelError(f"modes is missing configs for: {formatted_missing_modes}")
        return self


ComputingAnomalyCategories = Literal["ADF", "INPUT", "OUTPUT", "PARAMETER"]


@dataclass
class ComputingAnomalyDescriptor:
    """
    Simple descriptor of an anomaly
    """

    category: ComputingAnomalyCategories
    description: str

    def __str__(self) -> str:
        return f"{self.category}: {self.description}"
