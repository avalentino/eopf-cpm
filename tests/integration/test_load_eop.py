import json
import os
import shutil
import time
from typing import Any, Optional, Union

import pytest

from eopf.common.constants import EOPF_CPM_PATH, OpeningMode
from eopf.common.file_utils import AnyPath

# from eopf.exceptions import InvalidProductError
from eopf.product import EOProduct

# from eopf.product.eo_validation import ValidationMode
from eopf.store.mapping_factory import EOPFMappingFactory
from eopf.store.safe import EOSafeStore
from eopf.store.zarr import EOZarrStore
from tests.integration.utils import (
    EXCEPTED_MAPPINGS,
    get_test_logger,
    get_test_products_list,
)

LOCAL_PRODUCTS_DIR = AnyPath(EOPF_CPM_PATH) / "../../../CPM/"
# Path to integration test data directory
INTEGRATION_DIR = AnyPath(EOPF_CPM_PATH) / "../tests/data/integration/"
ZARR_TMP_DIR = INTEGRATION_DIR / "tmp_zarr"

# Initialize the Test logger
TEST_LOGGER = get_test_logger()

# Get the default test products
DEFAULT_TEST_PRODUCTS_LIST = get_test_products_list()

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
    if item.path.basename not in set(EXCEPTED_MAPPINGS)
]

marked_products = []  # pytest ... -m "S01" / "S02" / "S03"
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
    mapping_content = EOPFMappingFactory().get_mapping(
        product_type=product_type,
        processing_version=processing_version,
    )
    return mapping_content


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
                return test_product  # Return the first product that matches the given mapping_content
    else:
        test_products: list[AnyPath] = list()
        for product in test_products_list:
            if EOPFMappingFactory().guess_can_read(mapping_content, product):
                test_products.extend(product)
        return test_products  # Return all products that matches the given mapping_content

    return None  # No product was found


def save_eop_to_zarr(
    eop: EOProduct,
    product_type: str,
) -> AnyPath:
    """
    Save the received EOProduct to ZARR storage format and return its AnyPath.
    """
    # Save to ZARR
    zarr_name = f"{product_type}_test_product_{eop.name}"
    write_store = EOZarrStore(ZARR_TMP_DIR)
    write_store.open(mode=OpeningMode.CREATE_OVERWRITE)
    write_store[zarr_name] = eop
    write_store.close()
    zarr_product = write_store.url / zarr_name

    if not zarr_product.suffixes:
        zarr_product = write_store.url / zarr_name + write_store.EXTENSION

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


def compare_conversion_performance(product_name: str, zarr_product: AnyPath, conversion_time: float) -> bool | None:
    """
    Check if the newly created zarr is comparable to previous zarr product, comparing:
        - file size (in number of bytes)
        - number of sub-files in the zarr
        - conversion time (in seconds)

    Parameters
    ----------
    product_name: str
        Name of the product (used to find reference performances)
    zarr_product: AnyPath
        Path to the converted Zarr product
    conversion_time: float
        Measured time for the conversion

    Returns
    -------
    None

    Raises
    ------
    ValueError
        If a performance is worse than before, with a 10% margin
    """
    zarr_size = zarr_product.get_size()
    nb_files = zarr_product.get_number_of_files()

    ref_json_path = INTEGRATION_DIR / "ref_performances.json"
    with open(str(ref_json_path), "r") as ref_file:
        ref_dict_dict = json.load(ref_file)
        product_ref_dict = ref_dict_dict.get(product_name)

    # Check if product has a ref size
    if product_ref_dict is None:
        product_ref_dict = {
            product_name: {"zarr_size": zarr_size, "nb_files": nb_files, "conversion_time": conversion_time},
        }
        raise ValueError(
            "Missing product ref performances json (located here: eopf-cpm/tests/data/integration/"
            f"ref_performances.json). Add the following: {product_ref_dict}",
        )

    ref_size = product_ref_dict["zarr_size"]
    # Check if new product size is less than 110% of original size
    if not zarr_size < ref_size * 1.1:
        raise ValueError(
            f"File size changed too much. Previous file size was {ref_size/1e6} MB, new size " f"is {zarr_size/1e6}MB.",
        )

    ref_nb_files = product_ref_dict["nb_files"]
    # Check if new product has less than 110% of original number of files
    if not nb_files < ref_nb_files * 1.1:
        raise ValueError(
            f"Number of sub-files changed too much. Previous file had {ref_nb_files} sub-files, "
            f"new file has {nb_files} files.",
        )

    ref_conversion_time = product_ref_dict["conversion_time"]
    # Check if new product doesn't take more than 110% of original conversion time + 5 seconds
    if not conversion_time < ref_conversion_time * 1.1 + 5:
        raise ValueError(
            f"Conversion time is longer than before. It previously took {ref_conversion_time} "
            f"seconds, it now takes {conversion_time} seconds.",
        )

    # raise RuntimeError(  # tmp workaround to print perfs in CI, to be removed
    #     f"Product: {product_name}\n" f"Size: {zarr_size}\n" f"Files: {nb_files}\n" f"Time: {conversion_time}\n",
    # )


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

    if not test_product:
        msg = (
            f"For product type: {mapping_content['recognition']['product_type']}, "
            f"processing version: {mapping_content['recognition']['processing_version']} "
            f"there is no product in test_products_list "
        )
        raise RuntimeError(msg)

    # Test product loading
    eoProduct = EOSafeStore(test_product, mask_and_scale=False).load()

    # # Check if model is valid against pydantic model
    # try:
    #     eoProduct.validate(validation_mode=ValidationMode.MODEL)
    # except InvalidProductError:
    #     raise Warning("Model is not valid - doesn't block tests for now as models aren't completely integrated yet.")

    # Save the resulted EOProduct into ZARR storage format
    start_time = time.time()
    zarr_product = save_eop_to_zarr(eop=eoProduct, product_type=product_type)
    elapsed_time = time.time()
    conversion_time = elapsed_time - start_time

    assert zarr_product.exists(), "Conversion output was not written"

    # Test ZARR product loading into EOProduct
    z_eoProduct = EOZarrStore(zarr_product, mask_and_scale=False).load()

    # Compare the EOProduct from legacy product loading with EOProduct from ZARR product loading
    assert eoProduct == z_eoProduct

    # Make sure the file size, number of subfiles and conversion didn't change
    compare_conversion_performance(product_type, zarr_product, conversion_time)

    # Delete the zarr product
    zarr_product.rm(recursive=True)
    assert not zarr_product.exists()
