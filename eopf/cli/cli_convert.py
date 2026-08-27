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
cli_convert.py


cli implementation for conversion tool


"""

import logging
from typing import Any

import click

from eopf import EOConfiguration, __version__
from eopf.cli.cli import setup_cli_basic_logging
from eopf.cli.configuration import load_default_cli_configuration
from eopf.common.file_utils import format_s3_cloud_config
from eopf.config.secrets_manager import SecretsManager
from eopf.exceptions.errors import EONoRegisteredWriterError
from eopf.store.convert import NamingStrategy, convert
from eopf.store.writer_dispatcher import assert_writer_available


def _configure_conversion_options(mapping_folder: str | None, use_dask_config: bool) -> None:
    if mapping_folder is not None:
        EOConfiguration()["mapping__default_folder"] = mapping_folder
    EOConfiguration()["store__convert__use_dask_config"] = use_dask_config


def _resolve_naming_strategy(naming_strategy: str | None, target_engine: str | None) -> NamingStrategy:
    resolved_naming_strategy = NamingStrategy(naming_strategy.upper()) if naming_strategy else NamingStrategy.GIVEN
    if resolved_naming_strategy is not NamingStrategy.GIVEN and not target_engine:
        raise click.UsageError(
            "--target-engine is required when --naming-strategy is PRODUCT_NAME or PRODUCT_ID.",
        )
    return resolved_naming_strategy


def _store_kwargs(engine: str | None = None, s3_alias: str | None = None) -> dict[str, Any] | None:
    kwargs: dict[str, Any] = {"engine": engine} if engine else {}
    if s3_alias is not None:
        kwargs["storage_options"] = format_s3_cloud_config(SecretsManager().secrets(s3_alias))
    return kwargs or None


def _log_staging_options(logger: logging.Logger, stage_source: bool, stage_output: bool) -> None:
    if stage_source:
        logger.info("Source staging enabled: source will be downloaded to local temp before conversion")
    if stage_output:
        logger.info("Output staging enabled: product will be written locally then uploaded to target")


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
    "--use-dask-config",
    is_flag=True,
    help="Use the Dask context configured in EOConfiguration unless a Dask client already exists.",
)
@click.option(
    "--stage-source",
    is_flag=True,
    help="Download the source product to a local temporary folder before converting. Useful for S3 sources.",
)
@click.option(
    "--stage-output",
    is_flag=True,
    help=(
        "Write the converted product to a local temporary folder first, then upload to the target path. "
        "Useful for S3 targets."
    ),
)
@click.option(
    "--source-s3-alias",
    type=str,
    default=None,
    help="Secret alias for source S3 credentials (resolved via SecretsManager).",
)
@click.option(
    "--output-s3-alias",
    type=str,
    default=None,
    help="Secret alias for output S3 credentials (resolved via SecretsManager).",
)
def convert_cli(
    source_path: str,
    target_path: str,
    target_engine: str | None,
    mapping_folder: str | None,
    naming_strategy: str | None,
    use_dask_config: bool,
    stage_source: bool,
    stage_output: bool,
    source_s3_alias: str | None,
    output_s3_alias: str | None,
) -> int:
    """Convert a product to another format."""
    load_default_cli_configuration()
    setup_cli_basic_logging()

    logger = logging.getLogger("eopf.cli.convert")
    logger.info(f"CPM Version {__version__}")
    logger.info(f"Converting product {source_path} to {target_path}")
    logger.info(f"Target engine: {target_engine}")
    _log_staging_options(logger, stage_source, stage_output)

    _configure_conversion_options(mapping_folder, use_dask_config)
    resolved_naming_strategy = _resolve_naming_strategy(naming_strategy, target_engine)
    source_store_kwargs = _store_kwargs(s3_alias=source_s3_alias)
    target_store_kwargs = _store_kwargs(engine=target_engine, s3_alias=output_s3_alias)

    try:
        if target_engine is None and resolved_naming_strategy is NamingStrategy.GIVEN:
            assert_writer_available(path=target_path)
        _, name = convert(
            source_path=source_path,
            target_path=target_path,
            source_store_kwargs=source_store_kwargs,
            target_store_kwargs=target_store_kwargs,
            naming_strategy=resolved_naming_strategy,
            stage_source=stage_source,
            stage_target=stage_output,
        )
        logger.info(f"Converted to {name}")

    except EONoRegisteredWriterError as exc:
        logger.error("Error while converting product")
        logger.error(f"{exc}")
        raise click.ClickException(
            f"{exc}. Insight: CPM 3 filename policies are explicit. Use GIVEN (Default) with a full target filename "
            "that has a supported writer extension, or use PRODUCT_NAME/PRODUCT_ID with "
            "--target-engine (for example, cpm_zarr). The automatic filename strategy detection "
            "from CPM 2 is no longer available.",
        ) from exc
    except Exception as exc:
        logger.error("Error while converting product")
        logger.error(f"{exc}")
        raise click.ClickException("Error while converting product") from exc

    logger.info(f"Product successfully written in {target_path}")
    return 0
