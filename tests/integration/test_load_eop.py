from typing import Optional

import pytest
from utils import get_test_products_per_map

from eopf.common.file_utils import AnyPath
from eopf.product import EOProduct
from eopf.store.mapping_manager import EOPFMappingManager
from eopf.store.safe import EOSafeStore
from eopf.store.zarr import EOZarrStore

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


def load_eop(
    test_data_folder: Optional[AnyPath | str],
    product_type: str,
    maps_set: Optional[set[str]],
    maps_filter: Optional[str],
    assert_on_missing_products: bool,
    test_one_product: bool,
    stop_at_first_failure: bool = False,
):
    import logging
    import sys

    if isinstance(test_data_folder, str):
        test_data_folder = AnyPath.cast(test_data_folder)

    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")

    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setLevel(logging.DEBUG)
    stdout_handler.setFormatter(formatter)

    file_handler = logging.FileHandler("load_eop.log", mode="w")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(stdout_handler)

    logger.info(
        f"Run load_eop with tests_data_folder={test_data_folder}, product_type:{product_type}, maps_set: {maps_set}, assert_on_missing_products: {assert_on_missing_products}, test_one_product: {test_one_product}",  # noqa :E501
    )

    global_assert = True

    test_products_per_map = get_test_products_per_map(test_data_folder, product_type, maps_set, maps_filter)
    for map_path, products in test_products_per_map.items():
        if len(products) == 0:
            excepted = False
            for excepted_map in EXCEPTED_MAPPINGS:
                if excepted_map in map_path:
                    excepted = True
            if excepted is False and assert_on_missing_products is True:
                msg = f"for {map_path} there is no product in {test_data_folder}"
                logger.critical(msg)
                assert False, msg

    for map_path, products in test_products_per_map.items():
        logger.info(f"Testing map {map_path}")
        map_name = AnyPath(map_path).basename
        for product in products:
            product_assert = True

            logger.info(f"Testing product {product}")

            # test loading
            try:
                if product_type == "SAFE":
                    store = EOSafeStore(product)
                elif product_type == "ZARR":
                    store = EOZarrStore(product)
                eop = store.load()
            except Exception as err:
                msg = f"Can not load product: {product} with map: {map_name} due to: {err}"
                logger.error(msg)
                if stop_at_first_failure is True:
                    assert False, msg
                else:
                    global_assert = False
                    product_assert = False

            # test is instance of EOProduct
            if not isinstance(eop, EOProduct):
                msg = f"Load did not return an EOProduct for product: {product}"
                logger.error(msg)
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
                            logger.error(msg)
                            if stop_at_first_failure:
                                assert False, msg
                            else:
                                global_assert = False
                                product_assert = False

            if product_assert is True:
                logger.info(f"Product {product} loaded with success")
            else:
                logger.critical(f"Product {product} loaded with errors")

            if test_one_product is True:
                break

    assert global_assert


@pytest.mark.integration
@pytest.mark.need_files
@pytest.mark.parametrize(
    "test_data_folder, product_type, maps_set, maps_filter, assert_on_missing_products, test_one_product, stop_at_first_failure",  # noqa: E501
    [
        (None, "SAFE", None, ".*S01.*", False, True, False),
        (None, "SAFE", None, ".*S02.*", False, True, False),
        (None, "SAFE", None, ".*S03.*", False, True, False),
    ],
)
def test_load_eop(
    test_data_folder: Optional[AnyPath],
    product_type: str,
    maps_set: Optional[set[str]],
    maps_filter: Optional[str],
    assert_on_missing_products: bool,
    test_one_product: bool,
    stop_at_first_failure: bool,
):

    load_eop(
        test_data_folder=test_data_folder,
        product_type=product_type,
        maps_set=maps_set,
        maps_filter=maps_filter,
        assert_on_missing_products=assert_on_missing_products,
        test_one_product=test_one_product,
        stop_at_first_failure=stop_at_first_failure,
    )
