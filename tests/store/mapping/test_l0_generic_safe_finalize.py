# Test for recursive_update
import pytest

from eopf import EOContainer, EOProduct
from eopf.common.file_utils import AnyPath
from eopf.store.mapping.L0 import (
    L0GenericSafeFinalize,
    recursive_complete_dict,
    recursive_copy_attrs_to_products,
)
from eopf.store.mapping_manager import EOPFMappingManager


@pytest.mark.unit
def test_recursive_update():
    d1 = {
        "other_metadata": {"a1": 1},
        "properties": {"b": 2},
        "normal_key": "old_value",
    }
    d2 = {
        "other_metadata": {"a1": 2, "a2": 3},
        "properties": {"b": 3},
        "normal_key": "new_value",
        "new_key": "new_value",
    }
    recursive_complete_dict(d1, d2)
    assert d1["other_metadata"]["a1"] == 1  # keep existing
    assert d1["other_metadata"]["a2"] == 3  # add new value
    assert d1["properties"]["b"] == 2  # keep existing
    assert d1["normal_key"] == "old_value"
    assert d1["new_key"] == "new_value"


# Test for recursive_copy_attrs_to_products
@pytest.mark.unit
def test_recursive_copy_attrs_to_products():
    reference_dict = {"key1": "value1", "key2": {"subkey": "subvalue"}}
    product = EOProduct("p")
    product.attrs = {"key1": "old_value"}
    container = EOContainer("c")
    container["child"] = product
    container.attrs = reference_dict
    recursive_copy_attrs_to_products(container, container.attrs)
    assert product.attrs["key1"] == "old_value"
    assert product.attrs["key2"]["subkey"] == "subvalue"


# Test for adding new keys
@pytest.mark.unit
def test_recursive_update_new_keys():
    d1 = {"existing_key": "existing_value"}
    d2 = {"new_key": "new_value"}
    recursive_complete_dict(d1, d2)
    assert d1["existing_key"] == "existing_value"
    assert d1["new_key"] == "new_value"


# Test for nested dictionaries
@pytest.mark.unit
def test_recursive_update_nested_dicts():
    d1 = {"nested": {"key": "old_value"}}
    d2 = {"nested": {"key": "new_value", "new_key": "new_value"}}
    recursive_complete_dict(d1, d2)
    assert d1["nested"]["key"] == "old_value"
    assert "new_key" not in d1["nested"]  # not added because nested is not replaced

    d1 = {"stac_discovery": {"properties": {"key": "old_value"}}}
    d2 = {"stac_discovery": {"properties": {"key": "new_value", "new_key": "new_value"}}}
    recursive_complete_dict(d1, d2)
    assert d1["stac_discovery"]["properties"]["key"] == "old_value"
    assert d1["stac_discovery"]["properties"]["new_key"] == "new_value"  # added because correspond to path to update


# Test for EOContainer with multiple EOProducts
@pytest.mark.unit
def test_recursive_copy_attrs_to_products_multiple():
    reference_dict = {"key1": "value1"}
    product1 = EOProduct("p1", attrs={"key1": "old_value1"})
    product2 = EOProduct("p2", attrs={"key2": "old_value2"})
    container = EOContainer("c")
    container["p1"] = product1
    container["p2"] = product2
    recursive_copy_attrs_to_products(container, reference_dict)
    assert product1.attrs == {
        "key1": "old_value1",
        "other_metadata": {"eopf_category": "eoproduct"},
        "stac_discovery": {"assets": {}},
    }
    assert product2.attrs == {
        "key1": "value1",
        "key2": "old_value2",
        "other_metadata": {"eopf_category": "eoproduct"},
        "stac_discovery": {"assets": {}},
    }


@pytest.mark.unit
def test_finalize_class_l0_generic_safe_finalize():
    product11 = EOProduct("p11", attrs={"other_metadata": {"a11": "v11"}})
    product12 = EOProduct("p12", attrs={"other_metadata": {"a12": "v12"}})
    product21 = EOProduct("p21", attrs={"other_metadata": {"a21": "v21"}})
    product22 = EOProduct("p22", attrs={"other_metadata": {"a22": "v22"}})
    container = EOContainer("c")
    container.attrs = {"other_metadata": {"common": True}, "stac_discovery": {"properties": {"stac1": 1}}}
    container["c1"] = EOContainer("c1")
    container["c2"] = EOContainer("c2")
    container["c1"]["p11"] = product11
    container["c1"]["p12"] = product12
    container["c2"]["p21"] = product21
    container["c2"]["p22"] = product22

    url = AnyPath("some/fake/path")
    mapping = {"key": "value"}
    mapping_manager = EOPFMappingManager()

    product_finalizer = L0GenericSafeFinalize()
    product_finalizer.finalize_container(container, url, mapping, mapping_manager)

    assert container["c1"].attrs["other_metadata"] == {"common": True, "eopf_category": "eocontainer"}
    assert container["c2"].attrs["other_metadata"] == {"common": True, "eopf_category": "eocontainer"}
    assert container["c1"].attrs["stac_discovery"]["properties"] == {"stac1": 1}
    assert container["c2"].attrs["stac_discovery"]["properties"] == {"stac1": 1}

    assert container["c1"]["p11"].attrs == {
        "other_metadata": {"common": True, "a11": "v11", "eopf_category": "eoproduct"},
        "stac_discovery": {"assets": {}, "properties": {"stac1": 1}},
    }
    assert container["c1"]["p12"].attrs == {
        "other_metadata": {"common": True, "a12": "v12", "eopf_category": "eoproduct"},
        "stac_discovery": {"assets": {}, "properties": {"stac1": 1}},
    }
    assert container["c2"]["p21"].attrs == {
        "other_metadata": {"common": True, "a21": "v21", "eopf_category": "eoproduct"},
        "stac_discovery": {"assets": {}, "properties": {"stac1": 1}},
    }
    assert container["c2"]["p22"].attrs == {
        "other_metadata": {"common": True, "a22": "v22", "eopf_category": "eoproduct"},
        "stac_discovery": {"assets": {}, "properties": {"stac1": 1}},
    }

    product_finalizer.finalize_product(product11, url, mapping, mapping_manager)
