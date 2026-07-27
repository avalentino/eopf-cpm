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
cli_merge.py

Merging CLI command implementation
"""

import logging

import click
from zarr.errors import ContainsGroupError

import eopf.computing.merge
from eopf import __version__
from eopf.cli.cli import setup_cli_basic_logging
from eopf.cli.configuration import load_default_cli_configuration


@click.command(
    name="merge",
    help=(f"Merge multiple S2 L1C or S2 L2A products into a single one.\n\nCPM Version {__version__}"),
)
@click.argument("products_path", type=click.Path())
@click.argument("output_product", type=click.Path())
@click.option(
    "--recompute-attrs",
    is_flag=True,
    help="Recompute attributes.",
)
@click.option(
    "--sanity-check",
    is_flag=True,
    help="Run a quality check on the result.",
)
@click.option(
    "--allow-missing-tiles",
    is_flag=True,
    help="Allow missing tiles and fill them with zeros.",
)
@click.option(
    "--overwrite",
    is_flag=True,
    help="Allow overwriting an existing output product.",
)
def merge_cli(
    products_path: str,
    output_product: str,
    recompute_attrs: bool,
    sanity_check: bool,
    allow_missing_tiles: bool,
    overwrite: bool,
) -> int:
    """Merge multiple products into a single output product."""
    load_default_cli_configuration()
    setup_cli_basic_logging()

    logger = logging.getLogger("eopf.cli.merge")
    logger.info(f"CPM Version {__version__}")
    logger.info(f"Merging products in {products_path} to {output_product}")

    if allow_missing_tiles:
        logger.info("Missing tiles authorized")

    try:
        dt = eopf.computing.merge.open_and_combine_tiles(
            input_dir=products_path,
            allow_missing_tiles=allow_missing_tiles,
            update_mode=recompute_attrs,
        )
        dt.to_zarr(output_product, mode="w" if overwrite else "w-")

    except ContainsGroupError as exc:
        logger.error(
            f"Products most likely already exist in {output_product}; either use --overwrite or delete it",
        )
        logger.error(exc)
        raise click.ClickException(
            f"Output product already exists: {output_product}. Use --overwrite or delete it first.",
        ) from exc

    except ValueError as exc:
        logger.error("Error while merging tiles; try with --allow-missing-tiles option")
        logger.error(exc)
        raise click.ClickException("Error while merging tiles; try with --allow-missing-tiles.") from exc

    if sanity_check:
        logger.info("Sanity check activated")
        eopf.computing.merge.sanity_check(products_path, dt)

    logger.info(f"Product successfully written in {output_product}")
    return 0
