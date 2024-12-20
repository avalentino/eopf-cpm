import datetime
import logging
import re
import time
import traceback
from contextlib import nullcontext
from multiprocessing import Process
from unittest import mock

import pytest
import yaml
from click.testing import CliRunner
from fastapi.testclient import TestClient

from eopf import EOZarrStore
from eopf.cli.cli_triggering_triggers import EOCLITriggeringTrigger
from eopf.cli.services.kafka_server import EOKafkaServer
from eopf.cli.services.web_server import EOWebServer
from eopf.common import file_utils
from eopf.common.env_utils import resolve_env_vars
from eopf.common.file_utils import AnyPath
from eopf.daskconfig import DaskContext
from eopf.daskconfig.dask_logging import configure_dask_logging
from eopf.exceptions import TriggeringConfigurationError
from eopf.exceptions.errors import TriggerInvalidWorkflow
from eopf.product.conveniences import init_product
from eopf.store.store_factory import EOStoreFactory
from eopf.triggering.parsers.general import parse_store_params
from eopf.triggering.runner import EORunner


@pytest.fixture
def fake_kafka_consumer(TRIGGER_YAML_FILE_FILLED):
    """This mock Kafka consumer returns a record with the json file as payload."""

    with open(TRIGGER_YAML_FILE_FILLED) as f:
        data = yaml.safe_load(f)

    class FakeKafkaConsumer:
        def __init__(self, length=1):
            self.length = length
            self._called = 0

        def __aiter__(self):
            if self._called >= self.length:
                raise StopAsyncIteration
            return self

        def get_value(self):
            return data

        async def __anext__(self):
            if self._called >= self.length:
                raise StopAsyncIteration
            from aiokafka.structs import ConsumerRecord

            self._called += 1
            return ConsumerRecord(
                "run",
                partition=0,
                offset=0,
                timestamp=datetime.datetime.now().timestamp(),
                timestamp_type=0,
                key="a",
                value=yaml.safe_dump(self.get_value()),
                checksum=1,
                serialized_key_size=1,
                serialized_value_size=1,
                headers=[],
            )

    return FakeKafkaConsumer(1)


@pytest.fixture
def server():
    runner = CliRunner()
    proc = Process(target=runner.invoke, args=(EOWebServer(),), daemon=True)
    proc.start()
    # Wait 1 sec that the services is up
    time.sleep(1)
    yield
    proc.terminate()


@pytest.fixture
def client():
    return TestClient(EOWebServer())


@pytest.mark.unit
def test_extract_payload_template(TRIGGER_YAML_TEMPLATE):
    payload = file_utils.load_yaml_file(TRIGGER_YAML_TEMPLATE)
    parser_results = EORunner().extract_from_payload_and_init_conf_logging(
        payload,
    )
    payload = resolve_env_vars(payload)
    if isinstance(payload["workflow"], list):
        units_classes, parameters = zip(
            *[
                (resolve_env_vars(unit["processing_unit"]), resolve_env_vars(unit.get("parameters", {})))
                for unit in payload["workflow"]
            ],
        )
        print(units_classes)
        print(parameters)
        assert all(
            (unit.processing_unit.__class__.__name__ in units_classes)
            for unit in parser_results.processing_workflow.workflow
        )

        for unit in parser_results.processing_workflow.workflow:
            for unit_payload in payload["workflow"]:
                if unit_payload["name"] == unit.identifier:
                    print(unit_payload["parameters"])
                    print(unit.parameters)
                    assert all(
                        key in unit.parameters and unit.parameters[key] == value
                        for key, value in unit_payload["parameters"].items()
                    )

    else:
        assert parser_results.processing_workflow.workflow[0].processing_unit.__class__.__name__ == payload[
            "workflow"
        ].get(
            "processing_unit",
        )
        assert parser_results.processing_workflow.workflow[0].parameters == payload["workflow"].get("parameters", {})

    inputs_products_data = payload["I/O"].get("input_products")
    inputs_products = parser_results.io_config["input_products"]
    for product, input_product_data in zip(inputs_products, inputs_products_data):
        store_class = product["store_class"]
        assert store_class is EOStoreFactory.get_product_stores_available()[input_product_data.get("store_type")]
        assert product["path"] == input_product_data.get("path")
        assert product["store_params"] == parse_store_params(input_product_data.get("store_params", {}))

    output_product_data = payload["I/O"].get("output_products")

    print(parser_results.io_config["output_products"])
    output_store_driver = parser_results.io_config["output_products"][0]["store_class"]

    assert (
        output_store_driver == EOStoreFactory.get_product_stores_available()[output_product_data[0].get("store_type")]
    )
    assert parser_results.io_config["output_products"][0]["store_params"] == parse_store_params(
        payload["I/O"]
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
@pytest.mark.parametrize(
    "args, match_output",
    [(["local"], r"Server return status code [0-9]{3} with content: .*"), (["local"], r"Run with .*")],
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
            if EOZarrStore.guess_can_read(pf):
                with EOZarrStore(url=pf).open() as st:
                    loaded_prod = st.load("test")
                    assert "measurements" in loaded_prod


@pytest.mark.unit
@pytest.mark.parametrize(
    "args, match_output",
    [(["local"], r"Server return status code [0-9]{3} with content: .*"), (["local"], r"Run with .*")],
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
            if EOZarrStore.guess_can_read(pf):
                with EOZarrStore(url=pf).open() as st:
                    loaded_prod = st.load("test")
                    assert "measurements" in loaded_prod


def run_cli_trigger(yaml_file, args):
    runner = CliRunner()
    with mock.patch(
        "tests.computing.test_abstract.TestAbstractProcessor.get_mandatory_input_list",
    ) as mmand:
        mmand.return_value = ["in1"]
        r = runner.invoke(EOCLITriggeringTrigger(), args=" ".join([*args, yaml_file]))
    print(r.output)
    print(r.stdout)
    print(r.exception)
    if r.exception is not None:
        traceback.print_exception(type(r.exception), r.exception, r.exception.__traceback__)
    # assert re.match(match_output, r.output) is not None, r.output
    assert r.exception is None
    assert r.exit_code == 0
    # We then try to open the output product and breakpoint
    with open(yaml_file) as f:
        data = yaml.safe_load(f)
    output_product = AnyPath.cast(data["I/O"]["output_products"][0]["path"])
    assert output_product.exists()
    with EOZarrStore(url=output_product).open() as st:
        loaded_prod = st.load("test")
        assert "measurements" in loaded_prod
    outputs_product = AnyPath.cast(data["I/O"]["output_products"][1]["path"])
    assert outputs_product.exists()
    assert len(outputs_product.glob("multi*")) == 2
    return data


@pytest.mark.unit
@pytest.mark.parametrize(
    "args, match_output",
    [
        (
            ["local"],
            r".*foobar input is requested for.*",
        ),
    ],
)
def test_cli_trigger_exception_missing_input(TRIGGER_YAML_FILE_FILLED, args, match_output):
    runner = CliRunner()
    with mock.patch(
        "tests.computing.test_abstract.TestAbstractProcessor.get_mandatory_input_list",
    ) as mmand:
        mmand.return_value = ["in1", "in2"]
        r = runner.invoke(EOCLITriggeringTrigger(), args=" ".join([*args, TRIGGER_YAML_FILE_FILLED]))

    if r.exception is not None:
        traceback.print_exception(type(r.exception), r.exception, r.exception.__traceback__)
    print(match_output)
    print(r.exception)
    assert re.match(match_output, str(r.exception)) is not None
    assert r.exception is not None
    assert r.exit_code != 0


@pytest.mark.real_s3
@pytest.mark.unit
@pytest.mark.parametrize(
    "args, match_output",
    [(["local"], r"Server return status code [0-9]{3} with content: .*"), (["local"], r"Run with .*")],
)
def test_cli_s3_trigger(TRIGGER_YAML_S3_FILE_FILLED, args, match_output):
    runner = CliRunner()
    with mock.patch(
        "tests.computing.test_abstract.TestAbstractProcessor.get_mandatory_input_list",
        return_value=["in1"],
    ):
        r = runner.invoke(EOCLITriggeringTrigger(), args=" ".join([*args, TRIGGER_YAML_S3_FILE_FILLED]))

    print(r.output)
    print(r.stdout)
    print(r.exception)
    # assert re.match(match_output, r.output) is not None, r.output
    if r.exception is not None:
        traceback.print_exception(type(r.exception), r.exception, r.exception.__traceback__)
    assert r.exception is None
    assert r.exit_code == 0
    # We then try to open the output product and breakpoint
    with open(TRIGGER_YAML_S3_FILE_FILLED) as f:
        data = yaml.safe_load(f)
    output_product = AnyPath.cast(
        data["I/O"]["output_products"][0]["path"],
        **(parse_store_params(data["I/O"]["output_products"][0]["store_params"])["storage_options"]),
    )
    assert output_product.exists()
    with EOZarrStore(url=output_product).open() as st:
        loaded_prod = st.load("test")
        assert "measurements" in loaded_prod
        assert "quality" in loaded_prod
        assert loaded_prod["quality"].attrs["qc"]["global_status"] == "PASSED"
    output_breakpoing = AnyPath.cast(data["breakpoints"]["folder"])
    assert output_breakpoing.exists()
    breakpoints_folder = output_breakpoing.ls()
    assert len(breakpoints_folder) != 0
    for brpf in breakpoints_folder:
        prod_brkp = brpf.ls()
        assert len(prod_brkp) != 0
        for pf in prod_brkp:
            with EOZarrStore(url=pf).open() as st:
                loaded_prod = st.load("test")
                assert "measurements" in loaded_prod


@pytest.mark.unit
@pytest.mark.parametrize(
    "args, match_output",
    [(["local"], r"Server return status code [0-9]{3} with content: .*"), (["local"], r"Run with .*")],
)
def test_cli_trigger_container(TRIGGER_YAML_CONTAINER_FILE_FILLED, args, match_output):
    runner = CliRunner()
    with mock.patch(
        "tests.computing.test_abstract.TestAbstractContainerProcessor.get_mandatory_input_list",
        return_value=["in1"],
    ):
        r = runner.invoke(EOCLITriggeringTrigger(), args=" ".join([*args, TRIGGER_YAML_CONTAINER_FILE_FILLED]))

    print(r.output)
    print(r.stdout)
    print(r.exception)
    if r.exception is not None:
        traceback.print_exception(type(r.exception), r.exception, r.exception.__traceback__)
    # assert re.match(match_output, r.output) is not None, r.output
    assert r.exception is None
    assert r.exit_code == 0
    # We then try to open the output product and breakpoint
    with open(TRIGGER_YAML_CONTAINER_FILE_FILLED) as f:
        data = yaml.safe_load(f)
    output_product = AnyPath.cast(data["I/O"]["output_products"][0]["path"])
    assert output_product.exists()
    with EOZarrStore(url=output_product).open() as st:
        loaded_prod = st.load_container("test")
        assert len(loaded_prod) > 0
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
                    loaded_prod = st.load_container("test")
                    assert len(loaded_prod) != 0


@pytest.mark.unit
def test_kafka_send(TRIGGER_YAML_FILE_FILLED):
    """This test mocks Kafka to test the Kafka triggers sending a message.

    This way the code can be tested without actually needing a running Kafka instance.
    """

    runner = CliRunner()
    with (
        mock.patch("aiokafka.AIOKafkaProducer.start") as start,
        mock.patch("aiokafka.AIOKafkaProducer.send_and_wait") as send,
        mock.patch("aiokafka.AIOKafkaProducer.stop") as stop,
        mock.patch("tests.computing.test_abstract.TestAbstractProcessor.run", return_value={"out": init_product("")}),
    ):
        runner.invoke(EOCLITriggeringTrigger(), args=f"kafka {TRIGGER_YAML_FILE_FILLED}")
    assert start.call_count == 1
    assert send.call_count == 1
    assert stop.call_count == 1


@pytest.mark.unit
def test_kafka_consume(fake_kafka_consumer):
    """This test mocks Kafka to test the Kafka triggers consuming a message.

    This way the code can be tested without actually needing a running Kafka instance.
    """

    runner = CliRunner()
    with (
        mock.patch("aiokafka.AIOKafkaConsumer.start") as start,
        mock.patch("aiokafka.AIOKafkaConsumer.__aiter__", return_value=fake_kafka_consumer) as retrieve,
        mock.patch("aiokafka.AIOKafkaConsumer.stop") as stop,
        mock.patch("aiokafka.AIOKafkaConsumer._closed", return_value=True),
        mock.patch("tests.computing.test_abstract.TestAbstractProcessor.run", return_value={"out": init_product("")}),
    ):
        r = runner.invoke(EOKafkaServer(), args=())
        assert r.exception is None
        assert r.exit_code == 0

    assert start.call_count == 1
    assert retrieve.call_count == 1
    assert stop.call_count == 1


@pytest.mark.unit
def test_web_trigger(client, TRIGGER_YAML_FILE_FILLED):
    with open(TRIGGER_YAML_FILE_FILLED) as f:
        data = yaml.safe_load(f)

    r = client.post("/run", json=data)
    print(r.json())
    assert r.status_code == 200
    assert r.json() == {}

    r = client.post("/run", json={})
    assert r.status_code == 200
    assert "err" in r.json()


@pytest.mark.unit
@pytest.mark.parametrize("trigger_class", [EORunner])
@pytest.mark.parametrize(
    "payload",
    [
        {
            "workflow": {
                "module": "tests.computing.test_abstract",
                "processing_unit": "TestAbstractProcessor",
                "parameters": {"key": "value"},
                "name": "unit_1",
            },
            "I/O": {
                "input_products": [
                    {"id": "OLCI", "path": "product_path.SAFE", "store_type": "safe", "store_params": {}},
                ],
                "output_products": [
                    {"id": "output", "path": "output.zarr", "store_type": "zarr", "store_params": {}},
                ],
            },
        },
        {
            "workflow": {
                "module": "tests.computing.test_abstract",
                "processing_unit": "TestAbstractProcessor",
                "parameters": {"key": "value"},
                "name": "unit_1",
            },
            "I/O": {
                "input_products": [
                    {"id": "OLCI", "path": ".product_path.SAFE", "store_type": "safe", "store_params": {}},
                ],
                "output_products": [{"id": "output", "path": "output.zarr", "store_type": "zarr", "store_params": {}}],
            },
            "logging": "$EOPF_ROOT/logging/conf/default.json",
        },
        {
            "workflow": [
                {
                    "module": "tests.computing.test_abstract",
                    "processing_unit": "TestAbstractProcessor",
                    "parameters": {"key": "value"},
                    "name": "unit_1",
                    "inputs": {"in1": "OLCI"},
                },
                {
                    "module": "tests.computing.test_abstract",
                    "processing_unit": "TestAbstractProcessor",
                    "parameters": {"key": "value"},
                    "inputs": {"in1": "unit_1"},
                    "name": "unit_1",
                },
            ],
            "I/O": {
                "input_products": [
                    {"id": "OLCI", "path": ".product_path.SAFE", "store_type": "safe", "store_params": {}},
                ],
                "output_products": [{"id": "output", "path": "output.zarr", "store_type": "zarr"}],
            },
        },
    ],
)
def test_extract_payload(trigger_class, payload):
    parsers_results = trigger_class().extract_from_payload_and_init_conf_logging(
        payload,
    )
    if isinstance(payload["workflow"], list):
        units_classes, parameters = zip(
            *[(unit["processing_unit"], unit.get("parameters", {})) for unit in payload["workflow"]],
        )
        assert all(
            (unit.processing_unit.__class__.__name__ in units_classes and unit.parameters in parameters)
            for unit in parsers_results.processing_workflow.workflow
        )
    else:
        assert parsers_results.processing_workflow.workflow[0].processing_unit.__class__.__name__ == payload[
            "workflow"
        ].get(
            "processing_unit",
        )
        assert parsers_results.processing_workflow.workflow[0].parameters == payload["workflow"].get("parameters", {})
    inputs_products_data = payload["I/O"].get("input_products")
    inputs_products = parsers_results.io_config["input_products"]
    for product, input_product_data in zip(inputs_products, inputs_products_data):
        store_class = product["store_class"]
        assert store_class is EOStoreFactory.get_product_stores_available()[input_product_data.get("store_type")]
        assert product["path"] == input_product_data.get("path")
        assert product["store_params"] == parse_store_params(input_product_data.get("store_params", {}))

    output_product_data = payload["I/O"].get("output_products")

    print(parsers_results.io_config["output_products"])
    output_store_driver = parsers_results.io_config["output_products"][0]["store_class"]

    assert (
        output_store_driver == EOStoreFactory.get_product_stores_available()[output_product_data[0].get("store_type")]
    )
    assert parsers_results.io_config["output_products"][0]["store_params"] == parse_store_params(
        payload["I/O"]
        .get("output_products", {})[0]
        .get(
            "store_params",
            {},
        ),
    )

    assert isinstance(parsers_results.dask_context, nullcontext)


@pytest.mark.unit
@pytest.mark.parametrize("trigger_class", [EORunner])
@pytest.mark.parametrize(
    "payload, exception, cause",
    [
        (
            {
                "workflow": {
                    "module": "tests.computing.test_abstract",
                    "processing_unit": "",
                    "name": "truc",
                },
                "I/O": {
                    "input_products": [{"id": "OLCI", "path": ".product_path.SAFE", "store_type": "safe"}],
                    "output_products": [{"id": "output", "path": "output.zarr", "store_type": "zarr"}],
                },
            },
            TriggeringConfigurationError,
            ".*Class  not found in module tests.computing.*",
        ),
        (
            {
                "workflow": {
                    "module": "",
                    "processing_unit": "TestAbstractProcessor",
                    "name": "truc",
                },
                "I/O": {
                    "input_products": [{"id": "OLCI", "path": ".product_path.SAFE", "store_type": "safe"}],
                    "output_products": [{"id": "output", "path": "output.zarr", "store_type": "zarr"}],
                },
            },
            TriggeringConfigurationError,
            "Error while importing module  : <class 'ValueError'> Empty module name",
        ),
        (
            {
                "workflow": {
                    "module": "aaaa",
                    "processing_unit": "TestAbstractProcessor",
                    "name": "truc",
                },
                "I/O": {
                    "input_products": [{"id": "OLCI", "path": ".product_path.SAFE", "store_type": "safe"}],
                    "output_products": [{"id": "output", "path": "output.zarr", "store_type": "zarr"}],
                },
            },
            TriggeringConfigurationError,
            ".*Error while importing module aaaa.*",
        ),
        (
            {
                "workflow": {
                    "module": "tests.computing.test_abstract",
                    "processing_unit": "TestAbstractProcessor",
                    "parameters": {"key": "value"},
                },
                "I/O": {
                    "modification_mode": "invalide_mode",
                    "input_products": [{"id": "OLCI", "path": ".product_path.SAFE", "store_type": "safe"}],
                    "output_products": [{"id": "output", "path": "output.zarr", "store_type": "zarr"}],
                },
            },
            TriggeringConfigurationError,
            "missing .* in .* section",
        ),
        (
            {
                "workflow": {
                    "name": "truc",
                    "module": "tests.computing.test_abstract",
                    "processing_unit": "TestAbstractProcessor",
                    "parameters": {"key": "value"},
                },
                "I/O": {
                    "input_products": [{"id": "OLCI", "path": ".product_path.SAFE", "store_type": "safe"}],
                    "output_products": [{"id": "output", "path": "output.zarr", "store_type": "zarr"}],
                },
            },
            TriggerInvalidWorkflow,
            ".*Missing input for unit tests.computing.test_abstract.TestAbstractProcesso.*",
        ),
    ],
)
def test_failed_extract_payload(trigger_class, payload, exception, cause):
    with mock.patch(
        "tests.computing.test_abstract.TestAbstractProcessor.get_mandatory_input_list",
        return_value=["in1"],
    ):
        with pytest.raises(exception) as r:
            trigger_class().extract_from_payload_and_init_conf_logging(payload)

        assert re.match(cause, str(r.value)) is not None


@pytest.mark.unit
@pytest.mark.parametrize(
    "log_conf",
    [
        {
            "version": 1,
            "loggers": {
                "eopf": {
                    "level": "DEBUG",
                    "handlers": ["console"],
                },
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "default",
                },
            },
            "formatters": {
                "default": {
                    "format": (
                        "%(asctime)s : %(levelname)s : %(module)s : %(funcName)s : %(lineno)d : "
                        "(Process Details : (%(process)d, %(processName)s), "
                        "Thread Details : (%(thread)d, %(threadName)s))\nLog : %(message)s"
                    ),
                },
            },
        },
        {
            "eopf": "info",
            "distributed.admin.log-format": (
                "%(asctime)s : %(levelname)s : %(module)s : %(funcName)s : %(lineno)d : "
                "(Process Details : (%(process)d, %(processName)s), "
                "Thread Details : (%(thread)d, %(threadName)s))\nLog : %(message)s"
            ),
        },
    ],
)
def test_configuration_logging(log_conf):
    configure_dask_logging("local", log_conf)
    if "version" in log_conf:
        for logger_name, logger_config in log_conf.get("loggers", {}).items():
            tested_logger = logging.getLogger(logger_name)
            if "level" in logger_config:
                assert logging.getLevelName(tested_logger.level) == logger_config["level"].upper()
                assert all(handler.name in logger_config["handlers"] for handler in tested_logger.handlers)
    else:
        for logger_name, level in log_conf.items():
            tested_logger = logging.getLogger(logger_name)
            assert logging.getLevelName(tested_logger.level) == level.upper()
