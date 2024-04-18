import os
from json import load
from re import match
from typing import Any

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
