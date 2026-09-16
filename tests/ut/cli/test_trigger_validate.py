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
"""Unit tests for triggering payload validation levels."""

import logging
import os
import sys
import uuid
from collections.abc import Iterator
from contextlib import ExitStack
from pathlib import Path
from textwrap import dedent
from unittest.mock import Mock, patch

import pytest
import yaml
from click.testing import CliRunner, Result

from eopf.cli.cli_triggering_triggers import trigger_cli


@pytest.fixture(autouse=True)
def restore_console_logging(setup_log_and_conf_unit: None) -> Iterator[None]:
    """Isolate CLI logging from the shared fixture and restore it afterwards."""
    eopf_logger = logging.getLogger("eopf")
    states = [
        (logger, list(logger.handlers), logger.level, logger.propagate)
        for logger in (logging.getLogger(), eopf_logger)
    ]
    # The shared fixture installs an EOPF DEBUG handler and level. A standalone
    # CLI inherits the root level instead; basicConfig only resets root handlers.
    eopf_logger.handlers.clear()
    eopf_logger.setLevel(logging.NOTSET)
    eopf_logger.propagate = True
    try:
        yield
    finally:
        for logger, handlers, level, propagate in states:
            for handler in list(logger.handlers):
                if handler not in handlers:
                    logger.removeHandler(handler)
                    handler.close()
            for handler in handlers:
                if handler not in logger.handlers:
                    logger.addHandler(handler)
            logger.setLevel(level)
            logger.propagate = propagate


def _validate(tmp_path: Path, source: str, *options: str) -> Result:
    payload_file = tmp_path / "payload.yaml"
    payload_file.write_text(dedent(source), encoding="utf-8")
    return CliRunner().invoke(trigger_cli, ["validate", str(payload_file), *options])


@pytest.mark.unit
@pytest.mark.parametrize("source", ["io: {}", "io: {}\nunknown_field: true", "I/O: {}"])
def test_validate_payload_structure(tmp_path: Path, source: str) -> None:
    result = _validate(tmp_path, source)

    assert result.exit_code == 0, result.output
    assert result.stdout == "Payload structure is valid.\n"


@pytest.mark.unit
@pytest.mark.parametrize(
    ("source", "error"),
    [
        ("io: [", "expected"),
        ("", "YAML mapping"),
        ("[]", "YAML mapping"),
        ("text", "YAML mapping"),
        ("{}", "io"),
        ("io: []", "io"),
        ("io: {}\nworkflow: 42", "workflow"),
        ("io: {}\nworkflow: [{}]", "name"),
        ("io: {}\nworkflow: [{name: 42, module: missing, processing_unit: Missing}]", "name"),
        ("io: {}\ncontext_managers: [{module: missing}]", "context_manager"),
        ("io: {input_products: [{id: input}]}", "path"),
        ("io: {}\nworkflow_callbacks: [{module: missing}]", "function"),
        ("io: {}\nconfig: [42]", "Error"),
        ("io: {}\nunknown: !Unsupported {}", "constructor"),
    ],
)
def test_validate_payload_errors(tmp_path: Path, source: str, error: str) -> None:
    result = _validate(tmp_path, source)

    assert result.exit_code == 1
    assert error in result.stderr
    assert "Traceback" not in result.output


@pytest.mark.unit
def test_validate_skips_runtime_and_workflow_semantics(tmp_path: Path) -> None:
    with patch("eopf.cli.cli_triggering_triggers.EORunner") as runner:
        result = _validate(
            tmp_path,
            """
            io:
              input_products:
                - id: input
                  path: /nonexistent/input.zarr
                  engine: unavailable_reader
              output_products:
                - id: output
                  path: /nonexistent/output.zarr
                  engine: unavailable_writer
            config: [/nonexistent/config.yaml]
            dotenv: [/nonexistent/.env]
            secret: [/nonexistent/secrets.yaml]
            logging: [/nonexistent/logging.yaml]
            external_modules:
              - name: unavailable_external_module
            context_managers:
              - module: unavailable_context_module
                context_manager: MissingContext
            workflow:
              - name: first
                module: unavailable_processor_module
                processing_unit: MissingUnit
                inputs: {source: second.output}
              - name: second
                module: unavailable_processor_module
                processing_unit: MissingUnit
                inputs: {source: first.output}
            """,
        )

    assert result.exit_code == 0, result.output
    runner.assert_not_called()


@pytest.mark.unit
@pytest.mark.parametrize("io_section", ["io", "I/O"])
def test_validate_does_not_load_section_references(tmp_path: Path, io_section: str) -> None:
    result = _validate(
        tmp_path,
        f"""
        {io_section}: /nonexistent/io.yaml
        workflow: /nonexistent/workflow.yaml
        breakpoints: /nonexistent/breakpoints.yaml
        context_managers: /nonexistent/contexts.yaml
        workflow_callbacks: /nonexistent/callbacks.yaml
        """,
    )

    assert result.exit_code == 0, result.output


@pytest.mark.unit
@pytest.mark.parametrize("tag", ["!ZarrCompressor", "!BasicAuth", "!AioHttpBasicAuth", "!aiohttp.BasicAuth"])
def test_validate_tags_leave_environment_unresolved(tmp_path: Path, tag: str) -> None:
    with patch("eopf.common.yaml_codecs.resolve_env_vars", side_effect=AssertionError("Environment resolved")):
        result = _validate(
            tmp_path,
            f"""
            io:
              input_products:
                - id: input
                  path: '${{UNDEFINED_PAYLOAD_ROOT}}/input.zarr'
                  reader_params:
                    value: {tag}
                      login: '${{UNDEFINED_PAYLOAD_USER}}'
                      password: '${{UNDEFINED_PAYLOAD_PASSWORD}}'
                      encoding: '${{UNDEFINED_PAYLOAD_ENCODING}}'
            """,
        )

    assert result.exit_code == 0, result.output


@pytest.mark.unit
def test_validate_unreadable_payload(tmp_path: Path) -> None:
    result = CliRunner().invoke(trigger_cli, ["validate", str(tmp_path / "missing.yaml")])

    assert result.exit_code == 1
    assert "missing.yaml" in result.stderr


@pytest.mark.unit
@pytest.mark.parametrize(("args", "exit_code"), [([], 2), (["--help"], 0)])
def test_validate_shows_help(args: list[str], exit_code: int) -> None:
    result = CliRunner().invoke(trigger_cli, ["validate", *args])

    assert result.exit_code == exit_code
    assert "--level" in result.output
    assert "--working-dir" in result.output
    assert "--help" in result.output
    assert "Missing argument" not in result.output
    assert "Validating payload at" not in result.output


class _ValidationUnit:
    """Minimal processor declaration for real workflow planning tests."""

    PROCESSOR_VERSION = "1.0.0"

    def __init__(self, name: str) -> None:
        self.identifier = name

    @staticmethod
    def get_default_mode() -> str:
        return "default"

    @staticmethod
    def get_mandatory_input_list(**parameters: object) -> list[str]:
        return ["source"] if parameters.get("needs_input") else []

    @staticmethod
    def get_mandatory_adf_list(**parameters: object) -> list[str]:
        return ["aux"] if parameters.get("needs_adf") else []

    @staticmethod
    def processor_contract() -> None:
        return None


def _workflow_source(extra: str = "") -> str:
    return (
        "general_configuration: {triggering__load_default_configuration: false}\n"
        "io: {}\n"
        f"workflow: [{{name: first, module: {__name__}, processing_unit: _ValidationUnit}}]\n"
        + extra
    )


def _s3_payload(tmp_path: Path, credentials: dict, *, binding: bool = False) -> dict:
    secrets = {"storage": credentials}
    if binding:
        secrets["secret_bindings"] = {"s3://bucket/": "storage"}
    (tmp_path / "secrets.yaml").write_text(yaml.safe_dump(secrets), encoding="utf-8")
    payload = yaml.safe_load(_workflow_source())
    payload["secret"] = ["secrets.yaml"]
    params = {} if binding else {"secret_alias": "storage"}  # pragma: allowlist secret - provider alias
    payload["io"] = {
        "input_products": [
            {
                "id": "source",
                "path": "s3://bucket/input.zarr",
                "engine": "cpm_zarr",
                "reader_params": dict(params),
            },
        ],
        "adfs": [{"id": "aux", "path": "s3://bucket/aux.json", "adf_params": dict(params)}],
        "output_products": [
            {
                "id": "destination",
                "path": "s3://bucket/new/output",
                "type": "folder",
                "engine": "cpm_zarr",
                "writer_params": dict(params),
            },
        ],
    }
    payload["workflow"][0].update(
        inputs={"source": "source"},
        adfs={"aux": "aux"},
        outputs={"result": "destination"},
        parameters={"needs_input": True, "needs_adf": True},
    )
    return payload


@pytest.fixture
def s3_validation_fs():
    credentials = {
        "key": "test-key",
        "secret": "test-secret",  # pragma: allowlist secret - fake credential for mocked S3
        "client_kwargs": {"endpoint_url": "https://s3.invalid", "region_name": "test-region"},
    }
    fs = Mock(spec=["exists", "isdir", "ls", "find", "split_path", "call_s3", "sep", "root_marker", "protocol"])
    fs.protocol = "s3"
    fs.sep = "/"
    fs.root_marker = ""
    fs.exists.return_value = True
    fs.isdir.return_value = True
    fs.ls.return_value = ["bucket/input.zarr"]
    fs.find.return_value = ["bucket/input.zarr"]
    fs.split_path.side_effect = lambda path: (*path.split("/", 1), None)
    fs.call_s3.return_value = {"KeyCount": 0}
    with patch("eopf.common.file_utils.s3fs.S3FileSystem", return_value=fs) as factory:
        yield credentials, fs, factory


@pytest.mark.unit
@pytest.mark.parametrize("binding", [False, True])
def test_preflight_s3_secrets_and_empty_output_prefix(tmp_path, s3_validation_fs, binding):
    credentials, fs, factory = s3_validation_fs
    payload = _s3_payload(tmp_path, credentials, binding=binding)
    with patch(
        "eopf.triggering.workflow_input.WorkflowInputManager.open_product", side_effect=AssertionError("Opened"),
    ):
        result = _validate(tmp_path, yaml.safe_dump(payload), "--level", "preflight")
    assert result.exit_code == 0, result.output
    assert factory.call_count >= 3
    for call in factory.call_args_list:
        assert call.kwargs == {**credentials, "skip_instance_cache": True}
    fs.exists.assert_any_call("bucket/input.zarr")
    fs.exists.assert_any_call("bucket/aux.json")
    fs.call_s3.assert_called_once_with("list_objects_v2", Bucket="bucket", Prefix="new/output/", MaxKeys=1)
    assert "test-secret" not in result.output


@pytest.mark.unit
@pytest.mark.parametrize("kind", ["input_products", "adfs"])
@pytest.mark.parametrize("required", [True, False])
@pytest.mark.parametrize("denied", [False, True])
def test_preflight_s3_unavailable_references(tmp_path, s3_validation_fs, kind, required, denied):
    credentials, fs, _ = s3_validation_fs
    payload = _s3_payload(tmp_path, credentials)
    reference = "bucket/input.zarr" if kind == "input_products" else "bucket/aux.json"

    def exists(path):
        if path == reference and denied:
            raise PermissionError("test-secret")
        return path != reference

    fs.exists.side_effect = exists
    if not required:
        unit = payload["workflow"][0]
        unit["inputs" if kind == "input_products" else "adfs"] = {}
        unit["parameters"]["needs_input" if kind == "input_products" else "needs_adf"] = False
    result = _validate(tmp_path, yaml.safe_dump(payload), "--level", "preflight")
    assert result.exit_code == (1 if required else 0), result.output
    assert ("path is not available" if required else "Optional") in result.stderr
    assert "test-secret" not in result.output


@pytest.mark.unit
@pytest.mark.parametrize("path_type,multiplicity", [("folder", 1), ("regex", 1), ("regex", 2)])
def test_preflight_s3_expansion(tmp_path, s3_validation_fs, path_type, multiplicity):
    credentials, fs, _ = s3_validation_fs
    payload = _s3_payload(tmp_path, credentials)
    payload["io"]["input_products"][0].update(
        path="s3://bucket",
        type=path_type,
        regex=r".*input\.zarr$",
        multiplicity=multiplicity,
    )
    result = _validate(tmp_path, yaml.safe_dump(payload), "--level", "preflight")
    assert result.exit_code == (1 if multiplicity == 2 else 0), result.output
    assert fs.find.called if path_type == "regex" else fs.ls.called


@pytest.mark.unit
@pytest.mark.parametrize("failure", [None, FileNotFoundError, PermissionError, ConnectionError])
def test_preflight_s3_output_reachability(tmp_path, s3_validation_fs, failure):
    credentials, fs, _ = s3_validation_fs
    payload = _s3_payload(tmp_path, credentials)
    fs.call_s3.return_value = {"KeyCount": 1, "Contents": [{"Key": "new/output/existing"}]}
    if failure:
        fs.call_s3.side_effect = failure("test-secret")
    result = _validate(tmp_path, yaml.safe_dump(payload), "--level", "preflight")
    assert result.exit_code == (1 if failure else 0), result.output
    if failure:
        assert "Output destination destination s3://bucket/new/output is not accessible" in result.stderr
        assert failure.__name__ in result.stderr
    assert "test-secret" not in result.output


@pytest.mark.unit
@pytest.mark.parametrize("level", ["structure", "workflow"])
def test_non_preflight_does_not_contact_s3(tmp_path, s3_validation_fs, level):
    credentials, fs, factory = s3_validation_fs
    payload = _s3_payload(tmp_path, credentials)
    result = _validate(tmp_path, yaml.safe_dump(payload), "--level", level)
    assert result.exit_code == 0, result.output
    factory.assert_not_called()
    assert not fs.mock_calls


@pytest.mark.unit
@pytest.mark.parametrize("case", ["file", "folder", "zarr", "missing", "blocked", "denied", "dangling"])
def test_preflight_local_outputs(tmp_path, case):
    target = tmp_path / "output.zarr"
    folder = case == "folder"
    if case in {"folder", "zarr"}:
        target.mkdir()
    elif case in {"file", "blocked"}:
        target.touch()
    elif case == "dangling":
        target.symlink_to(tmp_path / "missing-target")
    if case in {"missing", "blocked"}:
        target = target / "nested" / "result.zarr"
    payload = yaml.safe_load(_workflow_source())
    payload["io"] = {
        "output_products": [
            {
                "id": "destination",
                "path": str(target),
                "type": "folder" if folder else "file",
                "engine": "cpm_zarr",
            },
        ],
    }
    before = sorted(tmp_path.rglob("*"))
    with ExitStack() as stack:
        if case == "denied":
            stack.enter_context(
                patch(
                    "eopf.cli.cli_triggering_triggers.os.access",
                    side_effect=lambda path, mode: not mode & os.W_OK,
                ),
            )
        result = _validate(tmp_path, yaml.safe_dump(payload), "--level", "preflight")
    assert result.exit_code == (1 if case in {"blocked", "denied", "dangling"} else 0), result.output
    assert sorted(path for path in tmp_path.rglob("*") if path.name != "payload.yaml") == before


@pytest.mark.real_s3
@pytest.mark.parametrize("missing", [None, "input_products", "adfs"], ids=["valid", "missing-input", "missing-adf"])
def test_preflight_real_s3_inputs_adfs_and_output(tmp_path, s3_test_data, s3_config_real, s3_output_config_real, missing):
    protocol, input_root = s3_test_data
    output_root = os.environ.get("S3_OUTPUT_TEST_DATA_FOLDER", "")
    assert protocol == "s3" and output_root.startswith("s3://"), "Configure S3 input and output test roots"
    payload = _s3_payload(tmp_path, s3_config_real)
    secrets = {"storage": s3_config_real, "output": s3_output_config_real}
    (tmp_path / "secrets.yaml").write_text(yaml.safe_dump(secrets), encoding="utf-8")
    input_path = f"s3://{input_root.rstrip('/')}/olci_zarr_test.zarr"
    payload["io"]["input_products"][0]["path"] = input_path
    payload["io"]["adfs"][0]["path"] = input_path
    if missing is not None:
        payload["io"][missing][0]["path"] = f"s3://{input_root.rstrip('/')}/missing-{uuid.uuid4().hex}.zarr"
    output = payload["io"]["output_products"][0]
    output["path"] = f"{output_root.rstrip('/')}/unit_test_output/preflight-{uuid.uuid4().hex}"
    output["writer_params"] = {"secret_alias": "output"}  # pragma: allowlist secret - provider alias
    print(payload)
    result = _validate(tmp_path, yaml.safe_dump(payload), "--level", "preflight")
    assert result.exit_code == (0 if missing is None else 1), result.output
    if missing is not None:
        reference = "source input" if missing == "input_products" else "aux adf"
        assert f"{reference} is requested" in result.stderr
        assert "path is not available" in result.stderr


@pytest.mark.unit
def test_explicit_structure_matches_default(tmp_path: Path) -> None:
    source = _workflow_source()
    default = _validate(tmp_path, source)
    explicit = _validate(tmp_path, source, "--level", "structure")

    assert default.exit_code == explicit.exit_code == 0
    assert default.stdout == explicit.stdout


@pytest.mark.unit
@pytest.mark.parametrize("level", ["workflow", "preflight"])
def test_validation_levels_skip_runtime_setup(tmp_path: Path, level: str) -> None:
    source = _workflow_source(
        "logging: [/nonexistent/logging.yaml]\n"
        "breakpoints: {ids: [example], folder: /nonexistent/breakpoints}\n"
        "context_managers: [{module: missing_context, context_manager: Missing}]\n"
        "workflow_callbacks: [{module: missing_callback, function: missing}]\n",
    )
    excluded = [
        "eopf.triggering.runner.reset_logging",
        "eopf.triggering.runner.EORunner._setup_logging",
        "eopf.triggering.runner.EORunner._create_temporary",
        "eopf.triggering.runner.EORunner.activate_breakpoints",
        "eopf.triggering.runner.build_context_managers",
        "eopf.triggering.runner.build_workflow_callbacks",
        "eopf.triggering.runner.build_workflow",
        "eopf.triggering.runner.EORunner.run",
        "eopf.cli.cli_triggering_triggers.EORunner",
        "eopf.triggering.runner.EORunner",
    ]
    with ExitStack() as stack:
        forbidden = [stack.enter_context(patch(target, side_effect=AssertionError(target))) for target in excluded]
        result = _validate(tmp_path, source, "--level", level)

    assert result.exit_code == 0, result.output
    assert f"Payload {level} validation passed." in result.output
    for operation in forbidden:
        operation.assert_not_called()


@pytest.mark.unit
@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("module", "unavailable_validation_processor", "importing module"),
        ("processor_version", "9.0.0", "version mismatch"),
        ("inputs", {"source": "missing"}, "not available in I/O"),
        ("parameters", {"needs_input": True}, "Missing input"),
    ],
)
def test_workflow_validation_errors(tmp_path: Path, field: str, value: object, error: str) -> None:
    payload = yaml.safe_load(_workflow_source())
    payload["workflow"][0][field] = value
    if field == "inputs":
        payload["workflow"][0]["parameters"] = {"needs_input": True}
    result = _validate(tmp_path, yaml.safe_dump(payload), "--level", "workflow")

    assert result.exit_code == 1
    assert error in result.stderr


@pytest.mark.unit
def test_workflow_rejects_cycles(tmp_path: Path) -> None:
    payload = yaml.safe_load(_workflow_source())
    first = payload["workflow"][0]
    first.update(inputs={"source": "second.output"}, parameters={"needs_input": True})
    payload["workflow"].append({**first, "name": "second", "inputs": {"source": "first.output"}})
    result = _validate(tmp_path, yaml.safe_dump(payload), "--level", "workflow")

    assert result.exit_code == 1
    assert "cyclic" in result.stderr


@pytest.mark.unit
@pytest.mark.parametrize("kind", ["input_products", "adfs"])
@pytest.mark.parametrize("required", [True, False])
def test_preflight_checks_references(tmp_path: Path, kind: str, required: bool) -> None:
    payload = yaml.safe_load(_workflow_source())
    payload["io"] = {kind: [{"id": "source", "path": str(tmp_path / "missing.zarr")}]}
    if kind == "input_products":
        payload["io"][kind][0]["engine"] = "cpm_zarr"
    if required:
        unit = payload["workflow"][0]
        if kind == "input_products":
            unit.update(inputs={"source": "source"}, parameters={"needs_input": True})
        else:
            unit.update(adfs={"aux": "source"}, parameters={"needs_adf": True})
    source = yaml.safe_dump(payload)

    workflow = _validate(tmp_path, source, "--level", "workflow")
    preflight = _validate(tmp_path, source, "--level", "preflight")

    assert workflow.exit_code == 0, workflow.output
    assert preflight.exit_code == (1 if required else 0), preflight.output
    if required:
        assert "path is not available" in preflight.stderr
    else:
        assert "Optional" in preflight.stderr


@pytest.mark.unit
@pytest.mark.parametrize("explicit_working_dir", [False, True])
def test_workflow_loads_includes_and_configuration(
    tmp_path: Path, explicit_working_dir: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from eopf import EOConfiguration
    from eopf.config.secrets_manager import SecretsManager

    # Record the original environment even when the variable was initially absent.
    monkeypatch.setenv("PAYLOAD_VALIDATION_VERSION", "")
    monkeypatch.delenv("PAYLOAD_VALIDATION_VERSION")
    workdir = tmp_path / "work" if explicit_working_dir else tmp_path
    workdir.mkdir(exist_ok=True)
    (workdir / "values.env").write_text("PAYLOAD_VALIDATION_VERSION=1.0.0\n", encoding="utf-8")
    (workdir / "config.yaml").write_text("validation_test__value: from_file\n", encoding="utf-8")
    (workdir / "secrets.yaml").write_text("validation_test: {token: test-token}\n", encoding="utf-8")
    workflow = yaml.safe_load(_workflow_source())["workflow"]
    workflow[0]["processor_version"] = "${PAYLOAD_VALIDATION_VERSION}"
    (tmp_path / "workflow.yaml").write_text(yaml.safe_dump(workflow), encoding="utf-8")
    source = (
        "io: {}\nworkflow: workflow.yaml\ndotenv: [values.env]\nconfig: [config.yaml]\nsecret: [secrets.yaml]\n"
        "general_configuration: {triggering__load_default_configuration: false}\n"
    )
    before = Path.cwd()
    options = ["--level", "workflow"]
    if explicit_working_dir:
        options.extend(["--working-dir", str(workdir)])
    result = _validate(tmp_path, source, *options)

    assert result.exit_code == 0, result.output
    assert EOConfiguration().get("validation_test__value") == "from_file"
    assert SecretsManager().secrets("validation_test") == {"token": "test-token"}
    assert "test-token" not in result.output
    assert Path.cwd() == before

    workflow[0]["processor_version"] = "9.0.0"
    (tmp_path / "workflow.yaml").write_text(yaml.safe_dump(workflow), encoding="utf-8")
    failed = _validate(tmp_path, source, *options)
    assert failed.exit_code == 1
    assert "version mismatch" in failed.stderr
    assert Path.cwd() == before


@pytest.mark.unit
@pytest.mark.parametrize("options", [("--level", "invalid"), ("--working-dir", "/nonexistent")])
def test_validation_rejects_invalid_options(tmp_path: Path, options: tuple[str, ...]) -> None:
    result = _validate(tmp_path, "io: {}", *options)

    assert result.exit_code == 2


@pytest.mark.unit
def test_workflow_checks_mandatory_configuration(tmp_path: Path) -> None:
    with patch("eopf.config.config.EOConfiguration.get_missing_mandatory_parameters", return_value=["required__value"]):
        result = _validate(tmp_path, _workflow_source(), "--level", "workflow")

    assert result.exit_code == 1
    assert "Missing EOConfiguration params" in result.stderr


@pytest.mark.unit
@pytest.mark.parametrize("kind", ["input_products", "output_products"])
def test_workflow_rejects_unavailable_engines(tmp_path: Path, kind: str) -> None:
    payload = yaml.safe_load(_workflow_source())
    payload["io"] = {kind: [{"id": "product", "path": "product.zarr", "engine": "unavailable_validation_engine"}]}
    result = _validate(tmp_path, yaml.safe_dump(payload), "--level", "workflow")

    assert result.exit_code == 1
    assert "unavailable_validation_engine" in result.stderr


@pytest.mark.unit
@pytest.mark.parametrize("multiplicity", [1, 2])
def test_preflight_expansion_and_multiplicity_without_opening_products(tmp_path: Path, multiplicity: int) -> None:
    (tmp_path / "input.zarr").mkdir()
    payload = yaml.safe_load(_workflow_source())
    payload["workflow"][0].update(inputs={"source": "source"}, parameters={"needs_input": True})
    payload["io"] = {
        "input_products": [{
            "id": "source", "path": str(tmp_path), "type": "regex", "engine": "cpm_zarr",
            "regex": r".*input\.zarr$", "multiplicity": multiplicity,
        }],
    }
    with patch("eopf.triggering.workflow_input.WorkflowInputManager.open_product", side_effect=AssertionError("Opened")):
        result = _validate(tmp_path, yaml.safe_dump(payload), "--level", "preflight")

    assert result.exit_code == (0 if multiplicity == 1 else 1), result.output
    if multiplicity == 2:
        assert "path is not available" in result.stderr


@pytest.mark.unit
@pytest.mark.parametrize("level", ["structure", "workflow", "preflight"])
def test_validation_logs_stages(tmp_path: Path, level: str) -> None:
    with patch("eopf.cli.cli.EOConfiguration") as configuration:
        configuration.return_value.get.return_value = "INFO"
        result = _validate(tmp_path, _workflow_source(), "--level", level)

    assert result.exit_code == 0, result.output
    assert f"Validating payload at {level} level" in result.stderr
    if level == "structure":
        assert "Checking payload structure" in result.stderr
        assert "Preparing payload configuration" not in result.stderr
    else:
        assert "Loading payload and included sections" in result.stderr
        assert "Preparing payload configuration" in result.stderr
        assert "Checking resolved payload structure" in result.stderr
        assert "Checking processors, workflow dependencies, and I/O declarations" in result.stderr
    assert ("Checking input and ADF references" in result.stderr) == (level == "preflight")


@pytest.mark.unit
@pytest.mark.parametrize("log_level", ["INFO", "WARNING", "ERROR"])
def test_validation_console_log_level(tmp_path: Path, log_level: str) -> None:
    payload = yaml.safe_load(_workflow_source())
    payload["io"] = {"adfs": [{"id": "optional", "path": str(tmp_path / "missing.adf")}]}
    # Payload logging settings must not replace the console configuration.
    payload["general_configuration"]["logging__level"] = "DEBUG"
    with patch("eopf.cli.cli.EOConfiguration") as configuration:
        configuration.return_value.get.return_value = log_level
        result = _validate(tmp_path, yaml.safe_dump(payload), "--level", "preflight")

    assert result.exit_code == 0, result.output
    assert "Payload preflight validation passed." in result.stdout
    assert ("Validating payload at preflight level" in result.stderr) == (log_level == "INFO")
    assert ("Optional ADF optional is not available" in result.stderr) == (log_level != "ERROR")


@pytest.mark.unit
def test_validation_imports_modules_and_product_convention(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from eopf.product.product_convention_provider import get_product_convention, reset_product_convention

    module_name = "payload_validation_fixture_module"
    (tmp_path / f"{module_name}.py").write_text(
        f"from {__name__} import _ValidationUnit\n"
        "from eopf.product.product_stac_convention import StacProductConvention as ValidationConvention\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(sys, "path", list(sys.path))
    payload = yaml.safe_load(_workflow_source())
    payload["product_convention"] = {
        "module": module_name, "convention": "ValidationConvention", "folder": str(tmp_path),
    }
    payload["external_modules"] = [{"name": module_name, "folder": str(tmp_path)}]
    payload["workflow"][0]["module"] = module_name
    try:
        with patch("eopf.cli.cli_triggering_triggers.EORunner", side_effect=AssertionError("Runner called")):
            result = _validate(tmp_path, yaml.safe_dump(payload), "--level", "workflow")

        assert result.exit_code == 0, result.output
        assert get_product_convention() is sys.modules[module_name].ValidationConvention
    finally:
        sys.modules.pop(module_name, None)
        reset_product_convention()
