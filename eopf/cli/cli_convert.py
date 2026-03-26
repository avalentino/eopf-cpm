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
cli_convert.py


cli implementation for conversion tool


"""

from typing import Any

import click

from eopf import EOConfiguration, __version__, convert
from eopf.cli.cli import EOPFPluginCommandCLI
from eopf.logging import EOLogging
from eopf.store.convert import NamingStrategy


class EOCLIConvert(EOPFPluginCommandCLI):
    """EO cli command to Merge L1C/L2A S2 products.

    Parameters
    ----------
    context_settings: dict, optional
        default values provide to click

    See Also
    --------
    click.Command
    """

    name = "convert"
    cli_params: list[click.Parameter] = [
        click.Argument(["source_path"], type=click.Path()),
        click.Argument(["target_path"], type=click.Path()),
        click.Option(["--target-engine"], type=str),
        click.Option(["--mapping-folder"], type=click.Path()),
        click.Option(
            ["--naming-strategy"],
            type=str,
            help="naming strategy; GIVEN : keep origin target_path, PRODUCT_NAME : target_path / product.name + engine extension, PRODUCT_ID: target_path / product.id + engine extension",
        ),
    ]
    help = (
        "Convert a product to an other format\n\n\n"
        f"CPM Version {__version__}\n\n"
        "Args:\n\n"
        "  source_path = Source product to convert\n\n"
        "  target_path = Product to write the result to or directory\n\n"
        "  [--target-engine] = specify the target engine, mandatory with PRODUCT_NAME or PRODUCT_ID naming (ex: zarr)\n\n"
        "  [--mapping-folder] = specify alternative mapping folder\n\n"
        "  [--naming_strategy] = specify naming strategy\n\n"
    )

    @staticmethod
    def callback_function(
        source_path: str,
        target_path: str,
        target_engine: None | str,
        mapping_folder: None | str,
        naming_strategy: None | NamingStrategy,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        """

        Parameters
        ----------
        naming_strategy
        source_path
        target_path
        target_engine
        mapping_folder

        Returns
        -------

        """

        logger = EOLogging().get_logger("eopf.cli.convert")
        logger.info(f"CPM Version {__version__}")
        logger.info(f"Converting product {source_path} to {target_path}")
        logger.info(f"Target engine {target_engine}")

        if mapping_folder is not None:
            EOConfiguration()["mapping__folder"] = mapping_folder
        try:
            _, name = convert(
                source_path=source_path,
                target_path=target_path,
                target_store_kwargs={"engine": target_engine} if target_engine else None,
                naming_strategy=naming_strategy if naming_strategy is not None else "GIVEN",
            )
            logger.info(f"Converted to {name}")
        except Exception as e:
            logger.error("Error while converting product")
            logger.error(f"{e}")
            raise e

        logger.info(f"Product successfully written in {target_path}")
        return 0
