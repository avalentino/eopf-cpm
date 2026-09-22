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
"""Product validation models and model conversion helpers."""

from pathlib import Path
from typing import Any

import numpy as np
import xarray
from pydantic import BaseModel, field_validator
from xarray import DataArray, DataTree

from eopf.common.functions_utils import get_all_paths_in_dict, nested_dict_from_paths, validate_semver
from eopf.common.type_utils import dask_array_module
from eopf.product.datatree_validation import AttributeModel
from eopf.product.product_convention_provider import get_product_convention
from eopf.product.structure_convention_protocol import ensure_product_structure_convention

DEFAULT_GENERATED_MODEL_VERSION = "1.0.0"


class EOVariableModel(BaseModel):
    """
    Pydantic model for variable validation.

    Prefer ``attrs_schema`` for attribute constraints: JSON Schema offers
    types, enumerations, bounds and nested object/list validation. It ignores
    ``EXACT``, ``AT_LEAST`` and ``ANY``; schema rules apply unchanged.
    ``attrs`` remains supported, and both are checked when supplied together.

    See the `JSON Schema specification (Draft 2020-12)
    <https://json-schema.org/draft/2020-12>`__ and
    `Understanding JSON Schema
    <https://json-schema.org/understanding-json-schema/>`__ for examples.
    """

    dtype: str | None = None
    dims: list[str] | None = None
    attrs: dict[str, "AttributeModel"] | None = None
    attrs_schema: dict[str, Any] | None = None
    required: bool = True

    @field_validator("dtype", mode="before")
    @classmethod
    def normalize_dtype(cls, v: Any) -> str | None:
        return np.dtype(v).name if isinstance(v, (np.dtype, type)) else str(v) if v is not None else None


class EOProductModel(BaseModel):
    """
    Pydantic model describing constraints for an EOProduct ``DataTree``.

    The model is used in different validation contexts: final published
    product validation, intermediate product validation and nested product
    validation inside containers.

    Prefer ``attrs_schema`` for attribute constraints: JSON Schema offers
    types, enumerations, bounds and nested object/list validation. It ignores
    ``EXACT``, ``AT_LEAST`` and ``ANY``; schema rules apply unchanged.
    ``attrs`` remains supported, and both are checked when supplied together.

    See the `JSON Schema specification (Draft 2020-12)
    <https://json-schema.org/draft/2020-12>`__ and
    `Understanding JSON Schema
    <https://json-schema.org/understanding-json-schema/>`__ for examples.
    """

    product_type: str | None = None
    processing_version: str | None = None
    model_version: str | None = None

    variables: dict[str, "EOVariableModel"] | None = None
    attrs: dict[str, "AttributeModel"] | None = None
    attrs_schema: dict[str, Any] | None = None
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

    @field_validator("processing_version", "model_version", mode="before")
    @classmethod
    def _normalize_version(cls, value: str | None) -> str | None:
        if value is None:
            return value
        if not isinstance(value, str):
            raise TypeError("version fields must be strings")
        value = value.strip()
        if not value:
            raise ValueError("version fields cannot be empty")
        return value

    @field_validator("processing_version")
    @classmethod
    def _validate_processing_version(cls, value: str | None) -> str | None:
        if value is None:
            return value
        get_product_convention().validate_processing_version(value, "processing_version")
        return value

    @field_validator("model_version")
    @classmethod
    def _validate_model_version(cls, value: str | None) -> str | None:
        if value is None:
            return value
        validate_semver(value, "model_version")
        return value


def product_to_model(product: DataTree) -> EOProductModel:
    """
    Generate an :class:`EOProductModel` from a DataTree-based product.
    """
    product_type: str | None = product.cpm.product_type
    product_version: str | None = product.cpm.processing_version

    product_attrs_model = {path: AttributeModel() for path in get_all_paths_in_dict(dict(product.attrs))}

    model = EOProductModel(
        product_type=product_type,
        processing_version=product_version,
        model_version=DEFAULT_GENERATED_MODEL_VERSION,
        attrs=product_attrs_model,
        variables=_fill_variables_model(product),
    )

    return _post_process_model(model)


def _fill_variables_model(product: DataTree) -> dict[str, EOVariableModel]:
    variables_model: dict[str, EOVariableModel] = {}

    for rel_path, node in product.subtree_with_keys:
        ds = node.ds
        if ds is None:
            continue

        base_path = "" if rel_path == "" else f"/{rel_path}"

        for var_name, dar in ds.data_vars.items():
            full_path = f"{base_path}/{var_name}" if base_path else f"/{var_name}"
            variables_model[full_path] = EOVariableModel(
                dims=[str(d) for d in dar.dims],
                dtype=str(dar.dtype) if dar.dtype is not None else "float64",
                attrs={p: AttributeModel() for p in get_all_paths_in_dict(dict(dar.attrs))},
            )
    return variables_model


def _post_process_model(model: EOProductModel) -> EOProductModel:
    """
    Adjust generated model constraints for known product-to-product variance.
    """
    if model.attrs is None:
        return model

    model.attrs = _post_process_generated_model_attrs(model.attrs)

    product_convention = ensure_product_structure_convention(get_product_convention())
    optional_variable_attrs = product_convention.get_optional_variable_attrs()
    if optional_variable_attrs is None or model.variables is None:
        return model

    _make_declared_variable_attrs_optional(model.variables, optional_variable_attrs)

    return model


def _post_process_generated_model_attrs(attrs: dict[str, AttributeModel]) -> dict[str, AttributeModel]:
    convention = get_product_convention()
    hook = getattr(convention, "post_process_generated_model_attrs", None)
    if hook is None:
        return attrs
    return hook(attrs)


def _make_declared_variable_attrs_optional(
    variables: dict[str, EOVariableModel],
    optional_variable_attrs: tuple[str, ...],
) -> None:
    for variable_model in variables.values():
        if variable_model.attrs is None:
            return
        variable_model.attrs = _make_variable_attrs_optional(
            variable_model.attrs,
            optional_variable_attrs,
        )


def _make_variable_attrs_optional(
    attrs: dict[str, AttributeModel],
    optional_variable_attrs: tuple[str, ...],
) -> dict[str, AttributeModel]:
    return {
        path: _optional_variable_attr_model(path, attribute, optional_variable_attrs)
        for path, attribute in attrs.items()
    }


def _optional_variable_attr_model(
    path: str,
    attribute: AttributeModel,
    optional_variable_attrs: tuple[str, ...],
) -> AttributeModel:
    if path not in optional_variable_attrs:
        return attribute
    return AttributeModel(required=False, dont_look_under=attribute.dont_look_under)


def product_to_model_json_file(product: DataTree, filepath: Path) -> None:
    """
    Convert a product to a JSON model file.
    """
    with filepath.open("w") as f:
        f.write(product_to_model(product).model_dump_json(indent=4, exclude_unset=True))


def model_to_product(model: EOProductModel) -> DataTree:
    """
    Generate a dummy product from an :class:`EOProductModel`.
    """
    attrs_to_use = {} if model.attrs is None else model.attrs
    attrs = nested_dict_from_paths(list(attrs_to_use.keys()))
    attrs = _post_process_attrs_from_model(attrs)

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


def _post_process_attrs_from_model(attrs: dict[str, Any]) -> dict[str, Any]:
    convention = get_product_convention()
    hook = getattr(convention, "post_process_attrs_from_model", None)
    if hook is None:
        return attrs
    return hook(attrs)


def _ensure_node(root: DataTree, path: str) -> DataTree | DataArray:
    """
    Ensure that a DataTree node exists at the given path.
    """
    if path in ("", "/"):
        return root

    node: DataTree | DataArray = root
    parts = [p for p in path.strip("/").split("/") if p]
    for part in parts:
        if part in node.children:
            node = node.children[part]
        else:
            child = DataTree(name=part)
            node[part] = child
            node = node[part]
    return node


def _model_to_variable(constraint: EOVariableModel, var_path: str, result: DataTree) -> None:
    """
    Insert a dummy variable into a DataTree according to an
    :class:`EOVariableModel`.
    """
    if constraint.dims is not None and len(constraint.dims) > 0:
        dims_to_use: tuple[str, ...] | None = tuple(constraint.dims)
        ndim = len(dims_to_use) if dims_to_use is not None else 1
    else:
        dims_to_use = None
        ndim = 1

    size_to_use = [50] * ndim
    chunks_to_use = [10] * ndim

    dtype_to_use = constraint.dtype if constraint.dtype is not None else "float64"
    attrs_to_use = {} if constraint.attrs is None else constraint.attrs
    nested_attrs = nested_dict_from_paths(list(attrs_to_use.keys()))

    parent_path, _, var_name = var_path.strip("/").rpartition("/")
    node = _ensure_node(result, parent_path)

    da = dask_array_module("Model To Variable")
    data = da.zeros(size_to_use, dtype=dtype_to_use, chunks=chunks_to_use)

    dar = xarray.DataArray(
        data,
        dims=dims_to_use,
        name=var_name,
        attrs=nested_attrs,
    )

    ds = node.ds if node.ds is not None else xarray.Dataset()

    if dims_to_use is not None:
        for dim, length in zip(dims_to_use, size_to_use):
            if dim not in ds.coords:
                coord_data = da.arange(length, dtype="int16", chunks=(chunks_to_use[0],))
                coord_da = xarray.DataArray(coord_data, dims=(dim,), name=dim)
                ds = ds.assign_coords({dim: coord_da})

    ds = ds.assign({var_name: dar})
    node.ds = ds
