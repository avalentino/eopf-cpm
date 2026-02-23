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
import json
import os
from copy import copy, deepcopy
from types import MappingProxyType
from typing import Optional, cast
from unittest import TestCase
from unittest.mock import patch

import dask
import numpy as np
import pytest
import xarray
from dask.array import Array
from lxml import etree
from pytest_lazyfixture import lazy_fixture
from xarray.core.datatree import DataTree

from eopf.common.constants import (
    EOPF_CPM_PATH,
    PROCESSING_HISTORY_PROCESSOR_FIELD,
    OpeningMode,
)
from eopf.common.file_utils import AnyPath
from eopf.config import EOConfiguration
from eopf.exceptions.errors import (
    EOObjectMultipleParentError,
    InvalidProductError,
)
from eopf.exceptions.warnings import EOPFDeprecated, NoMappingFile
from eopf.product import EOGroup, EOProduct, EOVariable
from eopf.product.conveniences import init_product
from eopf.product.eo_product_validation import ValidationMode
from eopf.product.utils.eopath_utils import upsplit_eo_path
from eopf.store.mapping_manager import FindFormatter
from eopf.store.zarr import EOZarrStore
from tests.product.test_samples import (
    TEST_EOPRODUCT,
    group_attrs,
    subgroup_attrs,
    variable_attrs,
    variable_with_flags_attrs,
)
from tests.store.empty_test_store import EmptyTestStore
from tests.utils import (
    assert_contain,
    assert_eogroups_distinct_equal,
    assert_eoobject_equal,
    compute_tree_structure,
)

path_g = "/group"
path_subg = "/group/subgroup"
path_v = "/group/variable_with_flags"
path_subv = "/group/subgroup/variable"


@pytest.fixture
def product() -> EOProduct:
    with patch.object(FindFormatter, "format", return_value="test"):
        with EmptyTestStore(url="").open(mode=OpeningMode.CREATE) as st:
            product: EOProduct = st.load("product_name", product_type="S02MSIL1C", processing_version="04.00")

            product.attrs["stac_discovery"] = {
                "properties": {
                    "product:type": "S02MSIL1C",
                    "processing:version": "04.00",
                    "start_datetime": "2021-01-01T01:01:01",
                    "end_datetime": "2021-01-01T01:01:01",
                    "platform": "S2B",
                    "sat:relative_orbit": 128,
                    "product:timeliness_category": "NR",
                    "product:timeliness": "PT3H",
                },
            }

            product["measurements/group1"] = EOGroup(
                "measurements/group1",
                dims=("c1", "c2", "group2"),
            )
            product["group0"] = EOGroup("group0")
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
                    "processing:version": "04.00",
                    "start_datetime": "2021-01-01T01:01:01",
                    "end_datetime": "2021-01-01T01:01:01",
                    "platform": "S2B",
                    "sat:relative_orbit": 128,
                    "product:timeliness_category": "NR",
                    "product:timeliness": "PT3H",
                },
            }

            product.short_names = {
                "b01_60m": "/measurements/reflectance/r60m/b01",
                "b02_10m": "/measurements/reflectance/r10m/b02",
            }
    return product


@pytest.fixture
def product_bis() -> EOProduct:
    with patch.object(FindFormatter, "format", return_value="test"):
        with EmptyTestStore(url="").open(mode=OpeningMode.CREATE) as st:
            product_bis: EOProduct = st.load("product_name", product_type="S02MSIL1C", processing_version="04.00")

            product_bis.attrs["stac_discovery"] = {
                "properties": {
                    "product:type": "S02MSIL1C",
                    "processing:version": "04.00",
                    "start_datetime": "2021-01-01T01:01:01",
                    "end_datetime": "2021-01-01T01:01:01",
                    "platform": "S2B",
                    "sat:relative_orbit": 128,
                    "product:timeliness_category": "NR",
                    "product:timeliness": "PT3H",
                },
            }

            product_bis["measurements/group1"] = EOGroup(
                "measurements/group1",
                dims=("c1", "c2", "group2"),
            )
            product_bis["group0"] = EOGroup("group0")
            product_bis.measurements["group1"]["variable_a"] = EOVariable("variable_a")

            product_bis["measurements/group1/group2/variable_b"] = EOVariable("group2/variable_b")
            product_bis["measurements/group1"]["group2"]["/measurements/group1/group2/variable_c"] = EOVariable(
                "/measurements/group1/group2/variable_c",
                np.array([[1, 2, 3], [4, 5, 6]]),
                dims=("c1", "c2"),
            )
            product_bis.measurements.group1.group2.assign_dims(["c1"])

            product_bis.measurements["group3/variable_e"] = EOVariable(
                "group3/variable_e",
                attrs={"long_name": "some long name"},
            )
            product_bis.measurements["group3/sgroup3/variable_f"] = EOVariable("group3/sgroup3/variable_f")

            product_bis["measurements/group1/group2/variable_d"] = EOVariable(
                "measurements/group1/group2/variable_d",
                [[1, 2, 3, 4], [5, 7, 4, 8]],
            )

            product_bis["measurements"]["group1"]["group2b"] = EOGroup()
            product_bis.measurements["group1"]["/measurements/group1/group2b/group3"] = EOGroup(
                "/measurements/group1/group2b/group3",
            )
            product_bis["measurements/group1/group2b/group3b"] = EOGroup()

            product_bis.attrs["stac_discovery"] = {
                "properties": {
                    "product:type": "S02MSIL1C",
                    "processing:version": "04.00",
                    "start_datetime": "2021-01-01T01:01:01",
                    "end_datetime": "2021-01-01T01:01:01",
                    "platform": "S2B",
                    "sat:relative_orbit": 128,
                    "product:timeliness_category": "NR",
                    "product:timeliness": "PT3H",
                },
            }

            product_bis.short_names = {
                "b01_60m": "/measurements/reflectance/r60m/b01",
                "b02_10m": "/measurements/reflectance/r10m/b02",
            }
    return product_bis


@pytest.fixture
def product_deepcopy(product) -> EOProduct:
    return deepcopy(product)


@pytest.mark.unit
def test_empty_product():
    eoproduct = EOProduct("test")
    del eoproduct


@pytest.mark.unit
def test_deprecated_store_param_product():
    with pytest.warns(EOPFDeprecated):
        _ = EOProduct("test", storage="test")


@pytest.mark.unit
def test_add_variable_product():
    with pytest.raises(InvalidProductError):
        eoproduct = EOProduct("test", strict=True)
        eoproduct["/var"] = EOVariable("truc")
    eoproduct = EOProduct("test", strict=False)
    eoproduct["/var"] = EOVariable("truc")


@pytest.mark.unit
@pytest.mark.parametrize(
    "product",
    [
        pytest.param("product", marks=pytest.mark.usefixtures),
        pytest.param("product_deepcopy", marks=pytest.mark.usefixtures),
    ],
    indirect=True,
)
def test_product_is_root(product):
    assert product.is_root


@pytest.mark.unit
@pytest.mark.parametrize(
    "product",
    [
        pytest.param("product", marks=pytest.mark.usefixtures),
        pytest.param("product_deepcopy", marks=pytest.mark.usefixtures),
    ],
    indirect=True,
)
def test_copy_product(product):
    product.measurements["/measurements/reflectance/r60m/b01"] = EOVariable("b01_60m")
    assert len(product.relative_path) == 0

    product_cp = copy(product)
    assert product_cp is not product
    assert_eoobject_equal(product, product_cp)
    for item, item_cp in zip(product.walk(), product_cp.walk()):
        assert item is item_cp
        assert_eoobject_equal(item, item_cp)

    product_dcp = deepcopy(product)
    assert product_dcp.b01_60m is product_dcp.measurements["/measurements/reflectance/r60m/b01"]
    assert product_dcp.b01_60m is not product.measurements["/measurements/reflectance/r60m/b01"]
    assert_eoobject_equal(product, product_dcp)
    for item, item_cp in zip(product.walk(), product_dcp.walk()):
        assert item is not item_cp
        assert_eoobject_equal(item, item_cp)


@pytest.mark.unit
def test_relocate_group(product):
    with pytest.raises(EOObjectMultipleParentError):
        product["/measurements/somewhere"] = product["/measurements/group1"]
    product["/somewhere"] = deepcopy(product["/measurements/group1"])
    assert_eogroups_distinct_equal(product["/measurements/group1"], product["/somewhere"])


@pytest.mark.unit
def test_browse_product(product):
    assert len(product.relative_path) == 0
    assert_contain(product, "group0", EOGroup)
    assert_contain(product, "measurements/group1", EOGroup)
    assert_contain(product, "measurements/group1/group2", EOGroup)
    assert_contain(product, "measurements/group1/group2b", EOGroup)
    assert_contain(product, "measurements/group1/group2b/group3b", EOGroup)
    assert_contain(product, "measurements/group1/variable_a", EOVariable)
    assert_contain(product, "measurements/group1/group2/variable_b", EOVariable)
    assert_contain(product, "measurements/group1/group2/variable_c", EOVariable)
    assert_contain(product, "measurements/group1/group2/variable_d", EOVariable)

    # Number of groups
    assert len(product) == 2

    assert sorted(["group0", "measurements"]) == sorted([i for i in product])

    with pytest.raises(KeyError):
        assert_contain(product, "measurements/group2", EOGroup)
    with pytest.raises(KeyError):
        assert_contain(product, "measurements/group1/variable_d", EOVariable)


@pytest.mark.unit
def test_get_getattr(product):
    assert product["measurements/group1"] is product.measurements.group1
    assert product["measurements/group1/variable_a"].path == product.measurements.group1.variable_a.path
    product.measurements["/measurements/reflectance/r60m/b01"] = EOVariable("b01_60m")
    print(product.short_names)
    assert product.b01_60m is product["/measurements/reflectance/r60m/b01"]
    with pytest.raises(AttributeError):
        product.b01_xm
    with pytest.raises(AttributeError):
        product.measurements.group1.variable_99
    with pytest.raises(AttributeError):
        product.measurements.groupz
    with pytest.raises(AttributeError):
        product.groupz

    with pytest.raises(AttributeError):
        product.variable_99


@pytest.mark.unit
def test_get_default_file_name_no_extension(product):
    print(product.get_default_file_name_no_extension())
    assert product.get_default_file_name_no_extension() == "S02MSIL1C_20210101T010101_0000_B128_T5EB"
    assert not product.get_default_file_name_no_extension().endswith("_")
    assert product.get_default_file_name_no_extension(mission_specific="T5EB").endswith("_T5EB")
    product.mission_specific = "T5EB"
    assert product.get_default_file_name_no_extension().endswith("_T5EB")


@pytest.mark.unit
def test_get_default_file_name_no_extension_error_case(product):
    new_prod = EOProduct("test", attrs=copy(product.attrs).pop("stac_discovery"))
    with pytest.raises(InvalidProductError):
        new_prod.get_default_file_name_no_extension()


@pytest.mark.unit
def test_product_ad_type(product):
    new_prod = EOProduct("test", attrs=copy(product.attrs))
    # remove previous short name to allow automatic detection from mapping
    new_prod.short_names = MappingProxyType(dict())
    with pytest.warns(NoMappingFile):
        new_prod.set_type_and_version("not_defined", "0.0")


@pytest.mark.unit
def test_invalids_add(product):
    with pytest.raises(KeyError):
        product[""] = EOVariable("")
    with pytest.raises(KeyError):
        product[""] = EOGroup("")


@pytest.mark.unit
def test_coordinates(product):
    # TODO test the correct coordinate on variables
    return
    # assert_has_coords(product["measurements/group1/variable_a"], [])
    # assert_has_coords(product["measurements/group1"], c1_coords + c2_coords)
    # assert_has_coords(product["measurements/group1/group2/variable_c"], c1_coords + c2_coords)
    # assert_has_coords(product["measurements/group1/group2"], c1_coords)
    # assert_has_coords(product["measurements"], [])


@pytest.mark.unit
def test_attributes(product):
    test_dict = {"short_name": "machin", "b/c": None, "b": EOGroup}
    attr = product["measurements"].attrs
    attr.update(test_dict)
    assert test_dict == product["measurements"].attrs

    # Variable attributes can only be valid stac ones
    attr = product["measurements/group1/variable_a"].attrs
    attr.update(test_dict)
    expected_dict = {"short_name": "machin", "dimensions": (), "b/c": None, "b": EOGroup}
    print(test_dict)
    print(product["measurements/group1/variable_a"].attrs)
    assert expected_dict == product["measurements/group1/variable_a"].attrs


@pytest.mark.unit
def test_setitem(product):
    with pytest.raises(TypeError):
        EOGroup("group1b", None, variables=["a", "b"])

    group1c = EOGroup("group1c", None)
    with pytest.raises(InvalidProductError):
        group1c.product
    product["group1c"] = group1c
    assert group1c.product == product
    assert group1c.path == "/group1c"

    product["group1d"] = EOGroup("group1b", None)
    product["group1e"] = EOGroup("group1c", None)
    product["/measurements/"]["/measurements/group1b"] = EOGroup("group1b", None)
    product["group1f"] = EOGroup("group1f", product)
    product["measurements/group1h"] = EOGroup("group1h", product["/measurements"])

    variable_v1 = EOVariable("variable_v1", None)
    assert variable_v1.path == variable_v1.name
    product["measurements/group1/variable_v1"] = variable_v1
    variable_v1 = product["measurements/group1/variable_v1"]
    assert variable_v1.path == "/measurements/group1/variable_v1"

    product["/measurements/group1/variable_v2"] = EOVariable("variable_v1", None)
    product["measurements/group1"]["variable_v3"] = EOVariable("variable_v3", None)
    product["measurements/group1"]["/measurements/group1/variable_v4"] = EOVariable(
        "variable_v4",
        None,
        product["/measurements/group1"],
    )
    product["measurements/group1"]["variable_v5"] = EOVariable("variable_v5", [1, 2], product["/measurements/group1"])
    with pytest.raises(KeyError):
        product["measurements/group1"][""] = EOVariable("", None)

    path_asserts = [
        "/measurements/group1b",
        "/group1c",
        "/group1d",
        "/group1e",
        "/group1f",
        "/measurements/group1h",
        "/measurements/group1/variable_v1",
        "/measurements/group1/variable_v2",
        "/measurements/group1/variable_v3",
        "/measurements/group1/variable_v4",
    ]
    for path in path_asserts:
        assert product[path].path == path
        assert product[path].product == product
        assert product[path].name == upsplit_eo_path(path)[1]
    product["measurements/group1/group2/variable_b/sub/values"] = [1, 2, 3]
    assert np.array_equal(product["measurements/group1"]["variable_v5"], [1, 2])


@pytest.mark.unit
def test_multipleparent_setitem(product):
    product_bis = EOProduct("fake")
    with pytest.raises(EOObjectMultipleParentError):
        product["group1g"] = EOGroup("group1g", product["/measurements/group1"])
    with pytest.raises(EOObjectMultipleParentError):
        product["group1h"] = EOGroup("group1i", product_bis)
    with pytest.raises(EOObjectMultipleParentError):
        product["group1i"] = EOGroup("group1i", product_bis)

    var = EOVariable("variable_v6", None, product_bis)

    def sub_test_var_multi_parent(in_var, out_father, out_name):
        previous_parent = in_var.parent
        previous_name = in_var.name

        out_father[out_name] = in_var
        assert out_father[out_name].parent is out_father
        assert out_father[out_name].name == out_name
        assert previous_parent is in_var.parent
        assert previous_name == in_var.name

    sub_test_var_multi_parent(var, product["measurements/group1"], "variable_v6")
    product_bis["/measurements/group1/variable_v7"] = EOVariable()
    sub_test_var_multi_parent(
        product_bis["/measurements/group1/variable_v7"],
        product["measurements/group1"],
        "variable_v7",
    )
    sub_test_var_multi_parent(EOVariable("variable_v7", parent=product), product["measurements/group1"], "variable_v8")


@pytest.mark.unit
def test_delitem(product):
    del product["group0"]
    with pytest.raises(KeyError):
        product["group0"]
    product["measurements"]
    product["measurements/group1/group2/variable_b"]

    with pytest.raises(KeyError):
        del product["measurements/group1/group2/variable_b/sub/values"]

    del product["measurements/group1/group2/variable_b"]
    with pytest.raises(KeyError):
        product["measurements/group1/group2/variable_b"]
    del product["measurements/group1/"]["group2/variable_c"]

    with pytest.raises(KeyError):
        product["measurements/group1/group2/variable_b"]
    product["measurements/group1/group2"]
    del product.measurements["group1/group2b"]
    with pytest.raises(KeyError):
        product["measurements/group1/group2b"]
    del product.measurements["group1/group2"]
    with pytest.raises(KeyError):
        product["measurements/group1/group2"]

    with pytest.raises(KeyError):
        del product.measurements["/measurements/group1"]

    assert len(product.measurements.group3) > 0
    del product.measurements["group3"]
    with pytest.raises(KeyError):
        assert product.measurements["group3"]

    with pytest.raises(KeyError):
        product["measurements/group1/group2"]


@pytest.mark.unit
def test_invalid_dataset():
    with pytest.raises(TypeError):
        EOGroup(variables={1: EOVariable(data=np.array([3]))})
    EOGroup(variables={"1": EOVariable(data=np.array([3]))})


@pytest.mark.unit
def test_create_product_on_memory():
    product = init_product("product_name")
    assert "measurements" in product


@pytest.mark.unit
def test_write_product(product):
    def print_key_val(key, value):
        print(key, value)

    with patch.object(EmptyTestStore, "__setitem__", side_effect=print_key_val, return_value=None) as mock_method:
        st = EmptyTestStore(url="").open(mode=OpeningMode.CREATE)
        st["default"] = product
    # 1 setitem to write the whole product
    assert mock_method.call_count == 1


@pytest.mark.unit
def test_load_product(product):
    with patch.object(EmptyTestStore, "load", return_value=(init_product("test"))) as mock_method:
        st = EmptyTestStore(url="").open(mode=OpeningMode.CREATE)
        product = st.load()  # noqa: F841

    assert mock_method.call_count == 1


@pytest.mark.unit
def test_product_must_have_mandatory_group():
    product = EOProduct("product_name")

    # with pytest.raises(InvalidProductError):
    #    product.validate()
    # assert not product.is_valid()

    for group in product.MANDATORY_FIELD:
        product[group] = EOGroup(group)
        product[group]["image/b01"] = EOVariable(
            data=dask.array.random.randint(
                0,
                100,
                size=(50, 50),
            ),
        )
        product[group]["image/b01"].attrs["long_name"] = "truc"
        product[group]["image/b01"].attrs["short_name"] = "truc"
        product[group]["image/b01"].attrs["dtype"] = "truc"
    product.attrs["stac_discovery"] = {}
    product.attrs["other_metadata"] = {}

    #    assert product.is_valid()
    product.attrs["stac_discovery"] = {
        "type": "Feature",
        "stac_version": "1.1.0",
        "stac_extensions": [
            "https://cs-si.github.io/eopf-stac-extension/v1.2.0/schema.json",
            "https://stac-extensions.github.io/sat/v1.0.0/schema.json",
            "https://stac-extensions.github.io/product/v0.1.0/schema.json",
            "https://stac-extensions.github.io/processing/v1.2.0/schema.json",
        ],
        "id": "S3A_SL_2_LST____20220614T130003_20220614T130503_20220614T135543_0299_086_238",
        "geometry": {
            "coordinates": [
                [
                    [50.28376, -13.843143],
                    [47.965759, -13.308908],
                    [48.387905, -11.565237],
                    [50.69191, -12.0927],
                    [50.28376, -13.843143],
                ],
            ],
            "type": "Polygon",
        },
        "gsd": "1000",
        "bbox": [50.69191, -13.843143, 47.965759, -11.565237],
        "properties": {
            "datetime": None,
            "start_datetime": "2022-06-14T13:00:43.459284Z",
            "end_datetime": "2022-06-14T13:03:43.459284Z",
            "created": "2022-06-14T13:57:37Z",
            "platform": "sentinel-3A",
            "instruments": ["slstr"],
            "constellation": "sentinel-3",
            "mission": "copernicus",
            "sat:anx_datetime": "2022-06-14T12:40:20.457854",
            "sat:absolute_orbit": 32936,
            "sat:relative_orbit": 238,
            "sat:orbit_state": "ascending",
            "sat:platform_international_designator": "2016-011A",
            "eopf:instrument_mode": "Earth Observation",
            "eopf:datatake_id": "350542",
            "product:type": "S3SLSLST",
            "product:timeliness": "PT1H30M",
            "processing:version": "1.01",
            "processing:datetime": "2022-06-14T13:57:37Z",
            "processing:facility": "ESA S3MPC",
            "processing:software": {"Sentinel-1 IPF": "002.71"},
            "processing:level": "L2",
            "providers": [{"name": "S3MPC", "roles": ["processor"]}, {"name": "ACRI-ST", "roles": ["producer"]}],
        },
        "links": [{"rel": "self", "href": "./.zattrs.json", "type": "application/json"}],
        "assets": {},
    }
    assert product.is_valid(validation_mode=ValidationMode.STAC | ValidationMode.STRUCTURE)


@pytest.mark.unit
def test_product_tree(product, capsys):
    product.tree()
    captured = capsys.readouterr()
    return
    assert captured.out == (
        "├── measurements\n"
        "|  ├── group1\n"
        "|    └── variable_a\n"
        "|    ├── group2\n"
        "|      └── variable_b\n"
        "|      └── variable_c\n"
        "|      └── variable_d\n"
        "|    ├── group2b\n"
        "|      ├── group3\n"
        "|      ├── group3b\n"
        "|  ├── group3\n"
        "|    └── variable_e\n"
        "|    ├── sgroup3\n"
        "|      └── variable_f\n"
        "├── coordinates\n"
        "|  └── coord_a\n"
        "|  └── coord_b\n"
        "|  └── coord_d\n"
        "|  ├── g1\n"
        "|    └── coord_c\n├── group0\n"
    )


@pytest.mark.unit
def test_hierarchy_html(product: EOProduct):
    tree = etree.HTML(product._repr_html_())
    print(product._repr_html_())
    tree_structure = compute_tree_structure(tree)
    result_structure = {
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
                        "product:type": "S02MSIL1C",
                        "processing:version": "04.00",
                        "start_datetime": "2021-01-01T01:01:01",
                        "end_datetime": "2021-01-01T01:01:01",
                        "product:timeliness_category": "NR",
                        "product:timeliness": "PT3H",
                        "product:type": "S02MSIL1C",
                        "platform": "S2B",
                        "sat:relative_orbit": 128,
                        "start_datetime": "2021-01-01T01:01:01",
                    },
                    "assets": {
                        "b01_60m": {"href": "/measurements/reflectance/r60m/b01", "title": "b01_60m"},
                        "b02_10m": {"href": "/measurements/reflectance/r10m/b02", "title": "b02_10m"},
                    },
                },
                "other_metadata": {"eopf_category": "eoproduct"},
            },
            "coords": [],
        },
    }

    print(tree_structure)
    print("-------------------------------------------------------------")
    print(result_structure)
    assert tree_structure == result_structure


@pytest.mark.unit
def test_eovariable_plot():
    import numpy as np

    from eopf import EOProduct

    data = np.arange(0, 6).reshape(2, 3)
    coord1 = [10, 20]
    coord2 = [100, 200, 300]

    prod = EOProduct("test")
    prod["coordinates/x"] = EOVariable("x", coord1, dims=("coord1",))
    prod["coordinates/y"] = EOVariable("y", coord2, dims=("coord2",))
    prod["measurements/var"] = EOVariable("var", data, dims=("coord1", "coord2"))

    with patch.object(xarray.DataArray, "plot", return_value=None) as mock_method:
        variable = prod["measurements/var"]
        variable.plot(yincrease=False)

    mock_method.assert_called_once_with(yincrease=False)


@pytest.mark.unit
def test_eovariable_graph(product, OUTPUT_DIR):
    output_graph_dir = AnyPath.cast(os.path.join(OUTPUT_DIR, "graphs"))
    output_graph_dir.mkdir(exist_ok=True)
    with patch.object(Array, "visualize", return_value=(output_graph_dir / "graph.gvz").touch()):
        product.export_dask_graph(output_graph_dir)
    for g in output_graph_dir.ls():
        print(g)
    assert len(output_graph_dir.ls()) != 0


@pytest.fixture
def indexable_eoproduct():
    product = init_product("product")
    product["measurements/image"] = EOGroup()
    image_group = cast(EOGroup, product["measurements/image"])

    for i in map(lambda x: f"{x:02d}", range(20)):
        image_group[i] = EOVariable(i, data=np.random.sample(size=(20, 20)))
    return product


@pytest.fixture
def indexable_geo_eoproduct():
    product = init_product("product")
    product["measurements/image"] = EOGroup()
    for i in map(lambda x: f"{x:02d}", range(20)):
        product["measurements/image"][i] = EOVariable(i, data=np.random.sample(size=(20, 20)), dims=("lat", "lon"))
        product["measurements/image"][i].assign_coords(
            lat=EOVariable("lat", data=range(20)),
            lon=EOVariable("lon", data=range(20)),
        )
    return product


@pytest.mark.unit
@pytest.mark.parametrize(
    "container, region, reference",
    [
        # Region
        (lazy_fixture("indexable_eoproduct"), (0, 0, 10, 10), None),
        (lazy_fixture("indexable_eoproduct"), (3, 3, 10, 17), None),
        (
            lazy_fixture("indexable_eoproduct"),
            (3, 1, 10, 17),
            "/measurements/image/01",
        ),
        (lazy_fixture("indexable_eoproduct"), (3, 1, 10, 17), "/measurements/image/01"),
        (
            lazy_fixture("indexable_eoproduct"),
            (3, 1, 10, 17),
            None,
        ),
        # GeoRegion
        (lazy_fixture("indexable_geo_eoproduct"), (12, 12, 3, 3), None),
        (
            lazy_fixture("indexable_geo_eoproduct"),
            (12, 12, 3, 3),
            "/measurements/image/01",
        ),
        (lazy_fixture("indexable_geo_eoproduct"), (12, 12, 3, 3), "/measurements/image/01"),
        (
            lazy_fixture("indexable_geo_eoproduct"),
            (12, 12, 3, 3),
            None,
        ),
    ],
)
def test_subset(
    container: EOGroup,
    region: Optional[tuple[int, int, int, int]],
    reference: Optional[str],
):
    real_region = region
    x = container.subset(region=region, reference=reference)
    assert isinstance(x, EOProduct) and x.name == container.name
    start_x, end_x = real_region[0], real_region[0] + real_region[2]
    start_y, end_y = real_region[1], real_region[1] + real_region[3]
    for v in x.walk():
        if isinstance(v, EOVariable):
            assert all(size in (real_region[2], real_region[3]) for size in v.sizes.values())
            if len(v.dims) == 2:
                assert np.array_equal(
                    container[v.path][start_x:end_x, start_y:end_y],
                    v,
                )
            else:
                if v.dims[0] == real_region[2]:
                    assert np.array_equal(container[v.path][start_y:end_y], v)
                else:
                    assert np.array_equal(container[v.path][start_x:end_x], v)


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.parametrize(
    "input_data, region",
    [
        (lazy_fixture("S3_OL_1_ZARR"), (2420, 2314, 110, 128)),
    ],
)
def test_subset_product(input_data, region):
    with EOZarrStore(url=input_data).open().load() as input_product:
        output_product = input_product.subset(
            region,
        )
        assert isinstance(output_product, EOProduct)
        assert output_product.name == input_product.name


@pytest.fixture
def S3_VARIABLES():
    return [
        "/coordinates/image_grid/latitude",
        "/coordinates/image_grid/longitude",
        "/measurements/image/oa08_radiance",
        "/measurements/image/oa05_radiance",
        "/measurements/image/oa02_radiance",
        "/quality/image/quality_flags",
    ]


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.parametrize(
    "input_data, geo_region, variables",
    [(lazy_fixture("S3_OL_1_ZARR"), (12.2, 45.25, 0.3, 0.3), lazy_fixture("S3_VARIABLES"))],
)
def test_subset_variables(input_data, geo_region, variables):
    input_store = EOZarrStore
    with EOProduct("product", input_store).open(storage_driver=input_store, url=input_data) as input_product:
        reference = cast(EOVariable, input_product.measurements.image.oa02_radiance)  # type: ignore
        assert reference.has_higher_resolution(None)
        assert reference.attrs["coordinates"].endswith("latitude longitude")
        assert reference.attrs["coordinates"].split(" ")[-2:] == ["latitude", "longitude"]
        assert reference.dims == ("rows", "columns")
        assert reference.dims == input_product.coordinates.get("/").image_grid.latitude.dims  # type: ignore
        assert reference.dims == input_product.coordinates.get("/").image_grid.longitude.dims  # type: ignore
        output_product = input_product.subset(
            geo_region=geo_region,
            variables=variables,
        )
        assert isinstance(output_product, EOProduct)
        assert output_product.name == input_product.name


class TestAutoDoc(TestCase):
    @pytest.mark.unit
    def test_convert_eodata_to_datatree(self):
        datatree = TEST_EOPRODUCT.to_datatree()
        v = datatree[path_v]
        subv = datatree[path_subv]
        self.assertDictEqual(v.attrs, variable_with_flags_attrs)
        self.assertDictEqual(subv.attrs, variable_attrs)
        self.assertIsInstance(v, xarray.DataArray)
        self.assertIsInstance(subv, xarray.DataArray)
        print(datatree[path_g].attrs)
        print(group_attrs)
        self.assertDictEqual(datatree[path_g].attrs, group_attrs)
        self.assertDictEqual(datatree[path_subg].attrs, subgroup_attrs)
        for attr_name, attr_value in TEST_EOPRODUCT.attrs.items():
            self.assertEqual(datatree.attrs[attr_name], attr_value)


def test_to_datatree(product: EOProduct):
    expected_datatree = DataTree(name="product_name")
    expected_datatree.attrs = product.attrs
    expected_datatree["measurements"] = DataTree()
    expected_datatree["measurements"]["group1"] = DataTree(name="group1")
    expected_datatree["measurements"]["group1"].attrs["_ARRAY_DIMENSIONS"] = ("c1", "c2", "group2")
    expected_datatree["measurements"]["group1"]["variable_a"] = np.nan
    expected_datatree["measurements"]["group1"]["group2"] = DataTree(name="group2")
    expected_datatree["measurements"]["group1"]["group2"].attrs["_ARRAY_DIMENSIONS"] = ["c1"]
    expected_datatree["measurements"]["group1"]["group2"]["variable_b"] = np.nan
    # expected_datatree["measurements"]["group1"]["group2"]["variable_c"] = np.array([[1, 2, 3], [4, 5, 6]])
    # expected_datatree["measurements"]["group1"]["group2"]["variable_d"] = np.array([[1, 2, 3, 4], [5, 7, 4, 8]])
    expected_datatree["measurements"]["group1"]["group2b"] = DataTree(name="group2b")
    expected_datatree["measurements"]["group1"]["group2b"]["group3"] = DataTree(name="group3")
    expected_datatree["measurements"]["group1"]["group2b"]["group3b"] = DataTree(name="group3b")
    expected_datatree["measurements"]["group3"] = DataTree(name="group3")
    expected_datatree["measurements"]["group3"]["variable_e"] = np.nan
    expected_datatree["measurements"]["group3"]["sgroup3"] = DataTree(name="sgroup3")
    expected_datatree["measurements"]["group3"]["sgroup3"]["variable_f"] = np.nan
    expected_datatree["group0"] = DataTree(name="group0")

    assert product.to_datatree() == expected_datatree


# TMP FIX the short name mechanism will be changed
# the possibility of recovering short names based solely on mappings
# is no longer suitablate due to dynamic mappings
# @pytest.mark.unit
# def test_short_names_with_standard_eop():
#     # Build custom product
#     product = EOProduct("MY_CUSTOM_PRODUCT")
#     assert len(product.short_names) == 0

#     # Set product type and version
#     product.set_type_and_version("S03MWRL0_", "TODO")

#     # check short names is not empty
#     assert len(product.short_names) > 0
#     tmp_dict = dict()
#     for record in EOPFMappingManager().parse_shortnames(product_type="S03MWRL0_", processing_version="TODO"):
#         short_name = record[0]
#         abs_path = record[1]
#         tmp_dict[short_name] = abs_path
#     assert tmp_dict == product.short_names

#     # build second product with a type and version, and check short_names is not empty
#     product = EOProduct("MY_CUSTOM_PRODUCT", product_type="S03MWRL0_", processing_version="TODO")
#     assert len(product.short_names) > 0
#     assert product.short_names == tmp_dict


@pytest.mark.unit
def test_existence_mandatory_attr_in_mappings_properties():
    """
    Test that the defined mandatory attributes exist in the mappings
    """
    MANDATORY_ATTRS = [
        "start_datetime",
        "end_datetime",
        "platform",
        "sat:relative_orbit",
        "product:timeliness_category",
        "product:timeliness",
    ]

    # these mappings are not mature enough to be tested
    excluded_mappings = {"S02MSIL1A.json", "S02MSIL1B.json"}

    mapping_folder = EOConfiguration().get("mapping__folder")
    mapping_path = AnyPath(EOPF_CPM_PATH) / mapping_folder
    for file in mapping_path.ls():
        if file.suffix != ".json":
            continue
        if file.basename in excluded_mappings:
            continue

        with file.open(mode="r") as fobj:
            mapping_content = json.load(fobj)
            for attr in MANDATORY_ATTRS:
                if attr not in mapping_content["stac_discovery"]["properties"]:
                    assert False, f"mandatory attr: {attr} is missing from mapping: {file.path}"


@pytest.mark.unit
def test_eoproduct_name(product):
    assert product.name == "product_name"
    product.name = "test_product"
    assert product.name == "test_product"
    product.name = "product_name"


@pytest.mark.unit
def test_sort_processing_history(product):
    attrs_with_unsorted_history = {
        "stac_discovery": {},
        "other_metadata": {},
        "processing_history": {
            "Level-1 Product": [
                {
                    "processor": "L1.2 processor",
                    "version": "2.2",
                    "facility": "ESA-ESRIN",
                    "time": "2022-06-14T13:15:43.459284Z",
                    "inputs": ["SXX_L1-1.SAFE"],
                    "outputs": ["SXX_L1-2.SAFE"],
                    "adfs": ["ADF_L1.SAFE"],
                },
                {
                    "processor": "L1.1 processor",
                    "version": "2.2",
                    "facility": "ESA-ESRIN",
                    "time": "2022-06-14T13:10:43.459284Z",
                    "inputs": ["SXX_L0.SAFE"],
                    "outputs": ["SXX_L1-1.SAFE"],
                    "adfs": ["ADF_L1.SAFE"],
                },
            ],
            "Level-0 Product": [
                {
                    "processor": "L0 processor",
                    "version": "2.1",
                    "facility": "ESA-ESRIN",
                    "time": "2022-06-14T13:03:43.459284Z",
                    "inputs": ["sat_data.SAFE"],
                    "outputs": ["SXX_L0.SAFE"],
                    "adfs": ["ADF_L0.SAFE"],
                },
            ],
        },
    }
    prod_name = "test"
    eop = EOProduct(prod_name, attrs=attrs_with_unsorted_history)
    from eopf.common.history_utils import get_history

    assert get_history(eop, 0, 0)[prod_name][PROCESSING_HISTORY_PROCESSOR_FIELD] == "L0 processor"
    assert get_history(eop, 1, 0)[prod_name][PROCESSING_HISTORY_PROCESSOR_FIELD] == "L1.1 processor"
    assert get_history(eop, 1, 1)[prod_name][PROCESSING_HISTORY_PROCESSOR_FIELD] == "L1.2 processor"


@pytest.mark.unit
def test_product_equal(product, product_bis, product_deepcopy):
    assert product.__eq__(product_bis)
    assert product.__ne__(product_deepcopy)


@pytest.mark.unit
def test_from_datatree():
    import xarray as xr

    A = xr.DataArray(
        np.zeros((10, 10)),
        dims=["y", "x"],
        attrs=({"long_name": "test_long", "short_name": "test_short"}),
    ).to_dataset(name="A")
    datatree = xr.DataTree.from_dict({"measurements": A})
    eo_product = EOProduct.from_datatree(datatree)
    assert "short_name" in eo_product["measurements/A"].attrs


# ------------------------------------------------------------
#  Shortname part
# ------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.parametrize(
    "mapping_filename, expected_invalid",
    [
        #    (lazy_fixture("S01SIWOCN_MAPPING"),2),
        # todo: temporary : until S2 mapping fix
        (
            lazy_fixture("S03MWRL0__MAPPING"),
            23,
        ),  # invalid for other_metadata, processing_history and stac_discovery
    ],
)
def test_short_name(product, mapping_filename, expected_invalid):
    # "", "/" target_path , and single target multi mapping short name collision are expected_invalid.
    # short name colision on different target_path  are the main other cause of real invalid short_names

    type = ""
    with open(mapping_filename) as f:
        mappin_data = json.load(f)
        mapping_short_name_count = 0
        mapping_short_name_not_optional = 0
        for eo_obj_description in mappin_data["data_mapping"]:
            if "short_name" in eo_obj_description:
                mapping_short_name_count += 1
                if "is_optional" in eo_obj_description and eo_obj_description["is_optional"] is True:
                    pass
                else:
                    mapping_short_name_not_optional += 1
        type = mappin_data["recognition"]["product_type"]
        version = mappin_data["recognition"]["processing_version"]

    assert len(product.short_names) >= mapping_short_name_not_optional
    assert len(product.short_names) <= mapping_short_name_count

    # remove previous short_names to allow automatic detection from mapping and type
    product.short_names = MappingProxyType(dict())
    product.set_type_and_version(type, version)
    for short_name, path in product.short_names.items():
        print(f"Shortname : {short_name} {path}")
        if path in product:
            del product[short_name]
        assert short_name not in product
        if "/" in path.strip("/"):
            # can't add variable to top level
            product[short_name] = EOVariable()
            assert product[short_name].path == path
            assert short_name in product
            assert product[short_name].path == path
            product[short_name] = EOGroup()
            assert product[short_name].path == path
            del product[short_name]
        product[short_name] = EOGroup()
        assert product[short_name].path.strip("/") == path.strip("/")
        del product[short_name]
        if "/" in path.strip("/"):
            product[short_name] = EOVariable()
            assert product[short_name].path == path


@pytest.mark.unit
def test_custom_short_names():
    # Build custom product
    product = EOProduct("MY_CUSTOM_PRODUCT")
    product["measurements/group1"] = EOGroup(
        "measurements/group1",
        dims=("c1", "c2", "group2"),
    )
    product.measurements["group1"]["variable_a"] = EOVariable("variable_a")

    product["measurements/group1/group2/variable_b"] = EOVariable("group2/variable_b")
    product["measurements/group1"]["group2"]["/measurements/group1/group2/variable_c"] = EOVariable(
        "/measurements/group1/group2/variable_c",
        np.array([[1, 2, 3], [4, 5, 6]]),
        dims=("c1", "c2"),
    )
    product.measurements.group1.group2.assign_dims(["c1"])

    # Set custom short names
    ref_short_names = {
        "var_a": "/measurements/group1/variable_a",
        "var_b": "/measurements/group1/group2/variable_b",
        "var_c": "/measurements/group1/group2/variable_c",
    }
    product_shortnames = dict(product.short_names)
    product_shortnames.update(ref_short_names)
    product.short_names = MappingProxyType(product_shortnames)

    for key, target in product.short_names.items():
        assert ref_short_names[key] == target

    # Set product type
    product.set_type_and_version("S02MSIL1C", "4.00")
    for key, target in product.short_names.items():
        assert ref_short_names[key] == target


@pytest.mark.unit
def test_short_names_with_non_standard_eop():
    # custom EOP built in memory
    eop = EOProduct("test1")
    assert eop.short_names == {}

    # add some EOVariables and EOGroups
    eop["g1/v1"] = EOVariable("v1")
    eop["g2/v2"] = EOVariable("v2")
    eop["g1/g3/v3"] = EOVariable("v3")

    # add short_names with custom dictionary
    eop.short_names = MappingProxyType({"v1": "g1/v1", "v2": "g2/v2", "v3": "g1/g3/v3"})

    # test short_names created by add
    # When retrieved the sortnames will be updated with the correct path of variable starting with /
    assert dict(eop.short_names) == {"v1": "/g1/v1", "v2": "/g2/v2", "v3": "/g1/g3/v3"}

    # check propagation of short_names in variables
    assert eop["v1"].attrs["short_name"] == "v1"
    assert eop.v2.attrs["short_name"] == "v2"
    assert eop.g1.g3.v3.attrs["short_name"] == "v3"

    # check clean of short_names variables
    eop._clean_short_names_in_variables()
    assert dict(eop.short_names) == {"v1": "/g1/v1", "v2": "/g2/v2", "v3": "/g1/g3/v3"}
    with pytest.raises(KeyError):
        eop.g1.g3.v3.attrs["short_name"]

    eop["g1/g3/v4"] = EOVariable("v4")
    eop["g1/g3/v4"].attrs["short_name"] = "v4"
    assert dict(eop.short_names) == {"v1": "/g1/v1", "v2": "/g2/v2", "v3": "/g1/g3/v3", "v4": "/g1/g3/v4"}

    # When short_names are removed variable should not be able to be accessed with them
    eop.short_names = {}
    with pytest.raises(KeyError):
        eop["v1"]


@pytest.mark.unit
def test_ticket_shortname_devel_points_to_same_root_name_no_recursion_on_getattr():
    """
    Ticket regression:

    mapping:
      {
        "short_name": "devel",
        "target_path": "/devel"
      }

    Historically: eop.devel could recurse (via getattr -> getitem -> short_names update -> ...).

    Expected:
    - No RecursionError
    - Both attribute and item access resolve to the same object
    """
    eop = EOProduct("p")

    devel_group = EOGroup("devel")
    eop["devel"] = devel_group

    # Short name pointing to the same name at root (absolute-like path)
    eop.short_names = MappingProxyType({"devel": "/devel"})

    # Attribute access must not recurse
    try:
        got = eop.devel
    except RecursionError as err:
        pytest.fail(f"RecursionError on eop.devel: {err}")

    assert got is devel_group

    # Item access forms should agree too
    assert eop["devel"] is devel_group
    assert eop["/devel"] is devel_group

    # contains should also agree
    assert "devel" in eop
    assert "/devel" in eop


@pytest.mark.unit
def test_ticket_shortname_devel_points_to_same_root_name_no_recursion_on_delitem():
    """
    Same as ticket but for deletion: must not recurse, regardless of which key form is used.
    """
    eop = EOProduct("p")
    eop["devel"] = EOGroup("devel")
    eop.short_names = MappingProxyType({"devel": "/devel"})

    # Delete using short name form
    try:
        del eop["devel"]
    except RecursionError as err:
        pytest.fail(f"RecursionError on del eop['devel']: {err}")

    assert "devel" not in eop
    assert "/devel" not in eop

    # Recreate and delete using absolute-like form
    eop["devel"] = EOGroup("devel")
    try:
        del eop["/devel"]
    except RecursionError as err:
        pytest.fail(f"RecursionError on del eop['/devel']: {err}")

    assert "devel" not in eop
    assert "/devel" not in eop


@pytest.mark.unit
def test_shortname_must_not_shadow_real_group_direct_access_wins():
    """
    Regression for the 'group becomes unreachable' report.

    Example:
      short_name: group -> /group/var1

      eop.group     (should resolve to the real 'group' object if it exists)
      eop["group"]  (should resolve to the real 'group' object if it exists)

    The EOProduct implementation states the desired priority:
      1) if the raw key exists, keep it
      2) else resolve short_names/absolute paths

    This test locks that behavior in.
    """
    eop = EOProduct("p")

    group = EOGroup("group")
    group["var1"] = EOGroup("var1")
    eop["group"] = group

    # Alias that would shadow "group" if alias resolution had priority
    eop.short_names = MappingProxyType({"group": "/group/var1"})

    # "group" must still refer to the group itself (direct key wins)
    assert eop["group"] is group
    assert eop.group is group

    # And /group/var1 must remain reachable via path access
    assert isinstance(eop["/group/var1"], EOGroup)
    assert eop["/group/var1"].name == "var1"


@pytest.mark.unit
def test_shortname_resolution_only_applies_when_direct_key_missing():
    """
    Ensure alias resolution happens when the direct key does NOT exist.
    """
    eop = EOProduct("p")

    group = EOGroup("group")
    group["var1"] = EOGroup("var1")
    eop["group"] = group

    eop.short_names = MappingProxyType({"alias_var1": "/group/var1"})

    # direct key "alias_var1" does not exist, so it should resolve via short_names
    assert isinstance(eop["alias_var1"], EOGroup)
    assert eop["alias_var1"].name == "var1"

    # getattr form should also resolve via short_names (and not recurse)
    try:
        got = eop.alias_var1
    except RecursionError as err:
        pytest.fail(f"RecursionError on getattr alias_var1: {err}")
    assert got.name == "var1"


@pytest.mark.unit
def test_absolute_and_relative_forms_equivalent_at_root_for_shortname_target():
    """
    If a short name resolves to '/x', it should be equivalent to 'x' and '/x' access.
    """
    eop = EOProduct("p")
    eop["x"] = EOGroup("x")
    eop.short_names = MappingProxyType({"alias_x": "/x"})

    assert eop["alias_x"].name == "x"
    assert eop.alias_x.name == "x"
    assert eop["/x"].name == "x"
    assert eop["x"].name == "x"


@pytest.mark.unit
def test_ipython_probe_private_attribute_does_not_recurse():
    """
    We don't enforce a specific behavior (raise AttributeError vs return None),
    but we DO enforce:
      - no RecursionError
      - does not unexpectedly crash

    This is important because your earlier note mentions IPython probing.
    """
    eop = EOProduct("p")

    try:
        val = getattr(eop, "_ipython_canary_method_should_not_exist_")
    except AttributeError:
        return
    except RecursionError as err:
        pytest.fail(f"RecursionError during IPython probe getattr: {err}")
    else:
        # If your EOObject/EOGroup code returns None for private probe attrs, that's acceptable here.
        assert val is None
