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
import os
import stat
import urllib.parse as urlparser
import warnings
from collections.abc import Iterator
from pathlib import Path
from pprint import pformat
from typing import Any

import click
import requests
import yaml

from eopf import EOConfiguration, __version__
from eopf.cli.cli import async_cmd, click_callback, setup_cli_basic_logging
from eopf.common.execution_status import get_execution_status
from eopf.common.functions_utils import change_working_dir
from eopf.common.import_utils import import_module
from eopf.exceptions import TriggeringConfigurationError
from eopf.exceptions.errors import ExceptionWithExitCode, TriggerInvalidWorkflow
from eopf.triggering.parsers import validate_triggering_payload_structure
from eopf.triggering.payload_loader import INCLUDABLE_PAYLOAD_SECTIONS, load_triggering_payload_file
from eopf.triggering.runner import EORunner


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


class _PayloadStructureLoader(yaml.SafeLoader):
    """Read CPM tagged mappings as data, without constructing runtime objects."""

    def construct_tagged_mapping(self, node: yaml.Node) -> Iterator[dict[Any, Any]]:
        """Use a loader-typed callback for PyYAML's constructor registration."""
        yield from self.construct_yaml_map(node)


for _tag in ("!ZarrCompressor", "!BasicAuth", "!AioHttpBasicAuth", "!aiohttp.BasicAuth"):
    _PayloadStructureLoader.add_constructor(_tag, _PayloadStructureLoader.construct_tagged_mapping)


def _validate_payload_structure_file(payload_file: Path) -> None:
    """Validate inline payload sections without resolving included files."""
    logger = logging.getLogger("eopf.cli.trigger.validate")
    logger.info("Checking payload structure")
    loader = _PayloadStructureLoader(payload_file.read_text(encoding="utf-8"))
    try:
        payload = loader.get_single_data()
    finally:
        loader.dispose()

    if not isinstance(payload, dict):
        raise click.ClickException("Payload must contain a YAML mapping")

    # Included sections are opaque references. Use empty valid structures
    # only for those sections, retaining required-field checks elsewhere.
    payload = dict(payload)
    if "io" not in payload and "I/O" in payload:
        payload["io"] = payload.pop("I/O")
    for section in INCLUDABLE_PAYLOAD_SECTIONS:
        if isinstance(payload.get(section), str):
            if section == "io":
                payload[section] = {}
            else:
                payload.pop(section)

    validate_triggering_payload_structure(payload)


def _prepare_validation_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Load only the configuration needed by workflow and preflight validation."""
    # Keep preparation dependencies local to the levels that use them.
    from eopf.common.file_utils import make_absolute_path  # pylint: disable=import-outside-toplevel
    from eopf.config.secret_providers.file_secret_store import (
        FileSecretStore,  # pylint: disable=import-outside-toplevel
    )
    from eopf.config.secrets_manager import SecretsManager  # pylint: disable=import-outside-toplevel
    from eopf.product.product_convention_provider import (  # pylint: disable=import-outside-toplevel
        configure_product_convention,
        reset_product_convention,
    )
    from eopf.triggering.parsers import (  # pylint: disable=import-outside-toplevel
        ConfigFilesSection,
        GeneralConfigurationSection,
        ProductConventionSection,
        SecretSection,
        load_section,
        normalize_legacy_dask_context_section,
    )
    from eopf.triggering.payload_loader import prepare_triggering_payload  # pylint: disable=import-outside-toplevel

    payload = prepare_triggering_payload(normalize_legacy_dask_context_section(payload))
    configuration = EOConfiguration()
    configuration.clear_loaded_configurations()
    SecretsManager.clear()
    reset_product_convention()

    convention = load_section(payload, ProductConventionSection).product_convention
    if convention is not None:
        convention = convention.make_absolute()
        module = import_module(convention.module, convention.folder)
        try:
            convention_class = getattr(module, convention.convention)
        except AttributeError as exc:
            raise TriggerInvalidWorkflow(
                f"Product convention {convention.convention} not found in module {convention.module}",
            ) from exc
        configure_product_convention(convention_class)

    config_files = [path.resolve() for path in load_section(payload, ConfigFilesSection).config]
    general_config = dict(load_section(payload, GeneralConfigurationSection).general_configuration)
    if payload.get("id") is not None and "triggering__id" not in general_config:
        general_config["triggering__id"] = payload["id"]
    for config_file in config_files:
        configuration.load_file(config_file)
    secret_files = [make_absolute_path(path) for path in load_section(payload, SecretSection).secret]
    for secret_file in secret_files:
        SecretsManager().add_provider(FileSecretStore(secret_file))
    configuration.load_dict(general_config)
    if configuration.get("triggering__load_default_configuration", True):
        configuration.load_default_file(policy="old")
    return payload


def _validate_payload_workflow(payload: dict[str, Any], *, check_input_paths: bool) -> None:
    """Validate workflow declarations without invoking the triggering runner."""
    # Planning dependencies are unnecessary for structural validation.
    from eopf.triggering.parsers import build_io, build_workflow_unit  # pylint: disable=import-outside-toplevel
    from eopf.triggering.workflow_plan import WorkflowPlanner  # pylint: disable=import-outside-toplevel
    from eopf.triggering.workflow_validation import WorkflowValidator  # pylint: disable=import-outside-toplevel

    logger = logging.getLogger("eopf.cli.trigger.validate")
    logger.info("Preparing payload configuration")
    payload = _prepare_validation_payload(payload)
    logger.info("Checking resolved payload structure")
    structure = validate_triggering_payload_structure(payload)
    logger.info("Checking processors, workflow dependencies, and I/O declarations")
    for external_module in structure.external_modules.external_modules:
        external_module = external_module.make_absolute()
        import_module(external_module.name, external_module.folder)
    io_config = build_io(structure.io.io)
    units = [build_workflow_unit(raw) for raw in structure.workflow.workflow]
    plan = WorkflowPlanner().build([unit for unit in units if unit is not None])
    WorkflowValidator(plan=plan).validate(io_config.adfs, io_config.input_products, io_config.output_products)
    if check_input_paths:
        from eopf.triggering.workflow_input import WorkflowInputManager  # pylint: disable=import-outside-toplevel

        logger.info("Checking input and ADF references")
        WorkflowInputManager(plan=plan).validate_input_references(io_config.input_products, io_config.adfs)
        logger.info("Checking output destinations")
        for output in io_config.output_products.values():
            _validate_output_destination(output.path, output.path_type.value, output.writer_params, output.id)


def _validate_local_output(path: Path, *, folder: bool) -> None:
    """Check existing targets or writable ancestors without creating anything."""
    target = path
    while True:
        try:
            mode = target.stat().st_mode
            break
        except FileNotFoundError:
            if target.is_symlink():
                raise ValueError("Dangling output symlink") from None
            target = target.parent
    if (target != path or folder) and not stat.S_ISDIR(mode):
        raise NotADirectoryError(target)
    permissions = os.W_OK | os.X_OK if stat.S_ISDIR(mode) else os.W_OK
    if not os.access(target, permissions):
        raise PermissionError("Output destination is not writable or traversable")


def _validate_output_destination(path: str, path_type: str, writer_params: dict[str, Any], identifier: str) -> None:
    """Check local accessibility or S3 prefix reachability without writing outputs."""
    from eopf.common.file_utils import AnyPath  # pylint: disable=import-outside-toplevel

    try:
        target = AnyPath(path, auto_open_archives=False, **writer_params.get("storage_options", {}))
        if target.protocol == "s3":
            bucket, key, _ = target.fs.split_path(target.fs_path)
            if not bucket:
                raise ValueError("Missing S3 bucket")
            prefix = key.rstrip("/") + "/" if key and path_type == "folder" else key
            target.fs.call_s3("list_objects_v2", Bucket=bucket, Prefix=prefix, MaxKeys=1)
        elif target.protocol in {"file", "local"}:
            _validate_local_output(Path(target.fs_path).absolute(), folder=path_type == "folder")
    except Exception as exc:
        # Backend exception messages can contain credentials; report only their type.
        raise TriggerInvalidWorkflow(
            f"Output {identifier} destination {path} is not accessible ({type(exc).__name__})",
        ) from exc


@trigger_cli.command(
    name="validate",
    no_args_is_help=True,
    help=(
        "Validate a triggering payload. Structure checks inline fields and types only. "
        "Workflow resolves configuration and checks processors, dependencies, and I/O declarations. "
        "Preflight also checks local/S3 input/ADF paths and output destinations without writing. "
        "No level executes processing or starts runtime contexts."
    ),
)
@click.argument("payload_file", type=click.Path(path_type=Path))
@click.option(
    "--level",
    type=click.Choice(["structure", "workflow", "preflight"]),
    default="structure",
    show_default=True,
)
@click.option(
    "--working-dir",
    type=click.Path(path_type=Path),
    help="Working directory for workflow/preflight validation; defaults to the payload directory.",
)
def validate_payload_command(payload_file: Path, level: str, working_dir: Path | None) -> None:
    """Validate the supplied payload at the selected level."""
    if level == "structure" and working_dir is not None:
        raise click.UsageError("--working-dir requires --level workflow or --level preflight")
    setup_cli_basic_logging()
    logger = logging.getLogger("eopf.cli.trigger.validate")
    logger.info("Validating payload at %s level", level)
    if level != "structure":
        try:
            logger.info("Loading payload and included sections")
            payload_path = payload_file.resolve()
            payload = load_triggering_payload_file(payload_path)
            if "io" not in payload and "I/O" in payload:
                payload["io"] = payload.pop("I/O")
            with change_working_dir(working_dir if working_dir is not None else payload_path.parent):
                _validate_payload_workflow(payload, check_input_paths=level == "preflight")
        except Exception as exc:
            # Plugin imports and validation hooks can raise plugin-specific errors.
            # Convert failures at the CLI boundary without catching interrupts.
            raise click.ClickException(str(exc)) from exc
        click.echo(f"Payload {level} validation passed.")
        return
    try:
        _validate_payload_structure_file(payload_file)
    except (OSError, UnicodeError, yaml.YAMLError, TriggeringConfigurationError, TypeError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc

    click.echo("Payload structure is valid.")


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
        raise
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
