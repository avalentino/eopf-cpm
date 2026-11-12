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
import os
import traceback
from json import dump

import pytest
from click.testing import CliRunner
from typing import Optional
from unittest import mock
import yaml
from fastapi.testclient import TestClient

from eopf.cli.services.web_server import create_web_app
from eopf.store.reader_dispatcher import open_datatree
from eopf.cli.cli_triggering_triggers import trigger_cli
from eopf.cli.cli_model import create_model, validate_model
from eopf.common.file_utils import AnyPath
from eopf.common.temp_utils import EOTemporaryFolder
from tests.ut.conftest import (
    S2_MSIL2A_unit,
    TRIGGER_YAML_FILE_FILLED,
    EMBEDED_TEST_DATA_FOLDER_UNIT,
    FOLDER_WITH_LOGGING_CONFIGS,
    FOLDER_WITH_CONFIGS,
    setup_triggering,
    TRIGGER_YAML_RELATIVE_FILLED,
    TRIGGER_YAML_DATATREE_FILE_FILLED,
    TRIGGER_YAML_ERROR_FILE_FILLED,
    TRIGGER_YAML_ERROR_BEST_EFFORT_FILE_FILLED,
    TRIGGER_YAML_ERROR_CRITICAL_FILE_FILLED,
    TRIGGER_YAML_CONTAINER_FILE_FILLED,
    TRIGGER_YAML_FILE_FILLED,
)
from tests.ut.triggering.test_triggering import run_runner_data

pytestmark = pytest.mark.dask_only
pytest.importorskip("dask")


@pytest.fixture
def client():
    return TestClient(create_web_app())


def cli_test_exit_code(TRIGGER_YAML_ERROR_FILE_FILLED, args, exit_code):
    runner = CliRunner()
    r = runner.invoke(
        trigger_cli,
        args=" ".join([*args, TRIGGER_YAML_ERROR_FILE_FILLED]),
    )
    if r.exception is not None:
        traceback.print_exception(
            type(r.exception),
            r.exception,
            r.exception.__traceback__,
        )
    print(r.exception)
    assert r.exception is not None
    assert r.exit_code == exit_code


def run_cli_trigger(yaml_file, args, used_output_dir: Optional[str] = None):
    runner = CliRunner()
    with mock.patch(
            "tests.ut.computing.test_abstract.TestAbstractProcessor.get_mandatory_input_list",
    ) as mmand:
        mmand.return_value = ["in1"]
        r = runner.invoke(trigger_cli, args=" ".join([*args, yaml_file]))

    if r.exception is not None:
        traceback.print_exception(
            type(r.exception),
            r.exception,
            r.exception.__traceback__,
        )
    # assert re.match(match_output, r.output) is not None, r.output
    assert r.exception is None
    assert r.exit_code == 0
    # We then try to open the output product and breakpoint
    with open(yaml_file) as f:
        data = yaml.safe_load(f)
    output_product = AnyPath.cast(data["io"]["output_products"][0]["path"])
    print(output_product)
    if used_output_dir is not None:
        output_product = AnyPath.cast(
            data["io"]["output_products"][0]["path"],
        ).make_absolute(
            AnyPath.cast(used_output_dir),
        )
        print(output_product)
        print(AnyPath.cast(used_output_dir))
    assert output_product.exists()
    loaded_prod = open_datatree(filename_or_obj=output_product.fs_path)
    assert "measurements" in loaded_prod
    output_product.rm(recursive=True)
    if used_output_dir is not None:
        outputs_product = AnyPath.cast(
            data["io"]["output_products"][1]["path"],
        ).make_absolute(
            AnyPath.cast(used_output_dir),
        )
    else:
        outputs_product = AnyPath.cast(data["io"]["output_products"][1]["path"])
    assert outputs_product.exists()
    print(outputs_product.glob("*zarr"))
    assert len(outputs_product.glob("*zarr")) == 2
    outputs_product.rm(recursive=True)
    return data

@pytest.mark.need_files
@pytest.mark.integration
def test_cli_model(OUTPUT_DIR, S2_MSIL2A_unit):
    runner = CliRunner()
    output_model_file = os.path.join(OUTPUT_DIR, "S2_MSIL2A.json")

    r = runner.invoke(
        create_model,
        args=[S2_MSIL2A_unit, "--target-path", output_model_file],
    )
    if r.exception is not None:
        traceback.print_exception(type(r.exception), r.exception, r.exception.__traceback__)
    assert r.exception is None
    assert r.exit_code == 0
    assert AnyPath.cast(output_model_file).exists()

    r = runner.invoke(
        validate_model,
        args=[S2_MSIL2A_unit, "--model-path", output_model_file],
    )
    if r.exception is not None:
        traceback.print_exception(type(r.exception), r.exception, r.exception.__traceback__)
    assert r.exception is None
    assert r.exit_code == 0
    assert AnyPath.cast(output_model_file).exists()


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.dask_only
@pytest.mark.parametrize(
    "args, match_output",
    [(["local"], r"Server return status code [0-9]{3} with content: .*")],
)
def test_cli_trigger(TRIGGER_YAML_FILE_FILLED, args, match_output):
    data = run_cli_trigger(TRIGGER_YAML_FILE_FILLED, args)
    output_breakpoing = AnyPath.cast(data["breakpoints"]["folder"])
    assert output_breakpoing.exists()
    breakpoints_folder = output_breakpoing.ls()
    assert len(breakpoints_folder) != 0
    for brpf in breakpoints_folder:
        prod_brkp = brpf.ls()
        assert len(prod_brkp) != 0
        for pf in prod_brkp:
            print(pf.get_url_and_params())
            loaded_prod = open_datatree(filename_or_obj=pf.get_url_and_params()[0])
            assert "measurements" in loaded_prod


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.dask_only
@pytest.mark.parametrize(
    "args, match_output",
    [(["local"], r"Server return status code [0-9]{3} with content: .*")],
)
def test_cli_trigger_relative(TRIGGER_YAML_RELATIVE_FILLED, args, match_output):
    data = run_cli_trigger(
        TRIGGER_YAML_RELATIVE_FILLED[0],
        args,
        TRIGGER_YAML_RELATIVE_FILLED[1],
    )
    output_breakpoing = AnyPath.cast(data["breakpoints"]["folder"]).make_absolute(
        AnyPath.cast(TRIGGER_YAML_RELATIVE_FILLED[1]),
    )
    assert output_breakpoing.exists()
    breakpoints_folder = output_breakpoing.ls()
    assert len(breakpoints_folder) != 0
    for brpf in breakpoints_folder:
        prod_brkp = brpf.ls()
        assert len(prod_brkp) != 0
        for pf in prod_brkp:
            loaded_prod = open_datatree(filename_or_obj=pf.get_url_and_params()[0])
            assert "measurements" in loaded_prod


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.dask_only
@pytest.mark.parametrize(
    "args, match_output",
    [(["local"], r"Server return status code [0-9]{3} with content: .*")],
)
def test_cli_datatree_trigger(TRIGGER_YAML_DATATREE_FILE_FILLED, args, match_output):
    data = run_cli_trigger(TRIGGER_YAML_DATATREE_FILE_FILLED, args)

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


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.dask_only
def test_cli_trigger_exit_code(TRIGGER_YAML_ERROR_FILE_FILLED):
    cli_test_exit_code(TRIGGER_YAML_ERROR_FILE_FILLED, ["local"], 30)


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.dask_only
def test_cli_trigger_best_exit_code(TRIGGER_YAML_ERROR_BEST_EFFORT_FILE_FILLED):
    cli_test_exit_code(TRIGGER_YAML_ERROR_BEST_EFFORT_FILE_FILLED, ["local"], 1796)


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.dask_only
def test_cli_trigger_critical_exit_code(TRIGGER_YAML_ERROR_CRITICAL_FILE_FILLED):
    cli_test_exit_code(TRIGGER_YAML_ERROR_CRITICAL_FILE_FILLED, ["local"], 50)


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.dask_only
@pytest.mark.parametrize(
    "args, match_output",
    [(["local"], r"Server return status code [0-9]{3} with content: .*")],
)
def test_cli_trigger_container(TRIGGER_YAML_CONTAINER_FILE_FILLED, args, match_output):
    runner = CliRunner()
    with mock.patch(
            "tests.ut.computing.test_abstract.TestAbstractContainerProcessor.get_mandatory_input_list",
        return_value=["in1"],
    ):
        r = runner.invoke(
            trigger_cli,
            args=" ".join([*args, TRIGGER_YAML_CONTAINER_FILE_FILLED]),
        )

    print(r.output)
    print(r.stdout)
    print(r.exception)
    if r.exception is not None:
        traceback.print_exception(
            type(r.exception),
            r.exception,
            r.exception.__traceback__,
        )
    # assert re.match(match_output, r.output) is not None, r.output
    assert r.exception is None
    assert r.exit_code == 0
    # We then try to open the output product and breakpoint
    with open(TRIGGER_YAML_CONTAINER_FILE_FILLED) as f:
        data = yaml.safe_load(f)
    output_product = AnyPath.cast(data["io"]["output_products"][0]["path"])
    assert output_product.exists()
    loaded_prod = open_datatree(filename_or_obj=output_product.fs_path)
    assert len(loaded_prod) > 0
    output_breakpoing = AnyPath.cast(data["breakpoints"]["folder"])
    assert output_breakpoing.exists()
    breakpoints_folder = output_breakpoing.ls()
    assert len(breakpoints_folder) != 0
    for brpf in breakpoints_folder:
        prod_brkp = brpf.ls()
        assert len(prod_brkp) != 0
        for pf in prod_brkp:
            loaded_prod = open_datatree(filename_or_obj=pf.get_url_and_params()[0])
            assert "measurements" in loaded_prod["product_name"]


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.dask_only
def test_web_trigger(client, TRIGGER_YAML_FILE_FILLED):
    with open(TRIGGER_YAML_FILE_FILLED, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    r = client.post("/run", json=data)
    print(r.json())
    assert r.status_code == 200
    assert r.json() == {}

    r = client.post("/run", json={})
    # empty payload 400
    assert r.status_code == 400
    assert "err" in r.json()


@pytest.mark.integration
@pytest.mark.real_s3
@pytest.mark.dask_only
def test_trigger_temporary_shared_s3(OUTPUT_DIR, TRIGGER_YAML_FILE_FILLED, s3_output_config_real, s3_output_test_data):
    test_data_secret = {
        "test_data": s3_output_config_real,
        "secret_bindings": {f"{s3_output_test_data[1]}": "test_data"},
    }
    with (AnyPath.cast(OUTPUT_DIR) / "test_data_secret.json").open("w") as f:
        dump(test_data_secret, f)

    with open(TRIGGER_YAML_FILE_FILLED) as f:
        data = yaml.safe_load(f)
    data["secret"] = [os.path.join(OUTPUT_DIR, "test_data_secret.json")]
    data["general_configuration"]["triggering__create_temporary"] = "true"
    data["general_configuration"]["triggering__temporary_shared"] = "true"
    # data["general_configuration"]["temporary__folder_s3_secret"] = "test_data"
    data["general_configuration"]["temporary__folder"] = (
        f"{s3_output_test_data[0]}://{s3_output_test_data[1]}/test_s3_temp_dir"
    )

    data = run_runner_data(data)
    assert EOTemporaryFolder not in EOTemporaryFolder._instances
