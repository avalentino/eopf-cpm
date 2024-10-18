from typing import Optional

import pytest

from eopf.common.file_utils import AnyPath
from eopf.product import EOProduct
from eopf.store.mapping_factory import EOPFMappingFactory
from eopf.store.mapping_manager import EOPFMappingManager
from eopf.store.safe import EOSafeStore
from eopf.store.zarr import EOZarrStore
from tests.integration.utils import (
    get_test_logger,
    get_test_products_per_map,
    list_test_products_per_storage_format,
)

# these mappings are under development, hence should not be tested
EXCEPTED_MAPPINGS = [
    "S01SWVSLC.json",
    "S01SIWSLC.json",
    "S01SEWSLC.json",
    "S01SSMSLC.json",
    "S01SSMSLC.json",
    "S01SSMGRH.json",
    "S01SWVGRH.json",
    "S01SIWGRH.json",
    "S01SEWGRH.json",
    "S03AHRL1B.json",
    "S03AHRL2H.json",
    "S01SWVRAW.json",
]

TEST_LOGGER = get_test_logger()

S01_PRODUCT_TYPES = [
    (item.product_type, item.path.basename)
    for item in EOPFMappingFactory().mapping_set
    if item.product_type.startswith("S01")
]
S02_PRODUCT_TYPES = [
    (item.product_type, item.path.basename)
    for item in EOPFMappingFactory().mapping_set
    if item.product_type.startswith("S02")
]
S03_PRODUCT_TYPES = [
    (item.product_type, item.path.basename)
    for item in EOPFMappingFactory().mapping_set
    if item.product_type.startswith("S03")
]

# LIST_SAFE_TEST_PRODUCTS with DEFAULT_S3_CONFIG for SAFE legacy products
LIST_SAFE_TEST_PRODUCTS = list_test_products_per_storage_format(None, "SAFE")

# item.path.basename
# item.path.path


def load_eop(
    test_data_folder: Optional[AnyPath | str],
    storage_format: str,
    maps_set: Optional[set[str]],
    maps_filter: Optional[str],
    assert_on_missing_products: bool,
    test_one_product: bool,
    stop_at_first_failure: bool = False,
):
    if isinstance(test_data_folder, str):
        test_data_folder = AnyPath.cast(test_data_folder)

    TEST_LOGGER.info(
        f"Run load_eop with tests_data_folder={test_data_folder}, storage_format:{storage_format}, maps_set: {maps_set}, assert_on_missing_products: {assert_on_missing_products}, test_one_product: {test_one_product}",  # noqa :E501
    )

    global_assert = True

    test_products_per_map = get_test_products_per_map(
        LIST_SAFE_TEST_PRODUCTS,
        test_data_folder,
        storage_format,
        maps_set,
        maps_filter,
    )
    for map_path, products in test_products_per_map.items():
        if len(products) == 0:
            excepted = False
            for excepted_map in EXCEPTED_MAPPINGS:
                if excepted_map in map_path:
                    excepted = True
            if excepted is False and assert_on_missing_products is True:
                msg = f"for {map_path} there is no product in {test_data_folder}"
                TEST_LOGGER.critical(msg)
                assert False, msg

    for map_path, products in test_products_per_map.items():
        TEST_LOGGER.info(f"Testing map {map_path}")
        map_name = map_path.path.basename
        for product in products:
            product_assert = True

            TEST_LOGGER.info(f"Testing product {product}")

            # test loading
            try:
                if storage_format == "SAFE":
                    store = EOSafeStore(product)
                elif storage_format == "ZARR":
                    store = EOZarrStore(product)
                eop = store.load()
            except Exception as err:
                msg = f"Can not load product: {product} with map: {map_name} due to: {err}"
                TEST_LOGGER.error(msg)
                if stop_at_first_failure is True:
                    assert False, msg
                else:
                    global_assert = False
                    product_assert = False

            # test is instance of EOProduct
            if not isinstance(eop, EOProduct):
                msg = f"Load did not return an EOProduct for product: {product}"
                TEST_LOGGER.error(msg)
                if stop_at_first_failure is True:
                    assert False, msg
                else:
                    global_assert = False
                    product_assert = False

            # get mapping from product
            mapping, _ = EOPFMappingManager().parse_mapping(product)

            # test eo_objects
            for eo_obj_description in mapping["data_mapping"]:
                eo_obj_target_path: str = eo_obj_description["target_path"]
                if not eo_obj_target_path.startswith("attrs:") and not eo_obj_target_path.startswith("coords:"):
                    try:
                        _ = eop[eo_obj_target_path]
                    except Exception as err:
                        if "is_optional" in eo_obj_description and eo_obj_description["is_optional"] is True:
                            continue
                        else:
                            msg = f"{eo_obj_target_path} is missing from {product._path}: {err}"
                            TEST_LOGGER.error(msg)
                            if stop_at_first_failure:
                                assert False, msg
                            else:
                                global_assert = False
                                product_assert = False

            if product_assert is True:
                TEST_LOGGER.info(f"Product {product} loaded with success")
            else:
                TEST_LOGGER.critical(f"Product {product} loaded with errors")

            if test_one_product is True:
                break

    assert global_assert


@pytest.mark.integration
@pytest.mark.need_files
@pytest.mark.parametrize(
    "product_type, path_basename",
    S02_PRODUCT_TYPES,
)
def test_load_eop(
    product_type: str,
    path_basename: str,
):
    # SAFE -> load -> EOP_S -> convert to -> ZARR -> load -> EOP_Z
    #                 EOP_S == EOP_Z
    load_eop(
        test_data_folder=LIST_SAFE_TEST_PRODUCTS,
        storage_format="SAFE",
        maps_set=None,
        maps_filter=product_type,
        assert_on_missing_products=False,
        test_one_product=True,
        stop_at_first_failure=False,
    )

    assert isinstance(product_type, str)
