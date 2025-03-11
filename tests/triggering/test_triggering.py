import pytest

from eopf.common import file_utils
from eopf.common.env_utils import resolve_env_vars
from eopf.daskconfig import DaskContext
from eopf.store.store_factory import EOStoreFactory
from eopf.triggering import EORunner
from eopf.triggering.parsers.general import parse_store_params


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
