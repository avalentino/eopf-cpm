import os
from typing import Any, Optional, Union

import pytest

from eopf.common.constants import EOPF_CPM_PATH, OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.product import EOProduct
from eopf.store.mapping_factory import EOPFMappingFactory
from eopf.store.mapping_manager import EOPFMappingManager
from eopf.store.safe import EOSafeStore
from eopf.store.zarr import EOZarrStore
from tests.integration.utils import (
    EXCEPTED_MAPPINGS,
    get_test_logger,
    get_test_products_list,
)

# Initialize the Test logger
TEST_LOGGER = get_test_logger()

# Get the default test products
DEFAULT_TEST_PRODUCTS_LIST = get_test_products_list(None)

S01_PRODUCT_TYPES = [
    (item.product_type, item.processing_version)
    for item in EOPFMappingFactory().mapping_set
    if (item.product_type.startswith("S01") and set(item.path.basename).isdisjoint(set(EXCEPTED_MAPPINGS)))
]
S02_PRODUCT_TYPES = [
    (item.product_type, item.processing_version)
    for item in EOPFMappingFactory().mapping_set
    if (item.product_type.startswith("S02") and set(item.path.basename).isdisjoint(set(EXCEPTED_MAPPINGS)))
]
S03_PRODUCT_TYPES = [
    (item.product_type, item.processing_version)
    for item in EOPFMappingFactory().mapping_set
    if (item.product_type.startswith("S03") and set(item.path.basename).isdisjoint(set(EXCEPTED_MAPPINGS)))
]

SUPPORTED_PRODUCT_TYPES = [
    (item.product_type, item.processing_version)
    for item in EOPFMappingFactory().mapping_set
    if set(item.path.basename).isdisjoint(set(EXCEPTED_MAPPINGS))
]


INTEGRATION_DIR = EOPF_CPM_PATH / "../tests/data/integration/"


def check_tested_mapping(
    product_type: str,
    processing_version: str,
) -> dict[str, Any] | None:

    TEST_LOGGER.info(f"Testing mapping for product type {product_type}, processing version {processing_version}")

    # Get the mapping content associated with product type and product version
    try:
        mapping_content = EOPFMappingFactory().get_mapping(
            product_type=product_type,
            processing_version=processing_version,
        )
        return mapping_content
    except Exception as err:
        msg = (
            f"Unable to get mapping content for product type: {product_type},"
            f" processing version: {processing_version} due to: {err}"
        )
        TEST_LOGGER.error(msg)
        assert False


def find_test_products(
    mapping_content: dict[str, Any],  # MappingContentType
    test_products_list: list[AnyPath],
    return_only_one: Optional[bool] = True,
) -> Union[AnyPath, list[AnyPath]] | None:

    # Get a test product as per the provided mapping content
    if return_only_one:
        for test_product in test_products_list:
            if EOPFMappingFactory().guess_can_read(mapping_content, test_product):
                return test_product  # Return the first product that matches the given mmapping_content
    else:
        test_products: list[AnyPath] = list()
        for product in test_products_list:
            if EOPFMappingFactory().guess_can_read(mapping_content, product):
                test_products.extend(product)
        return test_products  # Return all products that matches the given mmapping_content

    # No product was found
    msg = (
        f"For product type: {mapping_content['recognition']['product_type']}, "
        f"processing version: {mapping_content['recognition']['processing_version']} "
        f"there is no product in test_products_list "
    )
    TEST_LOGGER.error(msg)
    assert False


def test_load_eop(
    storage_format: str,
    product_type: str,
    processing_version: str,
    test_product: AnyPath,
    stop_at_first_failure: bool = False,
) -> EOProduct:

    TEST_LOGGER.info(f"Run load_eop with test_product={test_product}, storage_format:{storage_format}")
    global_assert = True
    product_assert = True

    # test product loading
    try:
        # select the proper store based on storage format
        if storage_format == "SAFE":
            store = EOSafeStore(test_product)
        elif storage_format == "ZARR":
            store = EOZarrStore(test_product)  # zarr created from safe previously

        # load the product
        eop = store.load()
    except Exception as err:
        msg = (
            f"Can not load product: {test_product} with product type {product_type}, "
            f"processing version {processing_version} due to: {err}"
        )
        TEST_LOGGER.error(msg)
        if stop_at_first_failure is True:
            assert False, msg
        else:
            global_assert = False
            product_assert = False

    # test is instance of EOProduct
    if not isinstance(eop, EOProduct):
        msg = f"Load did not return an EOProduct for product: {test_product}"
        TEST_LOGGER.error(msg)
        if stop_at_first_failure is True:
            assert False, msg
        else:
            global_assert = False
            product_assert = False

    # Test eo_objects as per mapping description
    mapping, _ = EOPFMappingManager().parse_mapping(test_product)  # first, get mapping from product
    for eo_obj_description in mapping["data_mapping"]:
        eo_obj_target_path: str = eo_obj_description["target_path"]
        if not eo_obj_target_path.startswith("attrs:") and not eo_obj_target_path.startswith("coords:"):
            try:
                _ = eop[eo_obj_target_path]
            except Exception as err:
                if "is_optional" in eo_obj_description and eo_obj_description["is_optional"] is True:
                    continue
                else:
                    msg = f"{eo_obj_target_path} is missing from {test_product._path}: {err}"
                    TEST_LOGGER.error(msg)
                    if stop_at_first_failure:
                        assert False, msg
                    else:
                        global_assert = False
                        product_assert = False

    # Product load result
    if product_assert is True:
        TEST_LOGGER.info(f"Product {test_product} loaded with success")
    else:
        TEST_LOGGER.critical(f"Product {test_product} loaded with errors")
    assert global_assert

    return eop


def save_eop_to_zarr(
    eop: EOProduct,
    product_type: str,
) -> AnyPath:
    try:
        # Save to ZARR
        ZARR_TMP_DIR = INTEGRATION_DIR / "tmp_zarr"
        if not ZARR_TMP_DIR.exists():
            os.makedirs(ZARR_TMP_DIR.path)

        write_store = EOZarrStore(ZARR_TMP_DIR)
        write_store.open(mode=OpeningMode.CREATE_OVERWRITE)
        write_store[product_type + "_test_product_" + eop.name] = eop
        write_store.close()
    except Exception as e:
        TEST_LOGGER.error(f"ERROR {e}")
    # Load the ZARR product -> eop

    # zarr_product = write_store.url / eoProduct.name + write_store.EXTENSION
    zarr_product = write_store.url / product_type + "_test_product_" + eop.name + write_store.EXTENSION
    return zarr_product


@pytest.mark.integration
@pytest.mark.need_files
@pytest.mark.parametrize(
    "product_type, processing_version",
    SUPPORTED_PRODUCT_TYPES,
)
def test_SAFE_load_to_eop_to_zarr(
    product_type: str,
    processing_version: str,
):
    """
    Test Strategy:
        Retrieve mapping content given the product type and processing version
        Find test products in the DEFAULT_S3_TEST_PRODUCTS_PATHS
        Test legacy SAFE product loading into EOProduct
        Save the resulted EOProduct into ZARR storage format
        Test ZARR product loading into EOProduct
        Compare the EOProduct from legacy product loading with EOProduct from ZARR product loading
        Delete all temporary files and folders
    """
    # Retrieve mapping content for current scenario
    mapping_content = check_tested_mapping(product_type=product_type, processing_version=processing_version)

    # Find test product - default only first product found is returned
    test_product = find_test_products(mapping_content=mapping_content, test_products_list=DEFAULT_TEST_PRODUCTS_LIST)

    # Test product loading
    eoProduct = test_load_eop(
        storage_format="SAFE",
        product_type=product_type,
        processing_version=processing_version,
        test_product=test_product,
        stop_at_first_failure=False,
    )

    # Save the resulted EOProduct into ZARR storage format
    zarr_product = save_eop_to_zarr(eop=eoProduct, product_type=product_type)

    assert zarr_product.exists()

    # Test ZARR product loading into EOProduct
    z_eoProduct = test_load_eop(  # noqa: F841
        storage_format="ZARR",
        product_type=product_type,
        processing_version=processing_version,
        test_product=zarr_product,
        stop_at_first_failure=False,
    )

    # Compare the EOProduct from legacy product loading with EOProduct from ZARR product loading
    assert isinstance(z_eoProduct, EOProduct)

    # Delete all temporary files and folders
    zarr_product.rm(recursive=True)
    assert not zarr_product.exists()
