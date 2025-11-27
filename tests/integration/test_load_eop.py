import json
import os
import shutil
from typing import Any, Optional, Union

import pytest

from eopf import EOContainer
from eopf.common.constants import EOPF_CPM_PATH, OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.product import EOProduct
from eopf.product.eo_object import EOObject
from eopf.store.mapping_factory import EOPFMappingFactory
from eopf.store.mapping_manager import EOPFMappingManager
from eopf.store.safe import EOSafeStore
from eopf.store.zarr import EOZarrStore
from tests.integration.utils import (
    EXCEPTED_MAPPINGS,
    get_test_logger,
    get_test_products_list,
)

LOCAL_PRODUCST_DIR = AnyPath(EOPF_CPM_PATH) / "../../../CPM/"
# Path to integration test data directory
INTEGRATION_DIR = AnyPath(EOPF_CPM_PATH) / "../tests/data/integration/"
ZARR_TMP_DIR = INTEGRATION_DIR / "tmp_zarr"

# Initialize the Test logger
TEST_LOGGER = get_test_logger()

# Get the default test products
# DEFAULT_TEST_PRODUCTS_LIST = get_test_products_list(None)
DEFAULT_TEST_PRODUCTS_LIST = get_test_products_list(LOCAL_PRODUCST_DIR)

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

marked_products = []
for pdt in SUPPORTED_PRODUCT_TYPES:
    mission = pdt[0][:3]
    mark = getattr(pytest.mark, mission)
    marked_products.append(pytest.param(*pdt, marks=mark))

def check_tested_mapping(
    product_type: str,
    processing_version: str,
) -> dict[str, Any] | None:
    """
    .
    """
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
    """
    .
    """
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


def check_eo_obj_target_path(eobject: EOObject, eo_obj_target_path: str) -> EOObject:
    if isinstance(eobject, EOProduct):
        return eobject[eo_obj_target_path]
    else:  # is a container
        first_part_of_path = eo_obj_target_path.split("/", 1)[0]
        remaining_of_path = eo_obj_target_path[len(first_part_of_path) + 1 :]
        return check_eo_obj_target_path(eobject[first_part_of_path], remaining_of_path)


def test_load_eop(
    storage_format: str,
    product_type: str,
    processing_version: str,
    test_product: AnyPath,
    mapping: dict[str, Any],
    stop_at_first_failure: bool = False,
) -> EOProduct:
    """
    .
    """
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
    if not isinstance(eop, (EOProduct, EOContainer)):
        msg = f"Load did not return an EOProduct for product: {test_product}"
        TEST_LOGGER.error(msg)
        if stop_at_first_failure is True:
            assert False, msg
        else:
            global_assert = False
            product_assert = False

    # Test eo_objects as per mapping description
    for eo_obj_description in mapping["data_mapping"]:
        eo_obj_target_path: str = eo_obj_description["target_path"] + "/"
        if not eo_obj_target_path.startswith("attrs:") and not eo_obj_target_path.startswith("coords:"):
            try:
                _ = check_eo_obj_target_path(eop, eo_obj_target_path)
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
    """
    Save the received EOProduct to ZARR storage format and return its AnyPath.
    """
    zarr_product = None
    try:
        # Save to ZARR
        zarr_name = f"{product_type}_test_product_{eop.name}"
        write_store = EOZarrStore(ZARR_TMP_DIR)
        write_store.open(mode=OpeningMode.CREATE_OVERWRITE)
        write_store[zarr_name] = eop
        write_store.close()
        zarr_product = write_store.url / zarr_name + write_store.EXTENSION
    except Exception as e:
        TEST_LOGGER.error(f"ERROR {e}")

    return zarr_product


@pytest.fixture
def zarr_temp_directory():
    """
    Fixture to create ZARR_TMP_DIR temporary directory for the tests,
    and remove it after the tests are run.
    """
    # Create the temporary directory
    os.makedirs(ZARR_TMP_DIR.path, exist_ok=True)
    yield ZARR_TMP_DIR  # This will be returned to the test function

    # Remove the temporary directory after the test
    shutil.rmtree(ZARR_TMP_DIR.path, ignore_errors=True)


def compare_zarr_size(product_name: str, zarr_product: AnyPath) -> bool | None:
    """
    Check if the newly created zarr has a file size comparable to the previous one.
    """
    zarr_size = zarr_product.get_size()

    ref_json_path = INTEGRATION_DIR / "ref_performances.json"
    with open(str(ref_json_path), "r") as ref_file:
        ref_sizes_dict = json.load(ref_file)
        product_ref_dict = ref_sizes_dict.get(product_name)

    # Check if product had a ref size
    if product_ref_dict is None:
        raise ValueError(
            "Missing product size in sizes reference json (located here: "
            "eopf-cpm/tests/data/integration/ref_performances.json)",
        )
    ref_size = product_ref_dict["zarr_size"]
    # Check if new product size if between 90% and 110% of original size
    if not (ref_size * 0.9 < zarr_size < ref_size * 1.1):
        raise ValueError(
            f"File size changed too much. Previous file size was {ref_size/1e6} MB, new size "
            f"is {zarr_size/1e6}MB.",
        )


def compare_number_of_files(product_name: str, zarr_product: AnyPath) -> bool | None:
    """
    Check if the newly created zarr has a number of sub-files comparable to the previous one.
    """
    nb_files = zarr_product.get_number_of_files()

    ref_json_path = INTEGRATION_DIR / "ref_performances.json"
    with open(str(ref_json_path), "r") as ref_file:
        ref_dict = json.load(ref_file)
        product_ref_dict = ref_dict.get(product_name)

    # Check if product had a ref
    if product_ref_dict is None:
        raise ValueError(
            "Missing product in reference json (located here: "
            "eopf-cpm/tests/data/integration/ref_performances.json)",
        )

    ref_nb_files = product_ref_dict["nb_files"]
    # Check if new product has between 90% and 110% of original number of files
    if not (ref_nb_files * 0.9 < nb_files < ref_nb_files * 1.1):
        raise ValueError(
            f"Number of sub-files changed too much. Previous file had {ref_nb_files} sub-files, "
            f"new file has {nb_files} files.",
        )


@pytest.mark.integration
@pytest.mark.need_files
@pytest.mark.parametrize(
    "product_type, processing_version",
    marked_products,
)
def test_SAFE_load_to_eop_to_zarr(
    zarr_temp_directory,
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
    # Temporary directory for zarr exists
    assert zarr_temp_directory.exists()

    # Retrieve and Check the mapping content for current scenario
    mapping_content = check_tested_mapping(product_type=product_type, processing_version=processing_version)

    # Find test product - default only first product found is returned
    test_product = find_test_products(mapping_content=mapping_content, test_products_list=DEFAULT_TEST_PRODUCTS_LIST)

    mapping, _ = EOPFMappingManager().parse_mapping(test_product)  # first, get mapping from product

    # Test product loading
    eoProduct = test_load_eop(
        storage_format="SAFE",
        product_type=product_type,
        processing_version=processing_version,
        test_product=test_product,
        mapping=mapping,
        stop_at_first_failure=False,
    )

    # Save the resulted EOProduct into ZARR storage format
    zarr_product = save_eop_to_zarr(eop=eoProduct, product_type=product_type)
    if not zarr_product or not zarr_product.exists():
        assert False

    # ! mapping, _ = EOPFMappingManager().parse_mapping(zarr_product)  # first, get mapping from product

    # Test ZARR product loading into EOProduct
    z_eoProduct = test_load_eop(
        storage_format="ZARR",
        product_type=product_type,
        processing_version=processing_version,
        test_product=zarr_product,
        mapping=mapping,
        stop_at_first_failure=False,
    )

    # Compare the EOProduct from legacy product loading with EOProduct from ZARR product loading
    assert eoProduct == z_eoProduct

    # Make sure the file size doesn't change
    compare_zarr_size(product_type, zarr_product)

    # Make sure the number of files doesn't change
    compare_number_of_files(product_type, zarr_product)

    # Delete the zarr product
    zarr_product.rm(recursive=True)
    assert not zarr_product.exists()
