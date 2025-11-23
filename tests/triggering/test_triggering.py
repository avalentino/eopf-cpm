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
import json
import os
import traceback
from pprint import pprint
from unittest import mock
from warnings import warn

import pytest
import yaml
from click.testing import CliRunner

from eopf import EOZarrStore
from eopf.cli.cli_triggering_triggers import EOCLITriggeringTrigger
from eopf.common import file_utils
from eopf.common.env_utils import resolve_env_vars
from eopf.common.file_utils import AnyPath
from eopf.common.temp_utils import EOTemporaryFolder
from eopf.dask_utils import DaskContext
from eopf.store.store_factory import EOStoreFactory
from eopf.triggering import EORunner
from eopf.triggering.general_utils import parse_store_params
from eopf.triggering.parsers import (
    BreakPointSection,
    ConfigFilesSection,
    EnvVarsSection,
    EOIOSection,
    SecretSection,
    WorkflowSection,
    load_section,
)
from eopf.triggering.runner import ParsersResults
from tests.data_retrieval import (
    S3_OUTPUT_CONFIG_REAL,
    S3_OUTPUT_TEST_DATA_PATH,
    S3_OUTPUT_TEST_DATA_PROTOCOL,
)


@pytest.mark.unit
def test_extract_payload_template(TRIGGER_YAML_TEMPLATE, TEST_DATA_SECRET):
    payload = file_utils.load_yaml_file(TRIGGER_YAML_TEMPLATE)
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
            for unit in parser_results.processing_workflow._workflow
        )

        for unit in parser_results.processing_workflow._workflow:
            for unit_payload in payload["workflow"]:
                if unit_payload["name"] == unit.identifier:
                    print(unit_payload["parameters"])
                    print(unit.parameters)
                    assert all(
                        key in unit.parameters and unit.parameters[key] == value
                        for key, value in unit_payload["parameters"].items()
                    )

    else:
        assert parser_results.processing_workflow._workflow[0].processing_unit.__class__.__name__ == payload[
            "workflow"
        ].get(
            "processing_unit",
        )
        assert parser_results.processing_workflow._workflow[0].parameters == payload["workflow"].get("parameters", {})

    inputs_products_data = payload["io"].get("input_products")
    inputs_products = parser_results.io_config.input_products
    for product, input_product_data in zip(inputs_products, inputs_products_data):
        store_class = product.store_class
        assert store_class is EOStoreFactory.get_product_stores_available()[input_product_data.get("store_type")]

        assert AnyPath.cast(product.path).path == AnyPath.cast(input_product_data.get("path")).path
        assert product.store_params == parse_store_params(input_product_data.get("store_params", {}))

    output_product_data = payload["io"].get("output_products")

    print(parser_results.io_config.output_products)
    output_store_driver = parser_results.io_config.output_products[0].store_class

    assert (
        output_store_driver == EOStoreFactory.get_product_stores_available()[output_product_data[0].get("store_type")]
    )
    assert parser_results.io_config.output_products[0].store_params == parse_store_params(
        payload["io"]
        .get("output_products", {})[0]
        .get(
            "store_params",
            {},
        ),
    )

    # external import test
    empty_store = EOStoreFactory.get_product_store_by_format("empty")
    print(empty_store)
    assert empty_store is not None

    assert isinstance(parser_results.dask_context, DaskContext)


@pytest.mark.unit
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
            if EOZarrStore.guess_can_read(pf):
                with EOZarrStore(url=pf).open() as st:
                    loaded_prod = st.load("test")
                    assert "measurements" in loaded_prod
            pf.rm(recursive=True)


@pytest.mark.unit
def test_trigger_temporary(TRIGGER_YAML_FILE_FILLED):
    EOTemporaryFolder.clear(gc_collect=True)
    with open(TRIGGER_YAML_FILE_FILLED) as f:
        data = yaml.safe_load(f)
    data["general_configuration"]["triggering__create_temporary"] = "true"
    data = run_runner_data(data)
    # Temporary should be cleared at the end
    assert EOTemporaryFolder not in EOTemporaryFolder._instances


@pytest.mark.unit
@pytest.mark.real_s3
def test_trigger_temporary_shared_s3(OUTPUT_DIR, TRIGGER_YAML_FILE_FILLED):
    test_data_secret = {
        "test_data": S3_OUTPUT_CONFIG_REAL,
        "secret_bindings": {f"{S3_OUTPUT_TEST_DATA_PATH}": "test_data"},
    }
    with (AnyPath.cast(OUTPUT_DIR) / "test_data_secret.json").open("w") as f:
        json.dump(test_data_secret, f)

    with open(TRIGGER_YAML_FILE_FILLED) as f:
        data = yaml.safe_load(f)
    data["secret"] = [os.path.join(OUTPUT_DIR, "test_data_secret.json")]
    data["general_configuration"]["triggering__create_temporary"] = "true"
    data["general_configuration"]["triggering__temporary_shared"] = "true"
    # data["general_configuration"]["temporary__folder_s3_secret"] = "test_data"
    data["general_configuration"][
        "temporary__folder"
    ] = f"{S3_OUTPUT_TEST_DATA_PROTOCOL}://{S3_OUTPUT_TEST_DATA_PATH}/test_s3_temp_dir"

    data = run_runner_data(data)
    assert EOTemporaryFolder not in EOTemporaryFolder._instances


# @pytest.mark.unit
# @pytest.mark.real_s3
# @pytest.mark.only_ci
# def test_trigger_temporary_shared_s3_gateway(OUTPUT_DIR, TRIGGER_YAML_FILE_FILLED):
#     dask_gateway_address = os.getenv("DASK_GATEWAY__ADDRESS")
#     jupyterhub_api_token = os.getenv("JUPYTERHUB_API_TOKEN")
#     if dask_gateway_address is None or jupyterhub_api_token is None:
#         raise Exception("Missing DASK_GATEWAY__ADDRESS or JUPYTERHUB_API_TOKEN")
#     test_data_secret = {"test_data": S3_OUTPUT_CONFIG_REAL}
#     with (AnyPath.cast(OUTPUT_DIR) / "test_data_secret.json").open("w") as f:
#         json.dump(test_data_secret, f)
#     with open(TRIGGER_YAML_FILE_FILLED) as f:
#         data = yaml.safe_load(f)
#     data["secret"] = [os.path.join(OUTPUT_DIR, "test_data_secret.json")]
#     data["general_configuration"]["triggering__create_temporary"] = "true"
#     data["general_configuration"]["triggering__temporary_shared"] = "true"
#     data["general_configuration"]["temporary__folder_s3_secret"] = "test_data"
#     data["general_configuration"][
#         "temporary__folder"
#     ] = f"{S3_OUTPUT_TEST_DATA_PROTOCOL}://{S3_OUTPUT_TEST_DATA_PATH}/test_s3_temp_dir"
#     data["dask_context"] = {
#         "cluster_type": "gateway",
#         "cluster_config": {
#             "address": dask_gateway_address,
#             "auth": {"type": "jupyterhub", "api_token": jupyterhub_api_token},
#             "image": "registry.eopf.copernicus.eu/cpm/eopf-cpm:latest",
#             "worker_memory": 4,
#             "n_workers": 8,
#         },
#         "client_config": {"timeout": "320s"},
#     }
#     data = run_runner_data(data)
#     print(EOTemporaryFolder._instances.keys())
#     assert EOTemporaryFolder in EOTemporaryFolder._instances
#     temp_dir = EOTemporaryFolder().get().copy()
#     assert temp_dir.exists()
#
#
# @pytest.mark.unit
# @pytest.mark.real_s3
# @pytest.mark.only_ci
# def test_trigger_temporary_not_shared_gateway(OUTPUT_DIR, TRIGGER_YAML_FILE_FILLED):
#     dask_gateway_address = os.getenv("DASK_GATEWAY__ADDRESS")
#     jupyterhub_api_token = os.getenv("JUPYTERHUB_API_TOKEN")
#     if dask_gateway_address is None or jupyterhub_api_token is None:
#         raise Exception("Missing DASK_GATEWAY__ADDRESS or JUPYTERHUB_API_TOKEN")
#     test_data_secret = {"test_data": S3_OUTPUT_CONFIG_REAL}
#     with (AnyPath.cast(OUTPUT_DIR) / "test_data_secret.json").open("w") as f:
#         json.dump(test_data_secret, f)
#     with open(TRIGGER_YAML_FILE_FILLED) as f:
#         data = yaml.safe_load(f)
#     data["secret"] = [os.path.join(OUTPUT_DIR, "test_data_secret.json")]
#     data["general_configuration"]["triggering__create_temporary"] = "true"
#     data["general_configuration"]["triggering__temporary_shared"] = "true"
#     data["dask_context"] = {
#         "cluster_type": "gateway",
#         "cluster_config": {
#             "address": dask_gateway_address,
#             "auth": {"type": "jupyterhub", "api_token": jupyterhub_api_token},
#             "image": "registry.eopf.copernicus.eu/cpm/eopf-cpm:latest",
#             "worker_memory": 4,
#             "n_workers": 8,
#         },
#         "client_config": {"timeout": "320s"},
#     }
#     data = run_runner_data(data)
#     assert EOTemporaryFolder in EOTemporaryFolder._instances
#     temp_dir = EOTemporaryFolder().get().copy()
#     assert temp_dir.exists()


@pytest.mark.unit
def test_trigger_heavy(TRIGGER_YAML_HEAVY_FILE_FILLED):
    with open(TRIGGER_YAML_HEAVY_FILE_FILLED) as f:
        yaml_data = yaml.safe_load(f)
    runner = EORunner()
    runner.run(yaml_data)

    output_product = AnyPath.cast(yaml_data["io"]["output_products"][0]["path"])
    assert output_product.exists()
    with EOZarrStore(url=output_product).open() as st:
        loaded_prod = st.load("test")
        assert "measurements" in loaded_prod


def run_runner(yaml_file):
    with open(yaml_file) as f:
        data = yaml.safe_load(f)
    return run_runner_data(data)


def run_runner_data(yaml_data):
    runner = EORunner()
    with mock.patch(
        "tests.computing.test_abstract.TestAbstractProcessor.get_mandatory_input_list",
    ) as mmand:
        mmand.return_value = ["in1"]
        runner.run(yaml_data)

    output_product = AnyPath.cast(yaml_data["io"]["output_products"][0]["path"])
    assert output_product.exists()
    with EOZarrStore(url=output_product).open() as st:
        loaded_prod = st.load("test")
        assert "measurements" in loaded_prod
    # output_product.rm(recursive=True)
    outputs_product = AnyPath.cast(yaml_data["io"]["output_products"][1]["path"])
    assert outputs_product.exists()
    assert len(outputs_product.glob("multi*")) == 2
    outputs_product.rm(recursive=True)

    return yaml_data


@pytest.mark.unit
def test_trigger_bad_opening_mode(TRIGGER_YAML_BAD_OPEN_FILE_FILLED):
    runner = CliRunner()
    r = runner.invoke(EOCLITriggeringTrigger(), args=" ".join(["local", TRIGGER_YAML_BAD_OPEN_FILE_FILLED]))
    if r.exception is not None:
        traceback.print_exception(type(r.exception), r.exception, r.exception.__traceback__)
    print(r.exception)
    assert r.exception is not None
    assert r.exit_code == 1
    EOTemporaryFolder.clear(gc_collect=True)


@pytest.mark.unit
def test_trigger_not_accepted_opening_mode(TRIGGER_YAML_NOT_ACCEPTED_OPEN_FILE_FILLED):
    runner = CliRunner()
    r = runner.invoke(EOCLITriggeringTrigger(), args=" ".join(["local", TRIGGER_YAML_NOT_ACCEPTED_OPEN_FILE_FILLED]))
    if r.exception is not None:
        traceback.print_exception(type(r.exception), r.exception, r.exception.__traceback__)
    print(r.exception)
    assert r.exception is not None
    assert "not allowed by store" in r.output
    assert r.exit_code == 1
    EOTemporaryFolder.clear(gc_collect=True)


@pytest.mark.unit
def test_trigger_not_accepted_dtree_mode(TRIGGER_YAML_NOT_ACCEPTED_DTREE_FILE_FILLED):
    runner = CliRunner()
    r = runner.invoke(EOCLITriggeringTrigger(), args=" ".join(["local", TRIGGER_YAML_NOT_ACCEPTED_DTREE_FILE_FILLED]))
    if r.exception is not None:
        traceback.print_exception(type(r.exception), r.exception, r.exception.__traceback__)
    print(r.exception)
    assert r.exception is not None
    assert "not allowed by datatree" in r.output
    assert r.exit_code == 1
    EOTemporaryFolder.clear(gc_collect=True)


@pytest.mark.unit
def test_new_parser(TRIGGER_YAML_TEMPLATE, TEST_DATA_SECRET):
    payload = file_utils.load_yaml_file(TRIGGER_YAML_TEMPLATE)
    if "I/O" in payload:
        warn("Use io instead of I/O", DeprecationWarning)
        payload["io"] = payload.pop("I/O")
    pprint(payload)
    parser_results: ParsersResults = EORunner().extract_from_payload_and_init_conf_logging(
        payload,
    )
    assert parser_results is not None
    payload = resolve_env_vars(payload)
    workflow_units = load_section(payload, WorkflowSection)
    assert workflow_units is not None
    breakpoints = load_section(payload, BreakPointSection)
    assert breakpoints is not None
    config_files = load_section(payload, ConfigFilesSection)
    assert config_files is not None
    env_vars = load_section(payload, EnvVarsSection)
    assert env_vars is not None
    secrets = load_section(payload, SecretSection)
    assert secrets is not None
    io = load_section(payload, EOIOSection).io
    assert io is not None
