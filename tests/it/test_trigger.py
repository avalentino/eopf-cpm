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
import datetime
import logging
import re
import traceback
from contextlib import nullcontext
from typing import Optional
from unittest import mock
from pprint import pprint

import pytest
import yaml
from click.testing import CliRunner
from fastapi.testclient import TestClient

from eopf.common.file_utils import AnyPath, load_yaml_file
from eopf.common.env_utils import resolve_env_vars
from eopf.common.temp_utils import EOTemporaryFolder
from eopf.exceptions import TriggeringConfigurationError
from eopf.exceptions.errors import TriggerInvalidWorkflow
from eopf.store.reader_registry import EOReaderRegistry
from eopf.store.writer_registry import EOWriterRegistry
from eopf.store.reader_dispatcher import open_datatree
from eopf.triggering.general_utils import resolve_storage_options
from eopf.triggering.runner import EORunner
from eopf.triggering.parsers import load_section, WorkflowSectionRaw, BreakPointSectionRaw, BreakPointSectionRaw,ConfigFilesSection, DotEnvSection, SecretSection, EOIOSectionRaw
from tests.ut.conftest import TRIGGER_YAML_TEMPLATE, setup_triggering, EMBEDED_TEST_DATA_FOLDER_UNIT, TRIGGER_YAML_FILE_FILLED, FOLDER_WITH_LOGGING_CONFIGS, FOLDER_WITH_CONFIGS, S2_MSIL2A_unit, TRIGGER_YAML_REGEX_FILE_FILLED
from tests.ut.triggering.test_triggering import run_runner_data, run_runner
from tests.ut.store.fake_reader import register_fake_reader

@pytest.mark.need_files
@pytest.mark.integration
# keep this
@pytest.mark.parametrize("trigger_class", [EORunner])
@pytest.mark.parametrize(
    "payload",
    [
        {
            "workflow": [
                {
                    "module": "tests.ut.computing.test_dummy",
                    "processing_unit": "TestDummyProcessor",
                    "parameters": {"key": "value"},
                    "name": "unit_1",
                },
            ],
            "io": {
                "input_products": [
                    {
                        "id": "OLCI",
                        "path": "product_path.SAFE",
                        "engine": "safe",
                        "store_params": {},
                    },
                ],
                "output_products": [
                    {
                        "id": "output",
                        "path": "output.zarr",
                        "engine": "cpm_zarr",
                        "store_params": {},
                    },
                ],
            },
        },
        {
            "workflow": [
                {
                    "module": "tests.ut.computing.test_dummy",
                    "processing_unit": "TestDummyProcessor",
                    "parameters": {"key": "value"},
                    "name": "unit_1",
                },
            ],
            "io": {
                "input_products": [
                    {
                        "id": "OLCI",
                        "path": ".product_path.SAFE",
                        "engine": "safe",
                        "store_params": {},
                    },
                ],
                "output_products": [
                    {
                        "id": "output",
                        "path": "output.zarr",
                        "engine": "cpm_zarr",
                        "store_params": {},
                    },
                ],
            },
            "logging": ["$EOPF_ROOT/logging/conf/default.json"],
        },
        {
            "workflow": [
                {
                    "module": "tests.ut.computing.test_dummy",
                    "processing_unit": "TestDummyProcessor",
                    "parameters": {"key": "value"},
                    "name": "unit_1",
                    "inputs": {"in1": "OLCI"},
                },
                {
                    "module": "tests.ut.computing.test_dummy",
                    "processing_unit": "TestDummyProcessor",
                    "parameters": {"key": "value"},
                    "inputs": {"in1": "unit_1"},
                    "name": "unit_2",
                },
            ],
            "io": {
                "input_products": [
                    {
                        "id": "OLCI",
                        "path": ".product_path.SAFE",
                        "engine": "safe",
                        "store_params": {},
                    },
                ],
                "output_products": [
                    {"id": "output", "path": "output.zarr", "engine": "cpm_zarr"},
                ],
            },
        },
    ],
)
def test_extract_payload(trigger_class, payload, monkeypatch):
    monkeypatch.setenv("EOPF_ROOT", "eopf")
    parsers_results = trigger_class().extract_from_payload_and_init_conf_logging(
        payload,
    )
    if isinstance(payload["workflow"], list):
        units_classes, parameters = zip(
            *[(unit["processing_unit"], unit.get("parameters", {})) for unit in payload["workflow"]],
        )
        assert all(
            (unit.processing_unit.__class__.__name__ in units_classes and unit.parameters in parameters)
            for unit in parsers_results.processing_workflow.plan.workflow
        )
    else:
        assert parsers_results.processing_workflow.plan.workflow[0].processing_unit.__class__.__name__ == payload[
            "workflow"
        ].get(
            "processing_unit",
        )
        assert parsers_results.processing_workflow.plan.workflow[0].parameters == payload["workflow"].get(
            "parameters",
            {},
        )
    inputs_products_data = payload["io"].get("input_products")
    inputs_products = parsers_results.io_config.input_products
    for input_product_data in inputs_products_data:
        product = inputs_products[input_product_data["id"]]
        engine = product.engine
        assert EOReaderRegistry.contains(engine)
        assert (
            AnyPath.cast(product.path).make_absolute() == AnyPath.cast(input_product_data.get("path")).make_absolute()
        )
        assert product.reader_params == resolve_storage_options(
            input_product_data.get("store_params", {}),
            input_product_data.get("path"),
        )

    output_product_data = payload["io"].get("output_products")

    print(parsers_results.io_config.output_products)

    print(output_product_data[0].get("engine"))
    print(EOReaderRegistry.available())
    assert EOReaderRegistry.contains(output_product_data[0].get("engine"))

    assert parsers_results.io_config.output_products[output_product_data[0]["id"]].writer_params == resolve_storage_options(
        payload["io"]
        .get("output_products", {})[0]
        .get(
            "store_params",
            {},
        ),
        output_product_data[0].get("path"),
    )

    assert parsers_results.context_managers == []

#keep this
@pytest.mark.integration
@pytest.mark.parametrize("trigger_class", [EORunner])
@pytest.mark.parametrize(
    "payload, exception, cause",
    [
        (
            {
                "workflow": [
                    {
                        "module": "tests.ut.computing.test_dummy",
                        "processing_unit": "",
                        "name": "truc",
                    },
                ],
                "io": {
                    "input_products": [
                        {
                            "id": "OLCI",
                            "path": ".product_path.SAFE",
                            "engine": "safe",
                        },
                    ],
                    "output_products": [
                        {"id": "output", "path": "output.zarr", "engine": "cpm_zarr"},
                    ],
                },
            },
            TriggeringConfigurationError,
            ".*Class  not found in module tests.ut.computing.test_dummy.*",
        ),
        (
            {
                "workflow": [
                    {
                        "module": "",
                        "processing_unit": "TestDummyProcessor",
                        "name": "truc",
                    },
                ],
                "io": {
                    "input_products": [
                        {
                            "id": "OLCI",
                            "path": ".product_path.SAFE",
                            "engine": "safe",
                        },
                    ],
                    "output_products": [
                        {"id": "output", "path": "output.zarr", "engine": "cpm_zarr"},
                    ],
                },
            },
            TriggeringConfigurationError,
            "Error while importing module  : <class 'ValueError'> Empty module name",
        ),
        (
            {
                "workflow": [
                    {
                        "module": "aaaa",
                        "processing_unit": "TestDummyProcessor",
                        "name": "truc",
                    },
                ],
                "io": {
                    "input_products": [
                        {
                            "id": "OLCI",
                            "path": ".product_path.SAFE",
                            "engine": "safe",
                        },
                    ],
                    "output_products": [
                        {"id": "output", "path": "output.zarr", "engine": "cpm_zarr"},
                    ],
                },
            },
            TriggeringConfigurationError,
            ".*Error while importing module aaaa.*",
        ),
        (
            {
                "workflow": [
                    {
                        "module": "tests.ut.computing.test_dummy",
                        "processing_unit": "TestDummyProcessor",
                        "parameters": {"key": "value"},
                    },
                ],
                "io": {
                    "modification_mode": "invalide_mode",
                    "input_products": [
                        {
                            "id": "OLCI",
                            "path": ".product_path.SAFE",
                            "engine": "safe",
                        },
                    ],
                    "output_products": [
                        {"id": "output", "path": "output.zarr", "engine": "cpm_zarr"},
                    ],
                },
            },
            TriggeringConfigurationError,
            ".*missing value for field .*",
        ),
        pytest.param(
            {
                "workflow": [
                    {
                        "name": "truc",
                        "module": "tests.ut.computing.test_abstract",
                        "processing_unit": "TestAbstractProcessor",
                        "parameters": {"key": "value"},
                    },
                ],
                "io": {
                    "input_products": [
                        {
                            "id": "OLCI",
                            "path": ".product_path.SAFE",
                            "engine": "safe",
                        },
                    ],
                    "output_products": [
                        {"id": "output", "path": "output.zarr", "engine": "cpm_zarr"},
                    ],
                },
            },
            TriggerInvalidWorkflow,
            ".*Missing input for unit tests.ut.computing.test_abstract.TestAbstractProcesso.*",
            marks=pytest.mark.dask_only,
        ),
    ],
)
def test_failed_extract_payload(trigger_class, payload, exception, cause):
    patch_context = nullcontext()
    if any(unit.get("module") == "tests.ut.computing.test_abstract" for unit in payload["workflow"]):
        patch_context = mock.patch(
            "tests.ut.computing.test_abstract.TestAbstractProcessor.get_mandatory_input_list",
            return_value=["in1"],
        )

    with patch_context:
        with pytest.raises(exception) as r:
            trigger_class().extract_from_payload_and_init_conf_logging(payload)

        assert re.match(cause, str(r.value)) is not None


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.dask_only
def test_extract_payload_template(TRIGGER_YAML_TEMPLATE, TEST_DATA_FAKE_SECRET, monkeypatch):
    from eopf.dask_utils.dask_context_manager import DaskContext

    monkeypatch.setenv("S3_OUTPUT_TEST_DATA_PATH", "...")
    monkeypatch.setenv("SECRET_PASS", "...")
    payload = load_yaml_file(TRIGGER_YAML_TEMPLATE)
    parser_results = EORunner().extract_from_payload_and_init_conf_logging(
        payload,
    )
    payload = resolve_env_vars(payload)
    if isinstance(payload["workflow"], list):
        units_classes, parameters = zip(
            *[
                (
                    resolve_env_vars(unit["processing_unit"]),
                    resolve_env_vars(unit.get("parameters", {})),
                )
                for unit in payload["workflow"]
            ],
        )
        print(units_classes)
        print(parameters)
        assert all(
            (unit.processing_unit.__class__.__name__ in units_classes)
            for unit in parser_results.processing_workflow.plan.workflow
        )

        for unit in parser_results.processing_workflow.plan.workflow:
            for unit_payload in payload["workflow"]:
                if unit_payload["name"] == unit.identifier:
                    print(unit_payload["parameters"])
                    print(unit.parameters)
                    assert all(
                        key in unit.parameters and unit.parameters[key] == value
                        for key, value in unit_payload["parameters"].items()
                    )

    else:
        assert parser_results.processing_workflow.plan.workflow[0].processing_unit.__class__.__name__ == payload[
            "workflow"
        ].get(
            "processing_unit",
        )
        assert parser_results.processing_workflow.plan.workflow[0].parameters == payload["workflow"].get(
            "parameters",
            {},
        )

    inputs_products_data = payload["io"].get("input_products")
    inputs_products = parser_results.io_config.input_products
    for input_product_data in inputs_products_data:
        product = inputs_products[input_product_data["id"]]
        if product.engine is not None:
            assert EOReaderRegistry.contains(product.engine)

        assert product.path == input_product_data.get("path")
        assert product.reader_params == resolve_storage_options(
            input_product_data.get("reader_params", {}),
            input_product_data.get("path"),
        )

    output_product_data = payload["io"].get("output_products")

    print(parser_results.io_config.output_products)

    assert EOWriterRegistry.contains(output_product_data[0].get("engine"))
    assert parser_results.io_config.output_products[
        output_product_data[0]["id"]
    ].writer_params == resolve_storage_options(
        payload["io"]
        .get("output_products", {})[0]
        .get(
            "writer_params",
            {},
        ),
        output_product_data[0].get("path"),
    )

    # external import test
    empty_stores = EOReaderRegistry.get_by_name("fakereader")
    print(empty_stores)

    assert len(parser_results.context_managers) == 1
    assert isinstance(parser_results.context_managers[0], DaskContext)


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.dask_only
def test_trigger_regex(TRIGGER_YAML_REGEX_FILE_FILLED):
    data = run_runner(TRIGGER_YAML_REGEX_FILE_FILLED)

    output_breakpoing = AnyPath.cast(data["breakpoints"]["folder"])
    assert output_breakpoing.exists()
    breakpoints_folder = output_breakpoing.ls()
    assert len(breakpoints_folder) != 0
    for brpf in breakpoints_folder:
        prod_brkp = brpf.ls()
        assert len(prod_brkp) != 0
        for pf in prod_brkp:
            loaded_prod = open_datatree(filename_or_obj=pf.get_url_and_params()[0])
            assert "measurements" in loaded_prod
            pf.rm(recursive=True)
    EOTemporaryFolder.clear(gc_collect=True)


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.dask_only
def test_trigger_temporary(TRIGGER_YAML_FILE_FILLED):
    EOTemporaryFolder.clear(gc_collect=True)
    with open(TRIGGER_YAML_FILE_FILLED) as f:
        data = yaml.safe_load(f)
    data["general_configuration"]["triggering__create_temporary"] = "true"
    data = run_runner_data(data)
    # Temporary should be cleared at the end
    assert EOTemporaryFolder not in EOTemporaryFolder._instances


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.dask_only
def test_extract_payload_template(TRIGGER_YAML_TEMPLATE, TEST_DATA_FAKE_SECRET, monkeypatch, register_fake_reader):
    from eopf.dask_utils.dask_context_manager import DaskContext

    monkeypatch.setenv("S3_OUTPUT_TEST_DATA_PATH", "...")
    monkeypatch.setenv("SECRET_PASS", "...")
    payload = load_yaml_file(TRIGGER_YAML_TEMPLATE)
    parser_results = EORunner().extract_from_payload_and_init_conf_logging(
        payload,
    )
    payload = resolve_env_vars(payload)
    if isinstance(payload["workflow"], list):
        units_classes, parameters = zip(
            *[
                (
                    resolve_env_vars(unit["processing_unit"]),
                    resolve_env_vars(unit.get("parameters", {})),
                )
                for unit in payload["workflow"]
            ],
        )
        print(units_classes)
        print(parameters)
        assert all(
            (unit.processing_unit.__class__.__name__ in units_classes)
            for unit in parser_results.processing_workflow.plan.workflow
        )

        for unit in parser_results.processing_workflow.plan.workflow:
            for unit_payload in payload["workflow"]:
                if unit_payload["name"] == unit.identifier:
                    print(unit_payload["parameters"])
                    print(unit.parameters)
                    assert all(
                        key in unit.parameters and unit.parameters[key] == value
                        for key, value in unit_payload["parameters"].items()
                    )

    else:
        assert parser_results.processing_workflow.plan.workflow[0].processing_unit.__class__.__name__ == payload[
            "workflow"
        ].get(
            "processing_unit",
        )
        assert parser_results.processing_workflow.plan.workflow[0].parameters == payload["workflow"].get(
            "parameters",
            {},
        )

    inputs_products_data = payload["io"].get("input_products")
    inputs_products = parser_results.io_config.input_products
    for input_product_data in inputs_products_data:
        product = inputs_products[input_product_data["id"]]
        if product.engine is not None:
            assert EOReaderRegistry.contains(product.engine)

        assert product.path == input_product_data.get("path")
        assert product.reader_params == resolve_storage_options(
            input_product_data.get("reader_params", {}),
            input_product_data.get("path"),
        )

    output_product_data = payload["io"].get("output_products")

    print(parser_results.io_config.output_products)

    assert EOWriterRegistry.contains(output_product_data[0].get("engine"))
    assert parser_results.io_config.output_products[
        output_product_data[0]["id"]
    ].writer_params == resolve_storage_options(
        payload["io"]
        .get("output_products", {})[0]
        .get(
            "writer_params",
            {},
        ),
        output_product_data[0].get("path"),
    )

    # external import test
    empty_stores = EOReaderRegistry.get_by_name("fakereader")
    print(empty_stores)

    assert len(parser_results.context_managers) == 1
    assert isinstance(parser_results.context_managers[0], DaskContext)


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.dask_only
def test_new_parser(TRIGGER_YAML_TEMPLATE, TEST_DATA_FAKE_SECRET, monkeypatch):

    monkeypatch.setenv("S3_OUTPUT_TEST_DATA_PATH", "...")
    monkeypatch.setenv("SECRET_PASS", "...")
    payload = load_yaml_file(TRIGGER_YAML_TEMPLATE)
    if "I/O" in payload:
        warn("Use io instead of I/O", DeprecationWarning)
        payload["io"] = payload.pop("I/O")
    pprint(payload)
    parser_results: ParsersResults = EORunner().extract_from_payload_and_init_conf_logging(
        payload,
    )
    assert parser_results is not None
    payload = resolve_env_vars(payload)
    workflow_units = load_section(payload, WorkflowSectionRaw)
    assert workflow_units is not None
    breakpoints = load_section(payload, BreakPointSectionRaw)
    assert breakpoints is not None
    config_files = load_section(payload, ConfigFilesSection)
    assert config_files is not None
    env_vars = load_section(payload, DotEnvSection)
    assert env_vars is not None
    secrets = load_section(payload, SecretSection)
    assert secrets is not None
    io = load_section(payload, EOIOSectionRaw).io
    assert io is not None
