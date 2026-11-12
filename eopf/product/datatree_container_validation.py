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
datatree_container_validation.py

EOContainer validation implementation

"""

import re
from logging import Logger

from xarray import DataTree

from eopf.common.constants import EOCONTAINER_CATEGORY, EOPRODUCT_CATEGORY
from eopf.common.file_utils import load_json_file
from eopf.product.datatree_container_model import (
    EOContainerModel,
)
from eopf.product.datatree_validation import (
    AnomalyDescriptor,
    ModelValidationMode,
    append_to_anomalies,
    check_attributes_top_category,
    validate_attrs_against_jsonschema,
    validate_attrs_against_model,
)

# ------------------------------------ EOCONTAINER validation rules ------------------------------------

# ---------- Summary of the workflow for container validation


# ---------- Validation for top-level attributes in an EOContainer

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


def check_eocontainer_validity(container: DataTree, out_anomalies: list[AnomalyDescriptor], logger: Logger) -> None:
    """
    Check if the input container has a valid format.
    A generic EOContainer validation is applied for all products.
    What's more, if the product type is defined, a product validation based on the templates data structure
    is also applied.

    Parameters
    ----------
        container (EOContainer): input EOContainer
        validation_mode (str): selected validation mode: possible values
    """
    from eopf.product.datatree_product_validation import check_eoproduct_validity

    # ----------------- Generic checks
    # Check mandatory attribute categories exist in the EOProduct
    check_attributes_top_category(container, out_anomalies, logger)

    for element in container.children.values():
        if element.cpm.product_kind == EOPRODUCT_CATEGORY:
            check_eoproduct_validity(element, out_anomalies, logger)
        if element.cpm.product_kind == EOCONTAINER_CATEGORY:
            check_eocontainer_validity(element, out_anomalies, logger)


def check_coherent_dimension_container(
    eo_container: DataTree,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger | None,
) -> None:
    """
    Check that the dimensions of the container are coherent together

    Parameters
    ----------
    eo_container
    out_anomalies
    logger

    Returns
    -------

    """
    from eopf.product.datatree_product_validation import check_coherent_dimension_product

    for p in eo_container.children.values():
        if p.cpm.product_kind == EOPRODUCT_CATEGORY:
            check_coherent_dimension_product(p, out_anomalies, logger)
        elif p.cpm.product_kind == EOCONTAINER_CATEGORY:
            check_coherent_dimension_container(p, out_anomalies, logger)


############################################
#   EOContainer contract validation part
############################################


def validate_container_against_installed_model(
    container: DataTree,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger,
    validate_children_against_installed_models: bool = True,
) -> None:
    """
    Validate a container against its resolved installed model.

    The model is resolved from the configured model repository using the
    container ``product_type`` and ``product_version`` metadata, then loaded
    and applied to the input container.

    Optionally, child containers and child products are also validated against
    their own installed models.

    Parameters
    ----------
    container
        Input EOContainer to validate.
    out_anomalies
        Output anomaly list.
    logger
        Logger used to emit diagnostics.
    validate_children_against_installed_models
        Whether child products and child containers should also be validated
        against their own resolved installed models.

    Returns
    -------
    None
        Detected issues are appended to ``out_anomalies``.
    """
    from eopf.product.datatree_product_validation import validate_product_against_installed_model
    from eopf.product.model_factory import EOPFModelFactory

    if container.cpm.product_type is None:
        append_to_anomalies(
            out_anomalies,
            "MODEL",
            f"No container type found in container '{container.name}'",
            logger,
        )
        return
    if container.cpm.processing_version is None:
        append_to_anomalies(
            out_anomalies,
            "MODEL",
            (
                f"No processing_version found in container '{container.name}' "
                f"for product_type={container.cpm.product_type}"
            ),
            logger,
        )
        return
    try:
        model_factory = EOPFModelFactory()
        model_local = model_factory.get_model_path(
            product_type=container.cpm.product_type,
            processing_version=container.cpm.processing_version,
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
    loaded_cont = EOContainerModel(**data)
    validate_container_against_model(container, loaded_cont, "EXACT", out_anomalies, logger)

    if validate_children_against_installed_models:
        for element in container.children.values():
            if element.cpm.product_kind == EOCONTAINER_CATEGORY:
                validate_container_against_installed_model(
                    element,
                    out_anomalies,
                    logger,
                    validate_children_against_installed_models,
                )
            if element.cpm.product_kind == EOPRODUCT_CATEGORY:
                validate_product_against_installed_model(element, out_anomalies, logger)


def validate_container_against_model(
    container: DataTree,
    model: EOContainerModel,
    mode: ModelValidationMode,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger,
) -> None:
    """
    Validate a container against an :class:`EOContainerModel`.

    Prefer ``model.attrs_schema`` for richer attribute type, value and nested
    object/list constraints. JSON Schema ignores ``EXACT``, ``AT_LEAST`` and
    ``ANY`` and applies its rules unchanged. ``model.attrs`` remains supported;
    both formats are validated when supplied together.

    See the `JSON Schema specification (Draft 2020-12)
    <https://json-schema.org/draft/2020-12>`__ and
    `Understanding JSON Schema
    <https://json-schema.org/understanding-json-schema/>`__ for examples.

    Validation behavior depends on whether the validated container is
    considered a final published container or an intermediate/internal one.


    - ``product_type`` is interpreted as a regex pattern

    The function also validates:

    - attributes against the JSON schema
    - attributes against the explicit attribute model
    - child products against child product models
    - child containers against child container models

    Parameters
    ----------
    container
        Container to validate.
    model
        Container model.
    mode
        Validation strictness / anomaly handling mode.
    out_anomalies
        Output anomaly list.
    logger
        Logger used to emit diagnostics.


    Returns
    -------
    None
        Detected issues are appended to ``out_anomalies``.
    """
    logger.info(f"Validating {container.name}")
    _validate_container_type(
        container,
        model,
        out_anomalies,
        logger,
    )
    _validate_container_version(
        container,
        model,
        out_anomalies,
        logger,
    )

    product_regex_matched, container_regex_matched = _validate_container_elements(
        container,
        model,
        mode,
        out_anomalies,
        logger,
    )
    _validate_mandatory_container_elements(
        container,
        model,
        mode,
        out_anomalies,
        logger,
        container_regex_matched,
        product_regex_matched,
    )
    validate_attrs_against_jsonschema(container, model.attrs_schema, mode, out_anomalies, logger)
    validate_attrs_against_model(container, model.attrs, mode, out_anomalies, logger)


def _validate_container_type(
    container: DataTree,
    model: EOContainerModel,
    out_anomalies: list["AnomalyDescriptor"],
    logger: Logger,
) -> None:
    """
    Validate container type according to the model and validation context.

    Parameters
    ----------
    container
        Container to validate.
    model
        Container model.
    out_anomalies
        Output anomaly list.
    logger
        Logger used to emit diagnostics.


    Returns
    -------
    None
    """
    if model.product_type is not None:
        if container.cpm.product_type is None:
            append_to_anomalies(
                out_anomalies,
                "MODEL",
                "Input container product_type is None",
                logger,
            )
        elif re.fullmatch(model.product_type, container.cpm.product_type) is None:
            append_to_anomalies(
                out_anomalies,
                "MODEL",
                f"Wrong product type detected on container {container.cpm.product_type} "
                f"doesn't match {model.product_type} on container {container.name}",
                logger,
            )


def _validate_container_version(
    container: DataTree,
    model: EOContainerModel,
    out_anomalies: list["AnomalyDescriptor"],
    logger: Logger,
) -> None:
    """
    Validate container version according to the model and validation context.

    Parameters
    ----------
    container
        Container to validate.
    model
        Container model.
    out_anomalies
        Output anomaly list.
    logger
        Logger used to emit diagnostics.
    final_product
        Whether strict exact matching must be used.

    Returns
    -------
    None
    """
    if model.processing_version is not None:
        if container.cpm.processing_version is None:
            append_to_anomalies(
                out_anomalies,
                "MODEL",
                "Input container product version is None",
                logger,
            )
        elif container.cpm.processing_version != model.processing_version:
            append_to_anomalies(
                out_anomalies,
                "MODEL",
                f"Wrong container product version detected on product {container.cpm.processing_version} "
                f"doesn't match model {model.processing_version} on container {container.name}",
                logger,
            )


def _validate_mandatory_container_elements(
    container: DataTree,
    model: EOContainerModel,
    mode: ModelValidationMode,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger,
    container_regex_matched: list[str],
    product_regex_matched: list[str],
) -> None:
    """
    Validate mandatory elements in a container

    Parameters
    ----------
    container
    model
    mode
    out_anomalies
    logger
    container_regex_matched
    product_regex_matched

    Returns
    -------

    """
    if mode in ("EXACT", "AT_LEAST"):
        if model.sub_products is not None:
            for name_regex, product_model in model.sub_products.items():
                if name_regex not in product_regex_matched and product_model.required:
                    append_to_anomalies(
                        out_anomalies,
                        "MODEL",
                        f"Sub-product regex '{name_regex}' not found in container '{container.name}' while required",
                        logger,
                    )
        if model.sub_containers is not None:
            for name_regex, container_model in model.sub_containers.items():
                if name_regex not in container_regex_matched and container_model.required:
                    append_to_anomalies(
                        out_anomalies,
                        "MODEL",
                        f"Sub-container regex '{name_regex}' not found in container '{container.name}' while required",
                        logger,
                    )


def _validate_container_elements(
    container: DataTree,
    model: EOContainerModel,
    mode: ModelValidationMode,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger,
) -> tuple[list[str], list[str]]:
    """
    Validate sub element of container

    Parameters
    ----------
    container
    model
    mode
    out_anomalies
    logger

    Returns
    -------

    """
    product_regex_matched: list[str] = []
    container_regex_matched: list[str] = []
    for name, element in container.children.items():
        if element.cpm.product_kind == EOPRODUCT_CATEGORY:
            if not _validate_sub_product(element, model, mode, out_anomalies, logger, name, product_regex_matched):
                if mode == "EXACT":
                    append_to_anomalies(
                        out_anomalies,
                        "MODEL",
                        f"Product '{name}' not matched in model but is in {container.name}",
                        logger,
                    )
        elif (
            element.cpm.product_kind == EOCONTAINER_CATEGORY
            and not _validate_sub_container(
                element,
                model,
                mode,
                out_anomalies,
                logger,
                name,
                container_regex_matched,
            )
            and mode == "EXACT"
        ):
            append_to_anomalies(
                out_anomalies,
                "MODEL",
                f"Sub-container '{name}' not matched in model but is in {container.name}",
                logger,
            )
    return product_regex_matched, container_regex_matched


def _validate_sub_container(
    container: DataTree,
    model: EOContainerModel,
    mode: ModelValidationMode,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger,
    name: str,
    container_regex_matched: list[str],
) -> bool:
    """
    Validate sub containers of the container

    Parameters
    ----------
    container
    model
    mode
    out_anomalies
    logger
    name
    container_regex_matched

    Returns
    -------

    """
    logger.info(f"Validating sub container {container.name}")
    found = False
    if model.sub_containers is not None:
        for name_regex, container_model in model.sub_containers.items():
            if re.fullmatch(name_regex, name):
                found = True
                container_regex_matched.append(name_regex)
                validate_container_against_model(container, container_model, mode, out_anomalies, logger)
    return found


def _validate_sub_product(
    product: DataTree,
    model: EOContainerModel,
    mode: ModelValidationMode,
    out_anomalies: list[AnomalyDescriptor],
    logger: Logger,
    name: str,
    product_regex_matched: list[str],
) -> bool:
    """
    Validate sub product of the container

    Parameters
    ----------
    product
    model
    mode
    out_anomalies
    logger
    name
    product_regex_matched

    Returns
    -------

    """
    from eopf.product.datatree_product_validation import validate_product_against_model

    logger.info(f"Validating sub product {product.name}")
    found = False
    if model.sub_products is not None:
        for name_regex, product_model in model.sub_products.items():
            if re.fullmatch(name_regex, name):
                found = True
                product_regex_matched.append(name_regex)
                validate_product_against_model(product, product_model, mode, out_anomalies, logger)
    return found
