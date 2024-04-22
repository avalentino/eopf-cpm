from copy import copy

import pytest
from lxml import etree

from eopf.exceptions.errors import StoreMissingAttr
from eopf.product import EOGroup, EOProduct
from eopf.product.eo_container import EOContainer
from tests.utils import compute_tree_structure
from .test_eo_product import product


@pytest.fixture
def container(product) -> EOContainer:
    return EOContainer.create_from_products("test", [product])


@pytest.mark.unit
def test_empty_container():
    eocontainer = EOContainer("test")
    del eocontainer


@pytest.mark.unit
def test_add_product_container(product):
    with pytest.raises(TypeError):
        eocontainer = EOContainer("test")
        eocontainer["test"] = "string"
    eocontainer = EOContainer("test")
    eocontainer["test"] = product


@pytest.mark.unit
def test_container_is_root(container):
    assert container.is_root


@pytest.mark.unit
def test_browse_product_in_container(container):
    assert len(container) == 1
    assert "product_name" in container

    with pytest.raises(KeyError):
        container["prod2"]


@pytest.mark.unit
def test_get_getattr(container, product):
    print(container.attrs)
    assert (
        container.attrs["stac_discovery"]["properties"]["platform"]
        == product.attrs["stac_discovery"]["properties"]["platform"]
    )


@pytest.mark.unit
def test_get_default_file_name_no_extension(container):
    print(container.attrs)
    print(container.get_default_file_name_no_extension())
    assert container.get_default_file_name_no_extension().startswith("S02MSIL1C_20210101T010101_0000_B128_T")


@pytest.mark.unit
def test_get_default_file_name_no_extension_error_case(container):
    new_cont = EOContainer("test", attrs=copy(container.attrs).pop("stac_discovery"))
    with pytest.raises(StoreMissingAttr):
        new_cont.get_default_file_name_no_extension()


@pytest.mark.unit
def test_invalids_add(container, product):
    with pytest.raises(KeyError):
        container[""] = product
    with pytest.raises(KeyError):
        container[""] = product


@pytest.mark.unit
def test_attributes_update(container):
    test_dict = {"a": 344, "b/c": None, "b": EOGroup}
    test_dict.update(container._category_attr)
    attr = container.attrs
    attr.update(test_dict)
    assert test_dict == container.attrs


@pytest.mark.unit
def test_set_product(container):
    new_prod = EOProduct("testbis")
    container["group1c"] = new_prod
    assert container["group1c"] == new_prod


@pytest.mark.unit
def test_delitem(container):
    del container["product_name"]
    with pytest.raises(KeyError):
        del container["product_name"]
    with pytest.raises(KeyError):
        del container["unknonwn"]


@pytest.mark.unit
def test_hierarchy_html(container: EOContainer):
    tree = etree.HTML(container._repr_html_())
    print(container._repr_html_())
    tree_structure = compute_tree_structure(tree)
    result_structure = {
        "test": {
            "product_name": {
                "measurements": {
                    "group1": {
                        "group2": {
                            "variable_b": {"dims": (), "attrs": {}, "coords": []},
                            "variable_c": {"dims": ("c1", "c2"), "attrs": {}, "coords": []},
                            "variable_d": {"dims": ("dim_0", "dim_1"), "attrs": {}, "coords": []},
                            "dims": (),
                            "attrs": {},
                            "coords": [],
                        },
                        "group2b": {
                            "group3": {"dims": (), "attrs": {}, "coords": []},
                            "group3b": {"dims": (), "attrs": {}, "coords": []},
                            "dims": (),
                            "attrs": {},
                            "coords": [],
                        },
                        "variable_a": {"dims": (), "attrs": {}, "coords": []},
                        "dims": (),
                        "attrs": {},
                        "coords": [],
                    },
                    "group3": {
                        "sgroup3": {
                            "variable_f": {"dims": (), "attrs": {}, "coords": []},
                            "dims": (),
                            "attrs": {},
                            "coords": [],
                        },
                        "variable_e": {"dims": (), "attrs": {"long_name": "some long name"}, "coords": []},
                        "dims": (),
                        "attrs": {},
                        "coords": [],
                    },
                    "dims": (),
                    "attrs": {},
                    "coords": [],
                },
                "group0": {"dims": (), "attrs": {}, "coords": []},
                "dims": (),
                "attrs": {
                    "stac_discovery": {
                        "properties": {
                            "end_datetime": "2021-01-01T01:01:01",
                            "eopf:timeline": "NR",
                            "eopf:type": "S02MSIL1C",
                            "platform": "S2B",
                            "sat:relative_orbit": 128,
                            "start_datetime": "2021-01-01T01:01:01",
                        },
                    },
                },
                "coords": [],
            },
            "dims": (),
            "attrs": {
                "stac_discovery": {
                    "properties": {
                        "end_datetime": "2021-01-01T01:01:01",
                        "eopf:category": "eocontainer",
                        "eopf:timeline": "NR",
                        "eopf:type": "S02MSIL1C",
                        "platform": "S2B",
                        "sat:relative_orbit": 128,
                        "start_datetime": "2021-01-01T01:01:01",
                    },
                },
            },
            "coords": [],
        },
    }

    print(tree_structure)
    print("-------------------------------------------------------------")
    print(result_structure)
    assert tree_structure == result_structure
