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
cli_model.py

CLI command to request/validate pydantic models
"""

import logging
from logging import Logger
from pathlib import Path
from typing import Any

import click
from xarray import DataTree

from eopf import EOConfiguration, __version__, open_datatree, write_datatree
from eopf.cli.cli import setup_cli_basic_logging
from eopf.cli.configuration import load_default_cli_configuration
from eopf.common.constants import EOCONTAINER_CATEGORY, EOPRODUCT_CATEGORY
from eopf.common.file_utils import load_json_file
from eopf.exceptions.errors import ExceptionWithExitCode
from eopf.product.datatree_container_model import (
    EOContainerModel,
    container_to_model_json_file,
    model_to_container,
)
from eopf.product.datatree_container_validation import (
    validate_container_against_installed_model,
    validate_container_against_model,
)
from eopf.product.datatree_product_model import (
    EOProductModel,
    model_to_product,
    product_to_model_json_file,
)
from eopf.product.datatree_product_validation import (
    validate_product_against_installed_model,
    validate_product_against_model,
)
from eopf.product.datatree_validation import AnomalyDescriptor
from eopf.product.model_factory import EOPFModelFactory


@click.group(
    name="model",
    help=f"CLI commands for pydantic model handling\n\nCPM Version {__version__}",
)
def model_cli() -> None:
    """Model-related commands."""


@model_cli.command(
    name="create",
    help=(f"Generate the JSON model of a product\n\nCPM Version {__version__}"),
)
@click.argument("source_path", type=click.Path(exists=True))
@click.option("--target-path", type=click.Path())
def create_model(source_path: str, target_path: str | None) -> None:
    """Create a JSON model from a product."""
    load_default_cli_configuration()
    setup_cli_basic_logging()

    logger = logging.getLogger("eopf.cli.model_create")
    logger.info(f"CPM Version {__version__}")
    logger.info(f"Creating model for product {source_path}")

    try:
        eop: DataTree = open_datatree(filename_or_obj=source_path)
        logger.info(f"EO {eop} successfully loaded, starting to write json model")

        target_fpath = (
            Path(target_path) if target_path is not None else Path(source_path).parent / f"{eop.cpm.product_type}.json"
        )

        if eop.cpm.product_kind == EOPRODUCT_CATEGORY:
            product_to_model_json_file(eop, target_fpath)
        elif eop.cpm.product_kind == EOCONTAINER_CATEGORY:
            container_to_model_json_file(eop, target_fpath)
        else:
            raise click.ClickException("Only container and product are supported")

    except click.ClickException:
        raise
    except Exception as exc:
        logger.error("Error while generating product model")
        logger.error(f"{exc}")
        raise click.ClickException("Error while generating product model") from exc

    logger.info("Model successfully written")


@model_cli.command(
    name="generate",
    help=(f"Generate a dummy Zarr product from a model\n\nCPM Version {__version__}"),
)
@click.argument("product_type", required=False)
@click.option("--target-path", type=click.Path())
@click.option("--model-path", type=click.Path(exists=True))
@click.option("--processing-version")
@click.option("--model-version")
@click.option("--overwrite", is_flag=True, help="Overwrite the target Zarr if it already exists.")
def generate_model_product(
    product_type: str | None,
    target_path: str | None,
    model_path: str | None,
    processing_version: str | None,
    model_version: str | None,
    overwrite: bool,
) -> None:
    """Generate a dummy product/container from a model and write it as Zarr."""
    load_default_cli_configuration()
    setup_cli_basic_logging()

    logger = logging.getLogger("eopf.cli.model_generate")
    logger.info(f"CPM Version {__version__}")

    try:
        if model_path is not None:
            model_content = load_json_file(model_path)
            default_name = Path(model_path).stem
            logger.info(f"Using model file {model_path}")
        else:
            if product_type is None:
                raise click.UsageError("Missing PRODUCT_TYPE or --model-path")
            model_content = EOPFModelFactory().get_model_content(
                product_type=product_type,
                processing_version=processing_version,
                model_version=model_version,
            )
            default_name = product_type
            logger.info(f"Using installed model for product type {product_type}")

        eop = _model_content_to_datatree(model_content)
        target_fpath = Path(target_path) if target_path is not None else Path(f"{default_name}.zarr")
        write_datatree(eop, target_fpath, engine="cpm_zarr", mode="w" if overwrite else "w-")

    except click.ClickException:
        raise
    except Exception as exc:
        logger.error("Error while generating dummy product")
        logger.error(f"{exc}")
        raise click.ClickException("Error while generating dummy product") from exc

    logger.info(f"Dummy product successfully written to {target_fpath}")


def _model_content_to_datatree(model_content: dict[str, Any]) -> DataTree:
    if "sub_products" in model_content or "sub_containers" in model_content:
        return model_to_container(EOContainerModel(**model_content))
    return model_to_product(EOProductModel(**model_content))


@model_cli.command(
    name="validate",
    help=(f"Validate a product against its model\n\nCPM Version {__version__}"),
)
@click.argument("source_path", type=click.Path())
@click.option("--model-path", type=click.Path())
def validate_model(source_path: str, model_path: str | None) -> None:
    """Validate a product against its model."""
    load_default_cli_configuration()
    setup_cli_basic_logging()

    logger = logging.getLogger("eopf.cli.model_validate")
    logger.info(f"CPM Version {__version__}")
    logger.info(f"Validation product {source_path}")

    if model_path is not None:
        logger.info(f"Using model file {model_path}")
    else:
        logger.info(f"Using official models in: {EOConfiguration().model__folder}")

    try:
        eop: DataTree = open_datatree(filename_or_obj=source_path)
        logger.info(f"EO {eop.name} successfully loaded, starting to validate model")

        anomalies: list[AnomalyDescriptor] = []

        if eop.cpm.product_kind == EOPRODUCT_CATEGORY:
            _validate_product(anomalies, eop, logger, model_path)
        elif eop.cpm.product_kind == EOCONTAINER_CATEGORY:
            _validate_container(anomalies, eop, logger, model_path)
        else:
            raise TypeError("Only container and product authorized")

        if anomalies:
            logger.error(f"Product {eop.name} is not valid against its model")
            for anom in anomalies:
                logger.error(f"** {anom.description}")
            raise ExceptionWithExitCode(
                f"Product {eop.name} is not valid against its model",
            )

        logger.info(f"Product {eop.name} is valid against its model")

    except ExceptionWithExitCode:
        raise
    except Exception as exc:
        logger.error("Error while validating product against model")
        logger.error(f"{exc}")
        raise ExceptionWithExitCode(
            "Error while validating product against model",
            exit_code=1,
        ) from exc


def _validate_container(
    anomalies: list[AnomalyDescriptor],
    eop: DataTree,
    logger: Logger,
    model_path: str | None,
) -> None:
    if model_path:
        data = load_json_file(Path(model_path))
        loaded_model = EOContainerModel(**data)
        validate_container_against_model(
            eop,
            out_anomalies=anomalies,
            logger=logger,
            model=loaded_model,
            mode="EXACT",
        )
    else:
        validate_container_against_installed_model(
            eop,
            out_anomalies=anomalies,
            logger=logger,
            validate_children_against_installed_models=False,
        )


def _validate_product(
    anomalies: list[AnomalyDescriptor],
    eop: DataTree,
    logger: Logger,
    model_path: str | None,
) -> None:
    if model_path:
        data = load_json_file(Path(model_path))
        loaded_model = EOProductModel(**data)
        validate_product_against_model(
            eop,
            out_anomalies=anomalies,
            logger=logger,
            model=loaded_model,
            mode="EXACT",
        )
    else:
        validate_product_against_installed_model(
            eop,
            out_anomalies=anomalies,
            logger=logger,
        )
