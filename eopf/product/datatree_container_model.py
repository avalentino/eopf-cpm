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
"""Container validation models and model conversion helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, field_validator
from xarray import DataTree

from eopf.common.constants import EOCONTAINER_CATEGORY, EOPRODUCT_CATEGORY
from eopf.common.functions_utils import get_all_paths_in_dict, nested_dict_from_paths, validate_semver
from eopf.product.datatree_product_model import (
    DEFAULT_GENERATED_MODEL_VERSION,
    EOProductModel,
    model_to_product,
    product_to_model,
)
from eopf.product.datatree_validation import AttributeModel
from eopf.product.product_convention_provider import get_product_convention


class EOContainerModel(BaseModel):
    """
    Pydantic model describing constraints for an EOPF container ``DataTree``.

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

    sub_products: dict[str, EOProductModel] | None = None
    sub_containers: dict[str, EOContainerModel] | None = None

    attrs: dict[str, AttributeModel] | None = None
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
    def _normalize_versions(cls, value: str | None) -> str | None:
        if value is None:
            return None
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


def container_to_model(container: DataTree) -> EOContainerModel:
    """
    Create a container validation model from a DataTree container.
    """
    model = EOContainerModel(
        product_type=(container.cpm.product_type if container.cpm.product_type is not None else ".*"),
        model_version=DEFAULT_GENERATED_MODEL_VERSION,
        attrs={p: AttributeModel() for p in get_all_paths_in_dict(container.attrs)},
        sub_products={
            n: product_to_model(product=p)
            for n, p in container.children.items()
            if p.cpm.product_kind == EOPRODUCT_CATEGORY
        },
        sub_containers={
            n: container_to_model(container=c)
            for n, c in container.children.items()
            if c.cpm.product_kind == EOCONTAINER_CATEGORY
        },
    )

    return _post_process_model(model)


def _post_process_model(model: EOContainerModel) -> EOContainerModel:
    if model.attrs is None:
        return model
    model.attrs = _post_process_generated_model_attrs(model.attrs)

    return model


def _post_process_generated_model_attrs(attrs: dict[str, AttributeModel]) -> dict[str, AttributeModel]:
    convention = get_product_convention()
    hook = getattr(convention, "post_process_generated_model_attrs", None)
    if hook is None:
        return attrs
    return hook(attrs)


def container_to_model_json_file(container: DataTree, filepath: Path) -> None:
    """
    Create a container validation model JSON file.
    """
    with filepath.open("w") as f:
        f.write(container_to_model(container).model_dump_json(indent=4, exclude_unset=True))


def model_to_container(model: EOContainerModel) -> DataTree:
    """
    Create a dummy container from a model.
    """
    attrs_to_use = {} if model.attrs is None else model.attrs
    result = DataTree(name="TOBEDEFINED")
    result.attrs = nested_dict_from_paths(list(attrs_to_use.keys()))
    result.cpm.product_type = model.product_type
    if model.processing_version is not None:
        result.cpm.processing_version = model.processing_version
    if model.sub_products is not None:
        for product_name, constraint in model.sub_products.items():
            result[product_name] = model_to_product(constraint)
    if model.sub_containers is not None:
        for container_name, container_constraint in model.sub_containers.items():
            result[container_name] = model_to_container(container_constraint)

    return result
