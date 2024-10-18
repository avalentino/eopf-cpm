import logging
import os
import sys
from json import load
from re import match
from typing import Any, Optional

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

DEFAULT_TEST_PRODUCTS_PATHS_PER_TYPE = {"SAFE": "s3://cpm-input/cpm/gitlab_ci_test_data/", "ZARR": ""}

DEFAULT_S3_CONFIG = {
    "key": "7bc728bf78ec4fd59da9a0f1bee8fd0a",  # EDIT WITH YOUR S3 KEY os.environ.get("S3_KEY")
    "secret": "1925a340b4314097bb6e8163b62f3511",  # EDIT WITH YOUR S3 SECRET KEY os.environ.get("S3_SECRET")
    "client_kwargs": {
        "endpoint_url": "https://s3.sbg.perf.cloud.ovh.net/",
        "region_name": "sbg",
    },  # EDIT WITH YOUR CLIENT_KWARGS
}


def list_test_products_per_storage_format(
    test_data_folder: Optional[AnyPath] = None,
    storage_format: str = "SAFE",
) -> list[AnyPath]:
    if test_data_folder is None:
        s3_path = DEFAULT_TEST_PRODUCTS_PATHS_PER_TYPE[storage_format]
        test_data_folder = AnyPath.cast(s3_path, **DEFAULT_S3_CONFIG)

    test_products: list[AnyPath] = test_data_folder.ls()
    return test_products


def get_test_products_per_map(
    test_products_list: list[AnyPath] = None,
    test_data_folder: Optional[AnyPath] = None,
    storage_format: str = "SAFE",
    maps_set: Optional[set[str]] = None,
    maps_filter: Optional[str] = None,
) -> dict[str, list[AnyPath]]:

    if maps_set is None:
        maps_set = EOPFMappingFactory().mapping_set

    if maps_filter is not None:
        tmp_list = []
        for map in maps_set:
            if match(maps_filter, map.product_type):
                tmp_list.append(map)
        filtered_maps_set = set(tmp_list)
    else:
        filtered_maps_set = maps_set

    #
    # test_products_list = list_test_products_per_storage_format(test_data_folder, storage_format)

    products_per_map: dict[str, Any] = dict()

    # map_path is of type MapDescription
    for map_path in filtered_maps_set:
        map_fspath = map_path.path
        with map_fspath.open(mode="r") as map_obj:
            map = load(map_obj)
            map_recognition = map["recognition"]["filename_pattern"]
        products_per_map[map_path] = []
        for product in test_products_list:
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
