import json
from typing import Any, Iterator, MutableMapping, Optional, cast
from unittest.mock import patch

import numpy as np
import pytest
import xarray
from lxml import etree
from pytest_lazyfixture import lazy_fixture

from eopf.common.constants import OpeningMode
from eopf.exceptions import (
    EOObjectMultipleParentError,
    InvalidProductError,
    StoreNotDefinedError,
    StoreNotOpenError,
)
from eopf.product import EOGroup, EOProduct, EOVariable
from eopf.product.conveniences import init_product
from eopf.product.utils import upsplit_eo_path
from eopf.store import EOProductStore
from eopf.store.zarr import EOZarrStore
from tests.utils import assert_contain, assert_has_coords, compute_tree_structure


class EmptyTestStore(EOProductStore):
    """
    Act like an always empty store
    """

    def __iter__(self) -> Iterator[Any]:
        return iter()

    def __getitem__(self, k: Any) -> Any:
        # return EOVariable("test", data = [], attrs = {})
        raise KeyError()

    def __len__(self) -> int:
        return 0

    def __setitem__(self, k: Any, v: Any) -> None:
        print(k, v)
        pass

    def __delitem__(self, v: Any) -> None:
        raise KeyError()

    def is_group(self, path: str) -> bool:
        return False

    def is_variable(self, path: str) -> bool:
        return False

    def iter(self, path: str) -> Iterator[str]:
        return iter([])

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = ...):
        return super().write_attrs(group_path, attrs)

    @staticmethod
    def is_valid_url(file_path: str) -> bool:
        return True


@pytest.fixture
def product() -> EOProduct:
    product: EOProduct = init_product("product_name", storage_driver=EmptyTestStore, url="")
    product._is_loaded = True
    with product.open(mode=OpeningMode.CREATE):
        print(product.store)
        product["measurements/group1"] = EOGroup(
            "measurements/group1",
            dims=("c1", "c2", "group2"),
        )
        product["group0"] = EOGroup("group0")
        product.set_type("S02MSIL1C")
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

        product["coordinates/coord_a"] = EOVariable("coordinates/coord_a", data=[1], dims=("c1",))
        product["coordinates/coord_b"] = EOVariable("coordinates/coord_b", data=[1], dims=("c3",))
        product["coordinates/g1/coord_c"] = EOVariable("coordinates/g1/coord_c", data=[1], dims=("c2",))
        product["coordinates/coord_d"] = EOVariable("coordinates/coord_d", data=[1], dims=("c2",))
        product.attrs["stac_discovery"] = {
            "properties": {
                "start_datetime": "2021-01-01T01:01:01",
                "end_datetime": "2021-01-01T01:01:01",
                "platform": "S2B",
                "sat:relative_orbit": 128,
                "eopf:timeline": "NR",
            },
        }
    return product


@pytest.mark.unit
def test_empty_product():
    eoproduct = EOProduct("test")
    del eoproduct


@pytest.mark.unit
def test_product_store_is_valid():
    product = EOProduct("a_product")
    with pytest.raises(TypeError):
        product.open(mode=OpeningMode.OPEN, storage_driver=1, url="")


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

    assert len(product) == 3

    with (
        patch.object(EmptyTestStore, "iter", return_value=iter(["a", "b"])) as iter_method,
        patch.object(EmptyTestStore, "__getitem__", return_value=EOGroup()),
        product.open(mode=OpeningMode.OPEN, storage_driver=EmptyTestStore, url=""),
    ):
        assert sorted(["group0", "measurements", "coordinates", "a", "b"]) == sorted([i for i in product])
        assert product.get("a") is not None
    assert iter_method.call_count == 1

    with pytest.raises(KeyError):
        assert_contain(product, "measurements/group2", EOGroup)
    with pytest.raises(KeyError):
        assert_contain(product, "measurements/group1/variable_d", EOVariable)


@pytest.mark.unit
def test_get_getattr(product):
    assert product["measurements/group1"] is product.measurements.group1
    assert product["measurements/group1/variable_a"].path == product.measurements.group1.variable_a.path
    product.measurements["/measurements/reflectances_60m/b01_60m"] = EOVariable("b01_60m")
    assert product.b01_60m is product["/measurements/reflectances_60m/b01_60m"]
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
    assert product.get_default_file_name_no_extension().startswith("S02MSIL1C_20210101T010101_0000_B128_T")


@pytest.mark.unit
def test_invalids_add(product):
    with pytest.raises(KeyError):
        product[""] = EOVariable("")
    with pytest.raises(KeyError):
        product[""] = EOGroup("")


@pytest.mark.unit
def test_deprecated_add(product):
    product.add_variable("measurements/group1/group2/variable_foo")
    product["measurements/group1/group2"].add_variable("variable_bar")
    product.add_group("measurements/group1/group2bar")
    product.measurements["group1"].add_group("group2barfoo")

    assert "measurements/group1/group2/variable_foo" in product
    assert "measurements/group1/group2/variable_bar" in product
    assert "measurements/group1/group2bar" in product
    assert "measurements/group1/group2barfoo" in product


@pytest.mark.unit
def test_coordinates(product):
    c1_coords = ["/coordinates/coord_a"]
    c2_coords = ["/coordinates/g1/coord_c", "/coordinates/coord_d"]

    assert_has_coords(product["measurements/group1/variable_a"], [])
    assert_has_coords(product["measurements/group1"], c1_coords + c2_coords)
    assert_has_coords(product["measurements/group1/group2/variable_c"], c1_coords + c2_coords)
    assert_has_coords(product["measurements/group1/group2"], c1_coords)
    assert_has_coords(product["measurements"], [])


@pytest.mark.unit
def test_attributes(product):
    test_dict = {"a": 344, "b/c": None, "b": EOGroup}
    attr = product["measurements"].attrs
    attr.update(test_dict)
    assert test_dict == product["measurements"].attrs

    attr = product["measurements/group1/variable_a"].attrs
    attr.update(test_dict)
    assert test_dict == product["measurements/group1/variable_a"].attrs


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

    with (
        patch.object(EmptyTestStore, "__delitem__", return_value=None) as del_method,
        patch.object(EmptyTestStore, "__contains__", return_value=True) as in_method,
    ):
        del product["false_key"]
        del_method.assert_called_once()
        in_method.assert_called_once()


@pytest.mark.unit
def test_invalid_dataset():
    with pytest.raises(TypeError):
        EOGroup(variables={1: EOVariable(data=np.array([3]))})
    EOGroup(variables={"1": EOVariable(data=np.array([3]))})


@pytest.mark.unit
def test_create_product_on_memory():
    product = init_product("product_name")

    with pytest.raises(StoreNotDefinedError):
        product.open(mode=OpeningMode.CREATE)

    with pytest.raises(StoreNotDefinedError):
        product._store_key("a key")

    with pytest.warns(UserWarning):
        product.write()

    assert product._store is None, "store must be None"


@pytest.mark.unit
def test_write_product(product):
    with pytest.raises(StoreNotOpenError):
        product.write()

    def print_key_val(key, value):
        print(key, value)

    with (
        patch.object(EmptyTestStore, "__setitem__", side_effect=print_key_val, return_value=None) as mock_method,
        product.open(mode=OpeningMode.CREATE),
    ):
        product.write()

    assert mock_method.call_count == 21
    assert product._store is not None, "store must be register_requested_parameter"

    product._store = None
    with pytest.raises(StoreNotDefinedError):
        product.write()
    with pytest.raises(StoreNotDefinedError):
        product.measurements.write()


@pytest.mark.unit
def test_load_product(product):
    with pytest.raises(StoreNotOpenError):
        product.load()

    with (
        patch.object(EmptyTestStore, "__getitem__", return_value=(EOGroup())) as mock_method,
        product.open(mode=OpeningMode.OPEN),
    ):
        product.load()

    assert mock_method.call_count == 1
    assert product._store is not None, "store must be register_requested_parameter"

    product._store = None
    with pytest.raises(StoreNotDefinedError):
        product.load()


@pytest.mark.unit
def test_product_must_have_mandatory_group():
    product = EOProduct("product_name")
    assert product._store is None, "store must be None"

    with pytest.raises(InvalidProductError):
        product.validate()
    assert not product.is_valid()

    for group in product.MANDATORY_FIELD:
        product[group] = EOGroup(group)

    product.validate()
    assert product.is_valid()


@pytest.mark.unit
def test_product_tree(product, capsys):
    product.tree()
    # captured = capsys.readouterr()
    # TODO to be refactored to output the tree in a str instead of std out, then the user does what he wants
    return
    """assert captured.out == (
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
    )"""


@pytest.mark.unit
def test_hierarchy_html(product: EOProduct):
    tree = etree.HTML(product._repr_html_())
    print(product._repr_html_())
    tree_structure = compute_tree_structure(tree)
    print(tree_structure)
    result_structure = {
        "product_name": {
            "coordinates": {
                "coord_a": {
                    "dims": ("c1",),
                    "attrs": {},
                    "coords": [],
                },
                "coord_b": {
                    "dims": ("c3",),
                    "attrs": {},
                    "coords": [],
                },
                "coord_d": {
                    "dims": ("c2",),
                    "attrs": {},
                    "coords": [],
                },
                "g1": {
                    "coord_c": {
                        "attrs": {},
                        "coords": [],
                        "dims": ("c2",),
                    },
                    "dims": (),
                    "attrs": {},
                    "coords": [],
                },
                "dims": (),
                "attrs": {},
                "coords": [],
            },
            "measurements": {
                "group1": {
                    "group2": {
                        "variable_b": {"dims": (), "attrs": {}, "coords": []},
                        "variable_c": {
                            "dims": ("c1", "c2"),
                            "attrs": {},
                            "coords": [],
                        },
                        "variable_d": {
                            "dims": ("dim_0", "dim_1"),
                            "attrs": {},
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
                        "start_datetime": "2021-01-01T01:01:01",
                        "end_datetime": "2021-01-01T01:01:01",
                        "platform": "S2B",
                        "sat:relative_orbit": 128,
                        "eopf:timeline": "NR",
                    },
                },
            },
            "coords": [],
        },
    }
    print(tree_structure)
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
def test_group_to_product(product):
    with pytest.raises(NotImplementedError):
        product.measurements.to_product()


@pytest.mark.unit
@pytest.mark.parametrize(
    "mapping_filename, expected_invalid",
    [
        #    (lazy_fixture("S01SIWOCN_MAPPING"),2),
        # todo: temporary : until S2 mapping fix
        (lazy_fixture("S02MSIL1C_MAPPING"), 8),
        (lazy_fixture("S03OLCEFR_MAPPING"), 2),  # invalid for other_metadata, processing_history and stac_discovery
        (lazy_fixture("S03SLSRBT_MAPPING"), 3),
        (lazy_fixture("S03SYNL2__MAPPING"), 2),
    ],
)
def test_short_name(product, mapping_filename, expected_invalid):
    # "", "/" target_path , and single target multi mapping short name collision are expected_invalid.
    # short name colision on different target_path  are the main other cause of real invalid short_names

    type = ""
    with open(mapping_filename) as f:
        mappin_data = json.load(f)
        mapping_count = len(mappin_data["data_mapping"])
        type = mappin_data["recognition"]["product_type"]

    product.set_type(type)
    for short_name, path in product.short_names.items():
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
    assert len(product.short_names) == mapping_count - expected_invalid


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
        product["measurements/image"][i] = EOVariable(i, data=np.random.sample(size=(20, 20)))
    product.coordinates["lat"] = EOVariable("lat", data=range(20))
    product.coordinates["lon"] = EOVariable("lon", data=range(20))
    return product


@pytest.mark.unit
@pytest.mark.parametrize(
    "container, region, geo_region, variables, reference",
    [
        # Region
        (lazy_fixture("indexable_eoproduct"), (0, 0, 10, 10), None, None, None),
        (lazy_fixture("indexable_eoproduct"), (3, 3, 10, 17), None, None, None),
        (
            lazy_fixture("indexable_eoproduct"),
            (3, 1, 10, 17),
            None,
            list(map(lambda x: f"/measurements/image/{x:02d}", range(0, 20, 3))),
            "/measurements/image/01",
        ),
        (lazy_fixture("indexable_eoproduct"), (3, 1, 10, 17), None, None, "/measurements/image/01"),
        (
            lazy_fixture("indexable_eoproduct"),
            (3, 1, 10, 17),
            None,
            list(map(lambda x: f"/measurements/image/{x:02d}", range(0, 20, 3))),
            None,
        ),
        # GeoRegion
        (lazy_fixture("indexable_geo_eoproduct"), None, (12, 12, 3, 3), None, None),
        (
            lazy_fixture("indexable_geo_eoproduct"),
            None,
            (12, 12, 3, 3),
            list(map(lambda x: f"/measurements/image/{x:02d}", range(0, 20, 3))),
            "/measurements/image/01",
        ),
        (lazy_fixture("indexable_geo_eoproduct"), None, (12, 12, 3, 3), None, "/measurements/image/01"),
        (
            lazy_fixture("indexable_geo_eoproduct"),
            None,
            (12, 12, 3, 3),
            list(map(lambda x: f"/measurements/image/{x:02d}", range(0, 20, 3))),
            None,
        ),
    ],
)
def test_indexing_and_filtering(
    container: EOGroup,
    region: Optional[tuple[int, int, int, int]],
    geo_region: Optional[tuple[float, ...]],
    variables: Optional[list[str]],
    reference: Optional[str],
):
    real_region = region
    if geo_region:
        if not reference:
            ref = container._find_highest_resolution_variable(variables=variables)
        else:
            ref = container[reference]
        real_region = container.determine_pixel_region(ref, geo_region)
    x = container.subset(region=region, geo_region=geo_region, variables=variables, reference=reference)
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


@pytest.mark.unit
@pytest.mark.parametrize(
    "testdata_lat, testdata_lon, geo_region, expected",
    [
        (np.array([60, 58, 56, 54, 52, 50]), np.array([178, 179, 180, -179, -178]), (178.5, 53, 3, 4), (1, 2, 3, 2)),
        (
            np.tile(np.array([60, 58, 56, 54, 52, 50]), (5, 1)).T,
            np.tile(np.array([178, 179, 180, -179, -178]), (6, 1)),
            (178.5, 53, 3, 4),
            (1, 2, 3, 2),
        ),
    ],
)
def test_determine_pixel_region(testdata_lat, testdata_lon, geo_region, expected):
    product = EOProduct("dummy")
    product["measurements"] = EOGroup("measurements")
    product["coordinates"] = EOGroup("coordinates")
    product.coordinates["lat"] = EOVariable("lat", testdata_lat, dims=testdata_lat.shape)
    product.coordinates["lon"] = EOVariable("lon", testdata_lon, dims=testdata_lon.shape)
    ref = product.measurements["refl_1"] = EOVariable(
        "refl_1",
        np.arange(6 * 5).reshape((6, 5)),
        attrs={"coordinates": "lat lon"},
        dims=(6, 5),
    )
    region = product.determine_pixel_region(ref, geo_region)
    assert region == expected


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.parametrize(
    "input_data, geo_region, expected",
    [(lazy_fixture("S3_OL_1_ZARR"), (12.2, 45.25, 0.3, 0.3), (2420, 2314, 110, 128))],
)
def test_determine_pixel_region_venice(input_data, geo_region, expected):
    input_store = EOZarrStore(input_data)
    input_product = EOProduct("indexable_product", input_store)
    with input_product.open(storage_driver=input_store):
        reference = input_product.measurements.image.oa01_radiance  # type: ignore
        assert reference.attrs["coordinates"].endswith("latitude longitude")
        assert reference.attrs["coordinates"].split(" ")[-2:] == ["latitude", "longitude"]
        assert reference.dims == ("rows", "columns")
        assert reference.dims == input_product.coordinates.get("/").image_grid.latitude.dims  # type: ignore
        assert reference.dims == input_product.coordinates.get("/").image_grid.longitude.dims  # type: ignore
        region = input_product.determine_pixel_region(
            input_product.measurements.image.oa01_radiance,
            geo_region,
        )
    assert region == expected


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.parametrize(
    "input_data, region",
    [
        (lazy_fixture("S3_OL_1_ZARR"), (2420, 2314, 110, 128)),
    ],
)
def test_subset_product(input_data, region):
    input_store = EOZarrStore(input_data)
    with EOProduct("product", input_store).open(storage_driver=input_store) as input_product:
        assert cast(EOVariable, input_product.measurements.image.oa01_radiance).has_higher_resolution(None)
        output_product = input_product.subset(
            region,
        )
        assert isinstance(output_product, EOProduct)
        assert output_product.name == input_product.name


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.parametrize("input_data, geo_region", [(lazy_fixture("S3_OL_1_ZARR"), (12.2, 45.5, 0.3, 0.3))])
def test_subset_geo(input_data, geo_region):
    """
    Unit test that calls the subset processor prototype.
    It verifies that the output is written (which pulls processing)
    and that there are no exceptions raised.
    """
    input_store = EOZarrStore(input_data)
    with EOProduct("product", input_store).open(storage_driver=input_store) as input_product:
        reference = cast(EOVariable, input_product.measurements.image.oa01_radiance)
        assert reference.has_higher_resolution(None)
        assert reference.attrs["coordinates"].endswith("latitude longitude")
        assert reference.attrs["coordinates"].split(" ")[-2:] == ["latitude", "longitude"]
        assert reference.dims == ("rows", "columns")
        assert reference.dims == input_product.coordinates.get("/").image_grid.latitude.dims  # type: ignore
        assert reference.dims == input_product.coordinates.get("/").image_grid.longitude.dims  # type: ignore
        output_product = input_product.subset(
            geo_region=geo_region,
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
    input_store = EOZarrStore(input_data)
    with EOProduct("product", input_store).open(storage_driver=input_store) as input_product:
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
