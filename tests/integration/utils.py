import os
from json import load
from pprint import pprint
from re import match
from typing import Any

from eopf.common.file_utils import AnyPath
from eopf.store.mapping_factory import EOPFMappingFactory


def get_legacy_products() -> list[AnyPath]:
    test_folder_path = os.environ.get("TEST_DATA_FOLDER")
    test_folder_fspath = AnyPath(test_folder_path)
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
            print(f"for {map_path} the is no product in test data folder")
            assert False

    return legacy_products_per_map


pprint(get_legacy_products_per_map())
