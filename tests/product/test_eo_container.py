#
# Copyright (C) 2025 ESA
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
from copy import copy
from unittest.mock import patch

import numpy as np
import pytest
from lxml import etree
from pytest_lazyfixture import lazy_fixture

from eopf import AnyPath, OpeningMode
from eopf.common.constants import EOPF_CPM_TESTS_PATH
from eopf.exceptions.errors import InvalidProductError
from eopf.product import EOGroup, EOProduct
from eopf.product.eo_container import EOContainer
from eopf.product.eo_variable import EOVariable
from eopf.store.mapping_factory import EOPFMappingFactory
from eopf.store.mapping_manager import EOPFMappingManager, FindFormatter
from eopf.store.safe import EOSafeStore
from tests.product.test_eo_product import EmptyTestStore
from tests.utils import compute_tree_structure

TEST_DATA_FOLDER = AnyPath(EOPF_CPM_TESTS_PATH) / "data/product/eo_container"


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
                    "product:timeliness_category": "NR",
                    "product:timeliness": "PT3H",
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
            "product:timeliness_category": "NR",
            "product:timeliness": "PT3H",
        },
    }
    return cont


@pytest.fixture
def nested_container(product) -> EOContainer:
    cont = EOContainer.create_from_products("test", [product])
    cont.attrs["stac_discovery"] = {
        "properties": {
            "product:type": "S02MSIL1CC",
            "start_datetime": "2021-01-01T01:01:01",
            "end_datetime": "2021-01-01T01:01:01",
            "platform": "S2B",
            "sat:relative_orbit": 128,
            "product:timeliness_category": "NR",
            "product:timeliness": "PT3H",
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
    eocontainer = EOContainer("test", type="S2MSIL1CC")
    eocontainer["test"] = product
    eocontainer["nest"] = container
    assert len(eocontainer) == 2
    assert isinstance(eocontainer["nest"], EOContainer)
    assert isinstance(eocontainer["test"], EOProduct)
    assert eocontainer["test"].product_type != eocontainer.container_type


@pytest.mark.unit
def test_container_is_root(container):
    assert container.is_root


@pytest.mark.unit
def test_container_type(container):
    assert container.container_type == "S02MSIL1C"
    container.container_type = "truc"
    assert container.container_type == "truc"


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
    with pytest.raises(InvalidProductError):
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
                            "product:timeliness_category": "NR",
                            "product:timeliness": "PT3H",
                            "product:type": "S02MSIL1C",
                            "platform": "S2B",
                            "sat:relative_orbit": 128,
                            "start_datetime": "2021-01-01T01:01:01",
                        },
                        "assets": {},
                    },
                    "other_metadata": {"eopf_category": "eoproduct"},
                },
                "coords": [],
            },
            "dims": (),
            "attrs": {
                "other_metadata": {"eopf_category": "eocontainer"},
                "stac_discovery": {
                    "assets": {"product_name": {"href": "product_name"}},
                    "properties": {
                        "end_datetime": "2021-01-01T01:01:01",
                        "product:timeliness_category": "NR",
                        "product:timeliness": "PT3H",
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
    assert isinstance(nested_container["twice/produ"], EOProduct)
    assert "sub" in nested_container["twice"]
    assert isinstance(nested_container["twice/sub"], EOContainer)
    print(nested_container.tree())


@pytest.mark.unit
@pytest.mark.parametrize(
    "product_path",
    [
        (lazy_fixture("S2_MSIL2A")),
    ],
)
def test_load_container(product_path):
    """
    This test checks the creation as per a mapping file of an EOContainer with the following structure:
    EOContainer(S2_MSIL2A)
    └── EOContainer(c2)
        ├── EOProduct (p1)
        │   └── EOGroup(measurements)
        │       └── EOGroup(rasters_60m)
        │           └── EOVariable(b01_60m)
        └── EOProduct (p2)
            └── EOGroup(measurements)
                └── EOGroup(rasters_60m)
                    └── EOVariable(b01_60m)
    """
    # Custom mapping path for testing: S02MSIL2A_PSD14.json
    mp = TEST_DATA_FOLDER / "S02MSIL2A_PSD14.json"
    assert mp.exists() and mp.isfile()
    # Register the mapping file
    mf = EOPFMappingFactory(mapping_path=mp)
    mm = EOPFMappingManager(mf)
    # Create the EOContainer
    ss = EOSafeStore(product_path, mapping_manager=mm)
    eoc = ss.load(name="S2_MSIL2A")
    # Check that the root product 'S2_MSIL2A' is an EOContainer
    # and its eopf_category attribute is set to 'eocontainer'
    assert isinstance(eoc, EOContainer)
    assert eoc.attrs["other_metadata"]["eopf_category"] == "eocontainer"
    # Check that the root product 'S2_MSIL2A' contains only one EOContainer named 'c2',
    # with eopf_category attribute set to 'eocontainer'
    assert len(eoc._prod_dict) == 1
    assert list(eoc._prod_dict.keys())[0] == "c2"
    assert isinstance(eoc["c2"], EOContainer)
    assert eoc["c2"].attrs["other_metadata"]["eopf_category"] == "eocontainer"
    # Check that EOContainer 'c2' contains two EOProduct named 'p1' and 'p2',
    # with eopf_category attribute set to 'eoproduct'
    eoc_c2 = eoc["c2"]
    assert len(eoc_c2._prod_dict) == 2
    assert list(eoc_c2._prod_dict.keys())[0] == "p1"
    assert isinstance(eoc_c2["p1"], EOProduct)
    assert eoc_c2["p1"].attrs["other_metadata"]["eopf_category"] == "eoproduct"
    assert list(eoc_c2._prod_dict.keys())[1] == "p2"
    assert isinstance(eoc_c2["p2"], EOProduct)
    assert eoc_c2["p2"].attrs["other_metadata"]["eopf_category"] == "eoproduct"
    # Check that product 'p1' contains only one EOGroup named 'measurements'
    assert len(eoc_c2["p1"]._groups) == 1 and list(eoc_c2["p1"]._groups.keys())[0] == "measurements"
    assert isinstance(eoc_c2["p1"].measurements, EOGroup)
    # Check that product 'p2' contains only one EOGroup named 'measurements'
    assert len(eoc_c2["p2"]._groups) == 1 and list(eoc_c2["p2"]._groups.keys())[0] == "measurements"
    assert isinstance(eoc_c2["p2"].measurements, EOGroup)
    # Check that both EOProduct 'p1' and 'p2' contain each one EOVariable named 'b01_60m',
    # in the 'rasters_60m' EOGroup from 'measurements'
    assert isinstance(eoc_c2["p1"].measurements["rasters_60m"], EOGroup)
    assert isinstance(eoc_c2["p1"].measurements["rasters_60m"]["b01_60m"], EOVariable)
    assert isinstance(eoc_c2["p2"].measurements["rasters_60m"], EOGroup)
    assert isinstance(eoc_c2["p2"].measurements["rasters_60m"]["b01_60m"], EOVariable)
    # Check that the two EOVariable named 'b01_60m' have different content
    eov_p1 = eoc_c2["p1"].measurements["rasters_60m"]["b01_60m"]
    eov_p2 = eoc_c2["p2"].measurements["rasters_60m"]["b01_60m"]
    assert str(eov_p1._repr_html_) != str(eov_p2._repr_html_)


@pytest.mark.unit
def test_eocontainer_name(container):
    assert container.name == "test"
    container.name = "test_product"
    assert container.name == "test_product"
    container.name = "test"
