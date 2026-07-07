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
cli_qualitycontrol_triggers.py

QualityControl CLI command implementation
"""

import logging
from pathlib import Path

import click
from xarray import DataTree

from eopf import __version__, open_datatree, write_datatree
from eopf.cli.cli import setup_cli_basic_logging
from eopf.cli.configuration import load_default_cli_configuration
from eopf.qualitycontrol.eo_qc_processor import EOQCProcessor


@click.group(
    name="qualitycontrol",
    help=f"CLI commands to run EOQC processor\n\nCPM Version {__version__}",
    no_args_is_help=True,
)
def qualitycontrol_cli() -> None:
    """Quality control commands."""


@qualitycontrol_cli.command(
    name="check",
    help=(f"Request the OLQC check on a zarr EO product.\n\nCPM Version {__version__}"),
)
@click.argument("product_path", type=click.Path(exists=True))
@click.option(
    "--output-product",
    type=click.Path(),
    help="Product path to write the updated result to.",
)
@click.option(
    "--report-folder",
    type=click.Path(),
    help="Report folder to write to.",
)
@click.option(
    "--config-folder",
    type=click.Path(),
    help="Base config folder. If omitted, the default is used.",
)
@click.option(
    "--add-config-folder",
    type=click.Path(),
    help="Additional config folder to use.",
)
def qualitycontrol_check(
    product_path: str,
    output_product: str | None,
    report_folder: str | None,
    config_folder: str | None,
    add_config_folder: str | None,
) -> None:
    """Apply quality control checks on a product."""
    load_default_cli_configuration()
    setup_cli_basic_logging()

    logger = logging.getLogger()
    logger.info(f"CPM Version {__version__}")
    logger.info(f"Checking product {product_path}")

    if output_product is None and report_folder is None:
        logger.error("Need at least one of --output-product or --output-report")
        raise click.ClickException("Need at least one of --output-product or --output-report")

    config_folders: list[str | Path] | None
    if config_folder is None and add_config_folder is None:
        config_folders = None
    else:
        config_folders = []
        if config_folder is not None:
            config_folders.append(config_folder)
        if add_config_folder is not None:
            config_folders.append(add_config_folder)

    try:
        eoqc_processor = EOQCProcessor(
            config_folders=config_folders,
            update_attrs=(output_product is not None),
            report_folder=report_folder,
        )
        inproduct: DataTree = open_datatree(filename_or_obj=product_path)
        eoqc_processor.check(inproduct)

        if output_product is not None:
            write_datatree(filename_or_obj=output_product, dtree=inproduct)

    except Exception as exc:
        logger.error("Error while running quality control check")
        logger.error(f"{exc}")
        raise click.ClickException("Error while running quality control check") from exc
