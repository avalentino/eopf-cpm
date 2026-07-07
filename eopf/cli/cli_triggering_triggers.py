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
cli_triggering_trigger.py

Triggering CLI command implementation
"""

import importlib
import json
import logging
import urllib.parse as urlparser
import warnings
from pprint import pformat
from typing import Any

import click
import requests
import yaml

from eopf import EOConfiguration, __version__
from eopf.cli.cli import async_cmd, click_callback
from eopf.exceptions.errors import ExceptionWithExitCode
from eopf.triggering.payload_loader import load_triggering_payload_file
from eopf.triggering.runner import EORunner
from eopf.common.execution_status import get_execution_status


def _load_yaml_file(file_name: str) -> dict[str, Any]:
    """Load a triggering YAML file and recursively resolve supported section includes."""
    return load_triggering_payload_file(file_name)


load_yaml_file = click_callback(_load_yaml_file)


def _format_server_info(value: str) -> str:
    """Ensure the server URL ends with /run."""
    url = urlparser.urlparse(value)
    if not url.path.endswith("/run"):
        stripped_url = url.geturl().rstrip("/")
        url = urlparser.urlparse(f"{stripped_url}/run")
    return url.geturl()


format_server_info = click_callback(_format_server_info)


class CustomClickException(click.ClickException):
    def __init__(self, message: str, exit_code: int = 3) -> None:
        super().__init__(message)
        self.exit_code = exit_code


@click.group(
    name="trigger",
    help=f"CLI commands to trigger EOProcessingUnit\n\nCPM Version {__version__}",
    no_args_is_help=True,
)
def trigger_cli() -> None:
    """Trigger-related commands."""


@trigger_cli.command(
    name="tasktable",
    help=(f"Request the tasktable description from module_name/pu_name.\n\nCPM Version {__version__}"),
)
@click.argument("module_name")
@click.argument("pu_name")
@click.option("--output-file", type=click.Path())
@click.option("--mode")
@click.option("--list-mode", is_flag=True, help="List available modes and exit.")
@click.option("--list-params", is_flag=True, help="List requested parameters and exit.")
def tasktable_command(
    module_name: str,
    pu_name: str,
    output_file: str | None,
    mode: str | None,
    list_mode: bool,
    list_params: bool,
) -> None:
    """Get tasktable information for a processing unit."""
    logger = logging.getLogger()
    logger.info(f"CPM Version {__version__}")
    logger.info(f"Retrieving TaskTable for {module_name}.{pu_name}")

    try:
        module = importlib.import_module(module_name)
        try:
            unit_class = getattr(module, pu_name)
        except AttributeError as exc:
            logger.error(f"Class {pu_name} not found in module {module_name} for workflow")
            raise click.ClickException(f"Class {pu_name} not found in module {module_name}") from exc

    except (
        ImportError,
        ModuleNotFoundError,
        SyntaxError,
        AttributeError,
        PermissionError,
        ValueError,
        TypeError,
        OSError,
        NameError,
    ) as exc:
        logger.error(f"Error while importing module {module_name}: {type(exc)} {exc}")
        raise click.ClickException(f"Error while importing module {module_name}: {exc}") from exc

    if list_mode:
        modes_str = ", ".join(unit_class.get_available_modes())
        logger.info(f"Available modes: {modes_str}")
        logger.info(f"Default mode: {unit_class.get_default_mode()}")
        return

    if list_params:
        logger.info("\n\n" + pformat(EOConfiguration().requested_params_description()))
        return

    selected_mode = mode if mode else unit_class.get_default_mode()
    tasktable = unit_class.get_tasktable_description(selected_mode)

    if output_file is not None:
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(tasktable, f)

    logger.info(tasktable)


@trigger_cli.command(
    name="local",
    help=(
        "Run the payload on the current machine from the given YAML data.\n\n"
        "This command only selects where triggering itself is executed.\n"
        "It does not force local Dask resources: payload context_managers decide\n"
        "whether a Dask context or any other runtime context is entered.\n\n"
        "If working dir is not provided, it is set to YAML_DATA_FILE.parent.\n"
        "Relative paths in the YAML file are resolved from that working directory."
    ),
)
@click.argument(
    "yaml_data_file",
    type=click.Path(exists=True, file_okay=True, dir_okay=False),
)
@click.option("--working-dir", type=click.Path(), help="Working directory to use.")
def local_command(
    yaml_data_file: str,
    working_dir: str | None,
) -> None:
    """Run the payload on the current machine from a YAML file."""
    logger = logging.getLogger("eopf.trigger.local")
    logger.info(f"CPM Version {__version__}")
    logger.info(f"RUN with {yaml_data_file}")

    runner = EORunner()
    try:
        runner.run_from_file(yaml_data_file, working_dir=working_dir)
    except ExceptionWithExitCode as err:
        logger.error(f"Error running {yaml_data_file}: {err}")
        raise err
    except Exception as err:
        logger.error(f"Standard exception : Error running {yaml_data_file}: {err}")
        raise
    exit_code = get_execution_status().exit_code
    if exit_code != 0:
        raise click.exceptions.Exit(exit_code)


@trigger_cli.command(
    name="request",
    help="Trigger a specific EOProcessingUnit on the target web server from the given YAML data.",
)
@click.argument(
    "yaml_data_file",
    type=click.Path(exists=True, file_okay=True, dir_okay=False),
    callback=load_yaml_file,
)
@click.option(
    "--server-info",
    default="http://127.0.0.1:8080",
    callback=format_server_info,
    show_default=True,
    help="Target server.",
)
def request_command(
    yaml_data_file: dict[str, Any],
    server_info: str,
) -> None:
    """Send the request to the web service to trigger EOTrigger.run."""
    response = requests.post(
        url=server_info,
        json=yaml.safe_dump(yaml_data_file),
        timeout=60,
    )
    response_content = response.content.decode("utf-8", errors="replace")
    click.echo(
        f"Server return status code {response.status_code} with content: {response_content}",
    )


@trigger_cli.command(
    name="kafka",
    help="Trigger a specific EOProcessingUnit on the target Kafka server from the given YAML data.",
)
@click.argument(
    "yaml_data_file",
    type=click.Path(exists=True, file_okay=True, dir_okay=False),
    callback=load_yaml_file,
)
@click.option(
    "--kafka-server",
    default="127.0.0.1:9092",
    show_default=True,
    help="Kafka server information.",
)
@click.option(
    "--kafka-topic",
    default="run",
    show_default=True,
    help="Kafka topic.",
)
@async_cmd
async def kafka_command(
    yaml_data_file: dict[str, Any],
    kafka_server: str,
    kafka_topic: str,
) -> None:
    """Send the request to Kafka to trigger EOTrigger.run."""
    warnings.warn("Kafka call is deprecated, no guarantee to work", DeprecationWarning)

    from aiokafka import AIOKafkaProducer

    producer = AIOKafkaProducer(bootstrap_servers=kafka_server)
    await producer.start()
    try:
        msg = await producer.send_and_wait(
            kafka_topic,
            yaml.dump(yaml_data_file).encode("utf-8"),
        )
    finally:
        await producer.stop()

    click.echo(f"{msg}")
