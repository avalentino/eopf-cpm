#
# Copyright (C) 2026 CS Group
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
cli_convert.py


cli implementation for conversion tool


"""

import logging

import click

from eopf import EOConfiguration, __version__
from eopf.cli.configuration import load_default_cli_configuration
from eopf.store.convert import NamingStrategy, convert


@click.command(
    name="convert",
    help=(f"Convert a product to another format.\n\nCPM Version {__version__}"),
)
@click.version_option(
    version=__version__,
    prog_name="eopf-cpm",
    message="%(prog)s %(version)s",
)
@click.argument("source_path", type=click.Path())
@click.argument("target_path", type=click.Path())
@click.option(
    "--target-engine",
    type=str,
    help="Target engine to use for output.",
)
@click.option(
    "--mapping-folder",
    type=click.Path(),
    help="Alternative mapping folder. If relative, relative to the current working directory.",
)
@click.option(
    "--naming-strategy",
    type=click.Choice(list(NamingStrategy), case_sensitive=False),
    help=(
        "Naming strategy: "
        "GIVEN = keep target_path as given, "
        "PRODUCT_NAME = target_path / product.name + engine extension, "
        "PRODUCT_ID = target_path / product.id + engine extension."
    ),
)
@click.option(
    "--use-multithreading",
    is_flag=True,
    help="Run conversion inside a Dask context. Requires the parallel optional dependencies.",
)
def convert_cli(
    source_path: str,
    target_path: str,
    target_engine: str | None,
    mapping_folder: str | None,
    naming_strategy: str | None,
    use_multithreading: bool,
) -> int:
    """Convert a product to another format."""
    load_default_cli_configuration()

    logger = logging.getLogger("eopf.cli.convert")
    logger.info(f"CPM Version {__version__}")
    logger.info(f"Converting product {source_path} to {target_path}")
    logger.info(f"Target engine: {target_engine}")

    if mapping_folder is not None:
        EOConfiguration()["mapping__default_folder"] = mapping_folder
    if use_multithreading:
        EOConfiguration()["store__convert__use_multithreading"] = True
    else:
        EOConfiguration()["store__convert__use_multithreading"] = False
    resolved_naming_strategy = NamingStrategy(naming_strategy.upper()) if naming_strategy else NamingStrategy.GIVEN
    if resolved_naming_strategy is not NamingStrategy.GIVEN and not target_engine:
        raise click.UsageError(
            "--target-engine is required when --naming-strategy is PRODUCT_NAME or PRODUCT_ID.",
        )

    try:
        _, name = convert(
            source_path=source_path,
            target_path=target_path,
            target_store_kwargs={"engine": target_engine} if target_engine else None,
            naming_strategy=resolved_naming_strategy,
        )
        logger.info(f"Converted to {name}")

    except Exception as exc:
        logger.error("Error while converting product")
        logger.error(f"{exc}")
        raise click.ClickException("Error while converting product") from exc

    logger.info(f"Product successfully written in {target_path}")
    return 0
