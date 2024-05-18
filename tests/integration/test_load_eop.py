from typing import Optional

import pytest
from utils import get_legacy_products_per_map, get_test_products_per_map

from eopf.common.file_utils import AnyPath
from eopf.product import EOProduct
from eopf.product.eo_variable import EOVariable
from eopf.store.mapping_manager import EOPFMappingManager
from eopf.store.safe import EOSafeStore


@pytest.mark.integration
def test_load_safe_products_s1():
    legacy_products_per_map = get_legacy_products_per_map()
    for map, products in legacy_products_per_map.items():
        if len(products) == 0:
            continue

        map_name = AnyPath(map).basename
        if not map_name.startswith("S01"):
            continue

        product = products[0]
        print(map, product)
        ss = EOSafeStore(product)
        eop = ss.load()
        assert isinstance(eop, EOProduct), f"Can not load product for {map_name}"

        mapping, _ = EOPFMappingManager().parse_mapping(product)
        for eo_obj_description in mapping["data_mapping"]:
            eo_obj_target_path: str = eo_obj_description["target_path"]
            if not eo_obj_target_path.startswith("attrs:") and not eo_obj_target_path.startswith("coords:"):
                try:
                    eovar = eop[eo_obj_target_path]
                    assert isinstance(eovar, EOVariable), f"{eo_obj_target_path} is missing"
                except Exception as err:
                    if "is_optional" in eo_obj_description and eo_obj_description["is_optional"] is True:
                        continue
                    else:
                        assert False, f"{eo_obj_target_path} is missing from {product._path}: {err}"


@pytest.mark.integration
def test_load_safe_products_s2():
    legacy_products_per_map = get_legacy_products_per_map()
    for map, products in legacy_products_per_map.items():
        if len(products) == 0:
            continue

        map_name = AnyPath(map).basename
        if not map_name.startswith("S02"):
            continue

        product = products[0]
        print(map, product)
        ss = EOSafeStore(product)
        eop = ss.load()
        assert isinstance(eop, EOProduct), f"Can not load product for {map_name}"

        mapping, _ = EOPFMappingManager().parse_mapping(product)
        for eo_obj_description in mapping["data_mapping"]:
            eo_obj_target_path: str = eo_obj_description["target_path"]
            if not eo_obj_target_path.startswith("attrs:") and not eo_obj_target_path.startswith("coords:"):
                try:
                    eovar = eop[eo_obj_target_path]
                    assert isinstance(eovar, EOVariable), f"{eo_obj_target_path} is missing"
                except Exception as err:
                    if "is_optional" in eo_obj_description and eo_obj_description["is_optional"] is True:
                        continue
                    else:
                        assert False, f"{eo_obj_target_path} is missing from {product._path}: {err}"


@pytest.mark.integration
def test_load_zarr_products_s2():
    legacy_products_per_map = get_legacy_products_per_map()
    for map, products in legacy_products_per_map.items():
        if len(products) == 0:
            continue

        map_name = AnyPath(map).basename
        if not map_name.startswith("S02"):
            continue

        product = products[0]
        print(map, product)
        ss = EOSafeStore(product)
        eop = ss.load()
        assert isinstance(eop, EOProduct), f"Can not load product for {map_name}"

        mapping, _ = EOPFMappingManager().parse_mapping(product)
        for eo_obj_description in mapping["data_mapping"]:
            eo_obj_target_path: str = eo_obj_description["target_path"]
            if not eo_obj_target_path.startswith("attrs:") and not eo_obj_target_path.startswith("coords:"):
                try:
                    eovar = eop[eo_obj_target_path]
                    assert isinstance(eovar, EOVariable), f"{eo_obj_target_path} is missing"
                except Exception as err:
                    if "is_optional" in eo_obj_description and eo_obj_description["is_optional"] is True:
                        continue
                    else:
                        assert False, f"{eo_obj_target_path} is missing from {product._path}: {err}"


@pytest.mark.integration
def test_load_safe_products_s3():
    legacy_products_per_map = get_legacy_products_per_map()
    for map, products in legacy_products_per_map.items():
        if len(products) == 0:
            continue

        map_name = AnyPath(map).basename
        if not map_name.startswith("S03"):
            continue

        product = products[0]
        print(map, product)
        ss = EOSafeStore(product)
        eop = ss.load()
        assert isinstance(eop, EOProduct), f"Can not load product for {map_name}"

        mapping, _ = EOPFMappingManager().parse_mapping(product)
        for eo_obj_description in mapping["data_mapping"]:
            eo_obj_target_path: str = eo_obj_description["target_path"]
            if not eo_obj_target_path.startswith("attrs:") and not eo_obj_target_path.startswith("coords:"):
                try:
                    eovar = eop[eo_obj_target_path]
                    assert isinstance(eovar, EOVariable), f"{eo_obj_target_path} is missing"
                except Exception as err:
                    if "is_optional" in eo_obj_description and eo_obj_description["is_optional"] is True:
                        continue
                    else:
                        assert False, f"{eo_obj_target_path} is missing from {product._path}: {err}"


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


@pytest.mark.integration
@pytest.mark.need_files
@pytest.mark.parametrize(
    "test_data_folder, product_type, maps_set, maps_filter, assert_on_missing_products, test_one_product",
    [
        (None, "SAFE", None, ".*S02MSIL1C.*", False, True),
    ],
)
def test_load_eop(
    test_data_folder: Optional[AnyPath],
    product_type: str,
    maps_set: Optional[set[str]],
    maps_filter: Optional[str],
    assert_on_missing_products: bool,
    test_one_product: bool,
):

    test_products_per_map = get_test_products_per_map(test_data_folder, product_type, maps_set, maps_filter)
    for map_path, products in test_products_per_map.items():
        if len(products) == 0:
            excepted = False
            for excepted_map in EXCEPTED_MAPPINGS:
                if excepted_map in map_path:
                    excepted = True
            if excepted is False and assert_on_missing_products is True:
                assert False, f"for {map_path} there is no product in {test_data_folder}"

    for map_path, products in test_products_per_map.items():
        map_name = AnyPath(map_path).basename
        product = products[0]
        breakpoint()
        print(map, product)
        ss = EOSafeStore(product)
        eop = ss.load()
        assert isinstance(eop, EOProduct), f"Can not load product for {map_name}"

        mapping, _ = EOPFMappingManager().parse_mapping(product)
        for eo_obj_description in mapping["data_mapping"]:
            eo_obj_target_path: str = eo_obj_description["target_path"]
            if not eo_obj_target_path.startswith("attrs:") and not eo_obj_target_path.startswith("coords:"):
                try:
                    eovar = eop[eo_obj_target_path]
                    assert isinstance(eovar, EOVariable), f"{eo_obj_target_path} is missing"
                except Exception as err:
                    if "is_optional" in eo_obj_description and eo_obj_description["is_optional"] is True:
                        continue
                    else:
                        assert False, f"{eo_obj_target_path} is missing from {product._path}: {err}"
