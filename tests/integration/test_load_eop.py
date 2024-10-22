from typing import Optional

import pytest

from eopf.common.file_utils import AnyPath
from eopf.product import EOProduct
from eopf.store.mapping_factory import EOPFMappingFactory, MapDescription
from eopf.store.mapping_manager import EOPFMappingManager
from eopf.store.safe import EOSafeStore
from eopf.store.zarr import EOZarrStore
from tests.integration.utils import (
    get_test_logger,
    get_test_product,
    get_test_products_list_per_product_type,
)

# Initialize the Test logger
TEST_LOGGER = get_test_logger()

S01_PRODUCT_TYPES = [
    (item.product_type, item.processing_version)
    for item in EOPFMappingFactory().mapping_set
    if item.product_type.startswith("S01")
]
S02_PRODUCT_TYPES = [
    (item.product_type, item.processing_version)
    for item in EOPFMappingFactory().mapping_set
    if item.product_type.startswith("S02")
]
S03_PRODUCT_TYPES = [
    (item.product_type, item.processing_version)
    for item in EOPFMappingFactory().mapping_set
    if item.product_type.startswith("S03")
]

def load_eop(
    storage_format: str,
    product_type: str,
    processing_version: str,
    test_products_list: list[AnyPath],
    stop_at_first_failure: bool = False,
) -> EOProduct:
    
    TEST_LOGGER.info(f"Testing mapping for product type {product_type}, processing version {processing_version}")

    # Get the mapping content associated with product type and product version
    try:
        mapping_content = EOPFMappingFactory().get_mapping(
            product_type=product_type, processing_version=processing_version)
    except Exception as err:
            msg = (f"Unable to get mapping content for product type: {product_type},"
                   f" processing version: {processing_version} due to: {err}")
            TEST_LOGGER.error(msg)
            assert False

    # Check for the existence of at least one product for the given mapping
    test_product = get_test_product(
        test_products_list=test_products_list, 
        mapping_content=mapping_content,
    )
    if test_product is None:
        msg = (f"For product type: {product_type}, processing version: {processing_version} "
               f"there is no product in TODO !!! ")
        TEST_LOGGER.error(msg)
    assert test_product is not None

    TEST_LOGGER.info(f"Run load_eop with test_product={test_product}, storage_format:{storage_format}")
    global_assert = True
    product_assert = True

    # test product loading
    try:
        # select the proper store based on storage format
        if storage_format == "SAFE":
            store = EOSafeStore(test_product)
        elif storage_format == "ZARR":
            store = EOZarrStore(test_product)
        
        # load the product
        eop = store.load()
    except Exception as err:
        msg = f"Can not load product: {test_product} with product type {product_type}, processing version {processing_version} due to: {err}"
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
    mapping, _ = EOPFMappingManager().parse_mapping(test_product) # first, get mapping from product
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

@pytest.mark.integration
@pytest.mark.need_files
@pytest.mark.parametrize(
    "product_type, processing_version",
    S01_PRODUCT_TYPES,
)
def test_SAFE_S01_load_to_eop_to_zarr(
    product_type: str,
    processing_version: str,
):
    """
    Test Strategy:

    """
    # get test products
    test_products_list = get_test_products_list_per_product_type(None, "SAFE S01")

    # Test product loading
    eoProduct = load_eop(
        storage_format="SAFE",
        product_type=product_type,
        processing_version=processing_version,
        test_products_list=test_products_list,
        stop_at_first_failure=False,
    )

    # Save to ZARR

    # Load the ZARR product -> eop
    
    assert isinstance(eoProduct, EOProduct)


@pytest.mark.integration
@pytest.mark.need_files
@pytest.mark.parametrize(
    "product_type, processing_version",
    S02_PRODUCT_TYPES,
)
def test_SAFE_S02_load_to_eop_to_zarr(
    product_type: str,
    processing_version: str,
):
    """
    Test Strategy:

    """
    # get test products
    test_products_list = get_test_products_list_per_product_type(None, "SAFE S02")

    # Test product loading
    eoProduct = load_eop(
        storage_format="SAFE",
        product_type=product_type,
        processing_version=processing_version,
        test_products_list=test_products_list,
        stop_at_first_failure=False,
    )

    # Save to ZARR

    # Load the ZARR product -> eop

    assert isinstance(eoProduct, EOProduct)

@pytest.mark.integration
@pytest.mark.need_files
@pytest.mark.parametrize(
    "product_type, processing_version",
    S03_PRODUCT_TYPES,
)
def test_SAFE_S03_load_to_eop_to_zarr(
    product_type: str,
    processing_version: str,
):
    """
    Test Strategy:

    """
    # get test products
    test_products_list = get_test_products_list_per_product_type(None, "SAFE S03")

    # Test product loading
    eoProduct = load_eop(
        storage_format="SAFE",
        product_type=product_type,
        processing_version=processing_version,
        test_products_list=test_products_list,
        stop_at_first_failure=False,
    )

    # Save to ZARR

    # Load the ZARR product -> eop
    
    assert isinstance(eoProduct, EOProduct)
