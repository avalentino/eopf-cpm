#
# Copyright (C) 2025 ESA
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
cli_analyse.py

CLI command to analyse products
"""

import logging
from typing import Any

import click
from xarray import DataTree

from eopf import __version__, open_datatree
from eopf.cli.cli import setup_cli_basic_logging
from eopf.cli.configuration import load_default_cli_configuration
from eopf.common.functions_utils import parse_flag_expr
from eopf.dask_utils.datatree_analyser import AnalysisMode, run_analysis


def _validate_mode_compatibility(
    analysis_mode: AnalysisMode,
    max_chunk_size: float | None,
    min_chunk_size: float,
    min_array_size: float | None,
    max_node: int | None,
) -> None:
    """Validate that options are compatible with the selected mode."""
    if min_chunk_size is not None:
        if not (analysis_mode & (AnalysisMode.Full | AnalysisMode.TooSmallChunks)):
            raise click.ClickException(
                f"Option --min_chunk_size requires 'Full' or 'TooSmallChunks' mode to be enabled. "
                f"Current mode: {analysis_mode}",
            )

    if max_chunk_size is not None:
        if not (analysis_mode & (AnalysisMode.Full | AnalysisMode.TooBigChunks)):
            raise click.ClickException(
                f"Option --max_chunk_size requires 'Full' or 'TooBigChunks' mode to be enabled. "
                f"Current mode: {analysis_mode}",
            )

    if min_array_size is not None:
        if not (analysis_mode & (AnalysisMode.Full | AnalysisMode.TooSmallArray)):
            raise click.ClickException(
                f"Option --min_array_size requires 'Full' or 'TooSmallArray' mode to be enabled. "
                f"Current mode: {analysis_mode}",
            )

    if max_node is not None:
        if not (analysis_mode & (AnalysisMode.Full | AnalysisMode.TooMuchNode)):
            raise click.ClickException(
                f"Option --max_node requires 'Full' or 'TooMuchNode' mode to be enabled. Current mode: {analysis_mode}",
            )


def _log_analysis_results(
    logger: logging.Logger,
    eop: DataTree,
    anomalies: list[Any],
) -> None:
    """Log analysis results and raise if anomalies found."""
    if anomalies:
        for anom in anomalies:
            logger.error(f"** {anom.message} : {anom.details}")
        raise click.ClickException(f"Product {eop.name} is not valid !!!")

    logger.info(f"Product {eop.name} is valid")


@click.command(
    name="analyse",
    help=(
        "Analyse a datatree.\n\n"
        f"CPM Version {__version__}\n\n"
        "Options:\n"
        "  --mode  Analysis mode expression using AnalysisMode flags, for example:\n"
        "          TooSmallChunks\n"
        "          TooBigChunks\n"
        "          TooSmallArray\n"
        "          TooMuchNode\n"
        "          Full (default value, aggregates all others modes)\n"
        "  --max_chunk_size Max chunk size in MB (requires Full or TooBigChunks mode)\n"
        "  --min_chunk_size Min chunk size in MB (requires Full or TooSmallChunks mode, 100Mb by default)\n"
        "  --min_array_size Min array size in MB (requires Full or TooSmallArray mode, 50Mb by default)\n"
        "  --max_node Max dask nodes (requires Full or TooMuchNode mode)."
    ),
)
@click.argument("source_path", type=click.Path(exists=True))
@click.option("--mode", type=str, default="Full", help="Analysis mode expression (default: Full).")
@click.option("--max_chunk_size", type=float, help="Max chunk size in MB.")
@click.option("--min_chunk_size", type=float, default=100.0, help="Min chunk size in MB (default: 100MB).")
@click.option("--min_array_size", type=float, default=50.0, help="Min array size in MB.")
@click.option("--max_node", type=int, help="Max dask nodes.")
def analyse_cli(
    source_path: str,
    mode: str | None,
    max_chunk_size: float | None,
    min_chunk_size: float,
    min_array_size: float | None,
    max_node: int | None,
) -> None:
    """Analysis a product."""
    load_default_cli_configuration()
    setup_cli_basic_logging()
    logger = logging.getLogger("eopf.cli.analyse")
    logger.info(f"CPM Version {__version__}")
    logger.info(f"Analysis product {source_path}")
    try:
        # Use Full mode by default if no mode specified
        if mode is None:
            mode = "Full"

        analysis_mode = parse_flag_expr(mode, AnalysisMode)
        logger.info(f"Using mode: {analysis_mode}")

        _validate_mode_compatibility(
            analysis_mode,
            max_chunk_size,
            min_chunk_size,
            min_array_size,
            max_node,
        )

        eop: DataTree = open_datatree(filename_or_obj=source_path)
        logger.info(f"EO {eop.name} successfully loaded, starting to analyse")
        logger.info(f"Using min_chunk_size threshold: {min_chunk_size} MB")

        anomalies = run_analysis(
            eop,
            analysis_mode,
            max_chunk_size=max_chunk_size,
            min_chunk_size=min_chunk_size,
            min_array_size=min_array_size,
            max_node=max_node,
        )

        _log_analysis_results(logger, eop, anomalies)

    except click.ClickException:
        raise
    except Exception as exc:
        logger.error("Error while analysing product")
        logger.error(f"{exc}")
        raise click.ClickException("Error while analysing datatree") from exc
