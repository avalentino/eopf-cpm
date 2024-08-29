from copy import copy
from unittest.mock import patch

import numpy as np
import pytest
from lxml import etree

from eopf import OpeningMode
from eopf.exceptions.errors import StoreMissingAttr
from eopf.product import EOGroup, EOProduct
from eopf.product.eo_container import EOContainer
from eopf.product.eo_variable import EOVariable
from eopf.store.mapping_manager import FindFormatter
from tests.product.test_eo_product import EmptyTestStore
from tests.utils import compute_tree_structure


@pytest.fixture
def product() -> EOProduct:
    with patch.object(FindFormatter, "format", return_value="test"):
        with EmptyTestStore(url="").open(mode=OpeningMode.CREATE) as st:

            product: EOProduct = st.load("product_name")

            product["measurements/group1"] = EOGroup(
                "measurements/group1",
                dims=("c1", "c2", "group2"),
            )
            product["group0"] = EOGroup("group0")
            product.product_type = "S02MSIL1C"
            product.measurements["group1"]["variable_a"] = EOVariable("variable_a")

            product["measurements/group1/group2/variable_b"] = EOVariable("group2/variable_b")
            product["measurements/group1"]["group2"]["/measurements/group1/group2/variable_c"] = EOVariable(
                "/measurements/group1/group2/variable_c",
                np.array([[1, 2, 3], [4, 5, 6]]),
                dims=("c1", "c2"),
            )
            product.measurements.group1.group2.assign_dims(["c1"])

            product.measurements["group3/variable_e"] = EOVariable(
                "group3/variable_e",
                attrs={"long_name": "some long name"},
            )
            product.measurements["group3/sgroup3/variable_f"] = EOVariable("group3/sgroup3/variable_f")

            product["measurements/group1/group2/variable_d"] = EOVariable(
                "measurements/group1/group2/variable_d",
                [[1, 2, 3, 4], [5, 7, 4, 8]],
            )

            product["measurements"]["group1"]["group2b"] = EOGroup()
            product.measurements["group1"]["/measurements/group1/group2b/group3"] = EOGroup(
                "/measurements/group1/group2b/group3",
            )
            product["measurements/group1/group2b/group3b"] = EOGroup()

            product.attrs["stac_discovery"] = {
                "properties": {
                    "product:type": "S02MSIL1C",
                    "start_datetime": "2021-01-01T01:01:01",
                    "end_datetime": "2021-01-01T01:01:01",
                    "platform": "S2B",
                    "sat:relative_orbit": 128,
                    "product:timeline": "NR",
                },
            }
    return product


@pytest.fixture
def container(product) -> EOContainer:
    cont = EOContainer.create_from_products("test", [product])
    cont.attrs["stac_discovery"] = {
        "properties": {
            "product:type": "S02MSIL1C",
            "start_datetime": "2021-01-01T01:01:01",
            "end_datetime": "2021-01-01T01:01:01",
            "platform": "S2B",
            "sat:relative_orbit": 128,
            "product:timeline": "NR",
        },
    }
    return cont


@pytest.fixture
def nested_container(product) -> EOContainer:
    cont = EOContainer.create_from_products("test", [product])
    cont.attrs["stac_discovery"] = {
        "properties": {
            "product:type": "S02MSIL1C",
            "start_datetime": "2021-01-01T01:01:01",
            "end_datetime": "2021-01-01T01:01:01",
            "platform": "S2B",
            "sat:relative_orbit": 128,
            "product:timeline": "NR",
        },
    }
    nest_cont = EOContainer("nested", attrs={"stac_discovery": {"properties": {"product:type": "S02MSIL1C"}}})
    nest_twice = EOContainer("nested_twice", attrs={"stac_discovery": {"properties": {"product:type": "S02MSIL1C"}}})
    nest_cont["sub"] = cont
    nest_cont["produ"] = product
    nest_twice["twice"] = nest_cont
    return nest_twice


@pytest.mark.unit
def test_empty_container():
    eocontainer = EOContainer("test")
    print(eocontainer.attrs)
    assert EOContainer.is_container(eocontainer)
    del eocontainer


@pytest.mark.unit
def test_add_product_container(product, container):
    with pytest.raises(NotImplementedError):
        eocontainer = EOContainer("test")
        eocontainer["test"] = "string"
    eocontainer = EOContainer("test")
    eocontainer["test"] = product
    eocontainer["nest"] = container
    assert len(eocontainer) == 2
    assert isinstance(eocontainer["nest"], EOContainer)
    assert isinstance(eocontainer["test"], EOProduct)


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
    assert container.get_default_file_name_no_extension().startswith("S02MSIL1C_20210101T010101_0000_B128_T")
    assert container.get_default_file_name_no_extension(mission_specific="T248").endswith("_T248")
    container.mission_specific = "T248"
    assert container.get_default_file_name_no_extension().endswith("_T248")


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
    attr = container.attrs
    attr.update(test_dict)
    assert attr == container.attrs


@pytest.mark.unit
def test_set_product(container):
    new_prod = EOProduct("testbis", attrs={"stac_discovery": {"properties": {"product:type": "S02MSIL1C"}}})
    container["group1c"] = new_prod
    assert container["group1c"] == new_prod


@pytest.mark.unit
def test_delitem(container):
    print(container.attrs)
    prod = container["product_name"]
    del container["product_name"]
    assert prod is not None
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
                            "variable_b": {"dims": (), "attrs": {"dimensions": ()}, "coords": []},
                            "variable_c": {"dims": ("c1", "c2"), "attrs": {"dimensions": ("c1", "c2")}, "coords": []},
                            "variable_d": {
                                "dims": ("dim_0", "dim_1"),
                                "attrs": {"dimensions": ("dim_0", "dim_1")},
                                "coords": [],
                            },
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
                        "variable_a": {"dims": (), "attrs": {"dimensions": ()}, "coords": []},
                        "dims": (),
                        "attrs": {},
                        "coords": [],
                    },
                    "group3": {
                        "sgroup3": {
                            "variable_f": {"dims": (), "attrs": {"dimensions": ()}, "coords": []},
                            "dims": (),
                            "attrs": {},
                            "coords": [],
                        },
                        "variable_e": {
                            "dims": (),
                            "attrs": {"dimensions": (), "long_name": "some long name"},
                            "coords": [],
                        },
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
                            "product:timeline": "NR",
                            "product:type": "S02MSIL1C",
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
                "other_metadata": {"eopf:category": "eocontainer"},
                "stac_discovery": {
                    "links": ["product_name"],
                    "properties": {
                        "end_datetime": "2021-01-01T01:01:01",
                        "product:timeline": "NR",
                        "product:type": "S02MSIL1C",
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


@pytest.mark.unit
def test_nested_container(nested_container):
    assert "twice" in nested_container
    assert isinstance(nested_container["twice"], EOContainer)
    assert "produ" in nested_container["twice"]
    assert isinstance(nested_container["twice"]["produ"], EOProduct)
    assert "sub" in nested_container["twice"]
    assert isinstance(nested_container["twice"]["sub"], EOContainer)
    print(nested_container.tree())
