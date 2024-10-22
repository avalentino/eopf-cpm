import logging
import os
import sys
from json import load
from re import match
from typing import Any, Optional, Union

from eopf.common.file_utils import AnyPath
from eopf.store.mapping_factory import EOPFMappingFactory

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

STORAGE_FORMAT = {"SAFE": "SAFE", "ZARR": "ZARR"}

# not supported
EXCEPTED_SUFFIXES = [".tar", ".gz"]

DEFAULT_S3_CONFIG = {
    "key": "7bc728bf78ec4fd59da9a0f1bee8fd0a",  # EDIT WITH YOUR S3 KEY os.environ.get("S3_KEY")
    "secret": "1925a340b4314097bb6e8163b62f3511",  # EDIT WITH YOUR S3 SECRET KEY os.environ.get("S3_SECRET")
    "client_kwargs": {
        "endpoint_url": "https://s3.sbg.perf.cloud.ovh.net/",
        "region_name": "sbg",
    },  # EDIT WITH YOUR CLIENT_KWARGS
}

DEFAULT_S3_TEST_PRODUCTS_PATHS = [AnyPath.cast("s3://cpm-input/cpm/s01/", **DEFAULT_S3_CONFIG), 
                               AnyPath.cast("s3://cpm-input/cpm/s02/", **DEFAULT_S3_CONFIG), 
                               AnyPath.cast("s3://cpm-input/cpm/s03/", **DEFAULT_S3_CONFIG)]

def get_test_products_list(
    test_data_folder: Optional[Union[AnyPath, list[AnyPath]]] = None,
) -> list[AnyPath]:
    if test_data_folder is None:
        test_data_folder = DEFAULT_S3_TEST_PRODUCTS_PATHS
    if isinstance(test_data_folder, AnyPath):
        test_products: list[AnyPath] = test_data_folder.ls()
    else:
        test_products: list[AnyPath] = list()
        for product_list in test_data_folder:
            test_products.extend(product_list.ls())
    
    # exclude products with the suffixes in EXCEPTED_SUFFIXES
    test_products = [test_product for test_product in test_products 
                     if set(test_product.suffixes).isdisjoint(set(EXCEPTED_SUFFIXES))]
    return test_products


def get_test_products_per_map(
    test_data_folder: Optional[AnyPath] = None,
    product_type: str = "SAFE",
    maps_set: Optional[set[str]] = None,
    maps_filter: Optional[str] = None,
) -> dict[str, list[AnyPath]]:

    if maps_set is None:
        maps_set = EOPFMappingFactory().mapping_set

    if maps_filter is not None:
        tmp_list = []
        for map in maps_set:
            if match(maps_filter, map):
                tmp_list.append(map)
        filtered_maps_set = set(tmp_list)
    else:
        filtered_maps_set = maps_set

    test_products = get_test_products_list(test_data_folder)
    products_per_map: dict[str, Any] = dict()

    for map_path in filtered_maps_set:
        map_fspath = AnyPath(map_path)
        with map_fspath.open(mode="r") as map_obj:
            map = load(map_obj)
            map_recognition = map["recognition"]["filename_pattern"]
        products_per_map[map_path] = []
        for product in test_products:
            product_name = product.basename
            if match(map_recognition, product_name):
                products_per_map[map_path].append(product)

    return products_per_map


def get_legacy_products() -> list[AnyPath]:
    test_folder_path = os.environ.get("TEST_DATA_FOLDER")
    test_folder_fspath = AnyPath.cast(test_folder_path)

    legacy_products: list[AnyPath] = test_folder_fspath.ls()
    return legacy_products


def get_legacy_products_per_map() -> dict[str, list[AnyPath]]:

    legacy_products = get_legacy_products()

    legacy_products_per_map: dict[str, Any] = dict()
    maps_set = EOPFMappingFactory().mapping_set
    for map_path in maps_set:
        map_fspath = AnyPath(map_path)
        with map_fspath.open(mode="r") as map_obj:
            map = load(map_obj)
            map_recognition = map["recognition"]["filename_pattern"]
        legacy_products_per_map[map_path] = []
        for product in legacy_products:
            product_name = product.basename
            if match(map_recognition, product_name):
                legacy_products_per_map[map_path].append(product)
        if len(legacy_products_per_map[map_path]) == 0:
            excepted = False
            for excepted_map in EXCEPTED_MAPPINGS:
                if excepted_map in map_path:
                    excepted = True
            if excepted is False:
                assert False, f"for {map_path} there is no product in TEST_DATA_FOLDER"

    return legacy_products_per_map


# Create a test logger
def get_test_logger() -> logging.Logger:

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

    return logger

# Get a test product as per the provided mapping content
def get_test_product(
    test_products_list: list[AnyPath],
    mapping_content: dict[str, Any], # MappingContentType
) -> AnyPath | None:
    for product in test_products_list:
        if EOPFMappingFactory().guess_can_read(mapping_content, product):
            return product # Return the first product that matches the given mmapping_content
    return None # Return None if no product matches the condition
