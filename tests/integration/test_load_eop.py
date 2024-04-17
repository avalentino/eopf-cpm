import pytest
from utils import get_legacy_products_per_map

from eopf.common.file_utils import AnyPath
from eopf.product import EOProduct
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
        assert isinstance(eop, EOProduct)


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
        assert isinstance(eop, EOProduct)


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
        assert isinstance(eop, EOProduct)
