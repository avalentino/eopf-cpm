import os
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

PRODUCT_TYPE = {"SAFE": "SAFE", "ZARR": "ZARR"}

DEFAULT_TEST_PRODUCTS_PATHS_PER_TYPE = {"SAFE": "s3://cpm-input/cpm/gitlab_ci_test_data/", "ZARR": ""}

DEFAULT_S3_CONFIG = {
    "key": os.environ.get("S3_KEY"),  # EDIT WITH YOUR S3 KEY
    "secret": os.environ.get("S3_SECRET"),  # EDIT WITH YOUR S3 SECRET KEY
    "client_kwargs": {
        "endpoint_url": "https://s3.sbg.perf.cloud.ovh.net/",
        "region_name": "sbg",
    },  # EDIT WITH YOUR CLIENT_KWARGS
}


def list_test_products_per_product_type(
    test_data_folder: Optional[AnyPath] = None,
    product_type: str = "SAFE",
) -> list[AnyPath]:
    if test_data_folder is None:
        s3_path = DEFAULT_TEST_PRODUCTS_PATHS_PER_TYPE[product_type]
        test_data_folder = AnyPath.cast(s3_path, **DEFAULT_S3_CONFIG)

    test_products: list[AnyPath] = test_data_folder.ls()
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

    test_products = list_test_products_per_product_type(test_data_folder, product_type)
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
