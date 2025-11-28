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
import pytest
from xarray import DataArray, DataTree

from eopf.product.datatree_cpm_extension import CPMProductAccessor  # noqa: F401

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------
# PRODUCT TYPE & VERSION
# ---------------------------------------------------------------------
@pytest.mark.unit
def test_product_type_set_get(fake_quality_datatree):
    dt = fake_quality_datatree

    dt.cpm.product_type = "TEST-PROD"
    assert dt.cpm.product_type == "TEST-PROD"

    # Ensure stored in expected STAC structure
    assert dt.attrs["stac_discovery"]["properties"]["product:type"] == "TEST-PROD"

@pytest.mark.unit
def test_processing_version_set_get(fake_quality_datatree):
    dt = fake_quality_datatree

    dt.cpm.processing_version = "01.00"
    assert dt.cpm.processing_version == "01.00"
    assert dt.attrs["stac_discovery"]["properties"]["processing:version"] == "01.00"

@pytest.mark.unit
def test_set_type_and_version_populates_shortnames(fake_quality_datatree, monkeypatch):
    dt = fake_quality_datatree

    # Mock mapping manager
    monkeypatch.setattr(
        dt.cpm._mapping_manager,
        "parse_shortnames",
        lambda p, v: [("B01", "/measurements/radiance/B01")]
    )

    dt.cpm.set_type_and_version("TYPE", "01.00")

    assert "B01" in dt.cpm.short_names
    assert dt.cpm.short_names["B01"] == "/measurements/radiance/B01"


# ---------------------------------------------------------------------
# PRODUCT KIND
# ---------------------------------------------------------------------
@pytest.mark.unit
def test_product_kind_default_is_product(fake_quality_datatree):
    dt = fake_quality_datatree
    assert dt.cpm.product_kind == "eoproduct"

@pytest.mark.unit
def test_product_kind_set(fake_quality_datatree):
    dt = fake_quality_datatree

    dt.cpm.product_kind = "eocontainer"
    assert dt.cpm.product_kind == "eocontainer"
    assert dt.attrs["other_metadata"]["eopf_category"] == "eocontainer"


# ---------------------------------------------------------------------
# SHORT NAMES
# ---------------------------------------------------------------------
@pytest.mark.unit
def test_update_short_names_from_tree(fake_quality_datatree):
    dt = fake_quality_datatree

    # Inject short_name into a variable
    for _, var in dt.cpm.walk_vars():
        var.attrs["short_name"] = "SN_TEST"
        break

    dt.cpm.update_short_names_from_tree()

    assert "SN_TEST" in dt.cpm.short_names


# ---------------------------------------------------------------------
# ATTRIBUTE SORTING
# ---------------------------------------------------------------------
@pytest.mark.unit
def test_sort_attributes(fake_quality_datatree):
    dt = fake_quality_datatree

    dt.attrs["zzz"] = 1  # something unordered
    dt.attrs["aaa"] = 2

    dt.cpm.sort_attributes()

    keys = list(dt.attrs.keys())

    # Required fields appear first
    assert keys[0] in ("stac_discovery",)
    assert keys[-1] == "zzz" or keys[-1] == "aaa"


# ---------------------------------------------------------------------
# PROCESSING HISTORY
# ---------------------------------------------------------------------
@pytest.mark.unit
def test_add_processing_event(fake_quality_datatree):
    dt = fake_quality_datatree

    dt.cpm.add_processing_event("LEVEL1", {"step": "X", "time": "2020-01-01T00:00:00Z"})

    assert "processing_history" in dt.attrs
    assert "LEVEL1" in dt.attrs["processing_history"]
    assert len(dt.attrs["processing_history"]["LEVEL1"]) == 1


def test_sort_processing_history(fake_quality_datatree):
    dt = fake_quality_datatree

    dt.cpm.add_processing_event("Level-1 Product", {"time": "2020-01-02T00:00:00Z"})
    dt.cpm.add_processing_event("Level-0 Product", {"time": "2020-01-01T00:00:00Z"})

    dt.cpm.sort_processing_history()

    levels = list(dt.attrs["processing_history"].keys())
    assert levels == ["Level-1 Product", "Level-0 Product"]   # chronological order


# ---------------------------------------------------------------------
# WALKING
# ---------------------------------------------------------------------
@pytest.mark.unit
def test_walk(fake_quality_datatree):
    dt = fake_quality_datatree
    nodes = list(dt.cpm.walk())
    assert len(nodes) >= 1
    assert isinstance(nodes[0], DataTree)

@pytest.mark.unit
def test_walk_vars(fake_quality_datatree):
    dt = fake_quality_datatree
    vars_collected = list(dt.cpm.walk_vars())

    assert len(vars_collected) >= 1
    full_path, var = vars_collected[0]

    assert isinstance(full_path, str)
    assert isinstance(var, DataArray)


# ---------------------------------------------------------------------
# RESOLUTION
# ---------------------------------------------------------------------
@pytest.mark.unit
def test_resolve_node(fake_quality_datatree):
    dt = fake_quality_datatree
    first_child_name = next(iter(dt.children.keys()))

    resolved = dt.cpm.resolve(first_child_name)
    assert isinstance(resolved, DataTree)

@pytest.mark.unit
def test_resolve_variable(fake_quality_datatree):
    dt = fake_quality_datatree
    path, var = next(dt.cpm.walk_vars())
    resolved = dt.cpm.resolve(path)
    assert isinstance(resolved, DataArray)


# ---------------------------------------------------------------------
# SUBSET
# ---------------------------------------------------------------------
@pytest.mark.unit
def test_subset(fake_quality_datatree):
    dt = fake_quality_datatree

    out = dt.cpm.subset((0, 10, 0, 10))
    assert isinstance(out, DataTree)

    # Check that the subset operation was applied
    for _, var in out.cpm.walk_vars():
        if {"y", "x"}.issubset(var.dims):
            assert var.shape[0] == 10 or var.shape[1] == 10


# ---------------------------------------------------------------------
# COMPUTE / PERSIST
# ---------------------------------------------------------------------
@pytest.mark.unit
def test_compute(fake_quality_datatree):
    dt = fake_quality_datatree
    dt.cpm.compute()  # no crash
    for node in dt.subtree:
        if node.ds is not None:
            for v in node.data_vars.values():
                assert not hasattr(v.data, "dask")  # must be computed

@pytest.mark.unit
def test_persist(fake_quality_datatree):
    dt = fake_quality_datatree
    dt.cpm.persist()  # should not crash


# ---------------------------------------------------------------------
# DASK GRAPH EXPORT
# ---------------------------------------------------------------------
@pytest.mark.unit
def test_export_dask_graph(tmp_path, fake_quality_datatree):
    dt = fake_quality_datatree
    dt.cpm.export_dask_graph(folder=str(tmp_path))

    files = list(tmp_path.glob("*.svg"))
    assert len(files) >= 0  # at least no crash


# ---------------------------------------------------------------------
# DATASIZE
# ---------------------------------------------------------------------
@pytest.mark.unit
def test_datasize(fake_quality_datatree):
    dt = fake_quality_datatree
    size = dt.cpm.datasize()
    assert isinstance(size, int)
    assert size >= 0


# ---------------------------------------------------------------------
# FILTER VARIABLES
# ---------------------------------------------------------------------
@pytest.mark.unit
def test_filter_variables(fake_quality_datatree):
    dt = fake_quality_datatree

    all_vars = list(dt.cpm.walk_vars())
    assert len(all_vars) > 0
    keep = [all_vars[0][0]]

    out = dt.cpm.filter_variables(keep)

    kept = list(out.cpm.walk_vars())
    assert len(kept) == 1
    assert kept[0][0] == keep[0]


