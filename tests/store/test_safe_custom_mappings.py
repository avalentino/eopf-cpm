import os

import pytest

from eopf import EOSafeStore
from eopf.store.mapping_factory import EOPFMappingFactory
from eopf.store.mapping_manager import EOPFMappingManager

##########################################################################################
# run specific test using keyword search feature of pytest, with logical expresions, ex:
# python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping -k "S2 and zarr"
##########################################################################################


@pytest.fixture
def custom_safe_mapping(EMBEDED_TEST_DATA_FOLDER):
    return os.path.join(EMBEDED_TEST_DATA_FOLDER, "custom_mappings", "simple_mapping_file.json")


@pytest.fixture
def custom_safe_container_mapping(EMBEDED_TEST_DATA_FOLDER):
    return os.path.join(EMBEDED_TEST_DATA_FOLDER, "custom_mappings", "simple_mapping_container_file.json")


@pytest.fixture
def custom_sen3_product(EMBEDED_TEST_DATA_FOLDER):
    return os.path.join(EMBEDED_TEST_DATA_FOLDER, "custom_mappings", "test_product.SEN3")


@pytest.mark.unit
def test_custom_mapping(custom_safe_mapping, custom_sen3_product):
    my_mapping_factory = EOPFMappingFactory(default_mappings=False)
    my_mapping_factory.register_mapping(custom_safe_mapping)

    my_mapping_manager = EOPFMappingManager(mapping_factory=my_mapping_factory)
    product = (
        EOSafeStore(
            url=custom_sen3_product,
            mapping_manager=my_mapping_manager,
        )
        .open()
        .load("test")
    )
    assert product is not None
    product.tree(detailed=True, interactive=False)
    print(product.attrs)
    # Added by init function in tests.store.fake_init_function
    assert "/measurements/image/b01" in product
    # added by finalize function in tests.store.fake_init_function
    assert "/measurements/image/b02" in product


@pytest.mark.unit
def test_custom_container_mapping(custom_safe_container_mapping, custom_sen3_product):
    my_mapping_factory = EOPFMappingFactory(default_mappings=False)
    my_mapping_factory.register_mapping(custom_safe_container_mapping)

    my_mapping_manager = EOPFMappingManager(mapping_factory=my_mapping_factory)
    container = (
        EOSafeStore(
            url=custom_sen3_product,
            mapping_manager=my_mapping_manager,
        )
        .open()
        .load("test")
    )
    assert container is not None
    container.tree(detailed=True, interactive=False)
    print(container.attrs)
    # Added by init function in tests.store.fake_init_function
    assert "p1" in container
    # added by finalize function in tests.store.fake_init_function
    assert "/measurements/image/b02" in container["p1"]
