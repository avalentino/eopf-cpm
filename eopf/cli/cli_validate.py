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
cli_validate.py

CLI command to validate products
"""

import logging

import click
from xarray import DataTree

from eopf import __version__, open_datatree
from eopf.cli.cli import setup_cli_basic_logging
from eopf.cli.configuration import load_default_cli_configuration
from eopf.common.functions_utils import parse_flag_expr
from eopf.product.datatree_validation import ValidationMode


@click.command(
    name="validate",
    help=(
        "Validate a product.\n\n"
        f"CPM Version {__version__}\n\n"
        "Options:\n"
        "  --mode  Validation mode expression using ValidationMode flags, for example:\n"
        "          STRUCTURE | METADATA\n"
        "          NONE\n"
        "          MODEL | METADATA\n"
        "          FULL"
    ),
)
@click.argument("source_path", type=click.Path(exists=True))
@click.option("--mode", type=str, help="Validation mode expression.")
def validate_cli(source_path: str, mode: str | None) -> None:
    """Validate a product."""
    load_default_cli_configuration()
    setup_cli_basic_logging()

    logger = logging.getLogger("eopf.cli.validate")
    logger.info(f"CPM Version {__version__}")
    logger.info(f"Validate product {source_path}")

    try:
        validation_mode = parse_flag_expr(mode, ValidationMode) if mode is not None else ValidationMode.FULL
        logger.info(f"Using mode: {validation_mode}")

        eop: DataTree = open_datatree(filename_or_obj=source_path)
        logger.info(f"EO {eop.name} successfully loaded, starting to validate")

        _, anomalies = eop.cpm.is_valid(validation_mode=validation_mode)

        if anomalies:
            logger.error(f"Product {eop.name} is not valid !!!")
            for anom in anomalies:
                logger.error(f"** {anom.description}")
            raise click.ClickException(f"Product {eop.name} is not valid !!!")

        logger.info(f"Product {eop.name} is valid")

    except click.ClickException:
        raise
    except Exception as exc:
        logger.error("Error while validating product")
        logger.error(f"{exc}")
        raise click.ClickException("Error while validating product") from exc
