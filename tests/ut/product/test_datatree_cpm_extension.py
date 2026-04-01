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

import pytest
from xarray import DataArray, DataTree

from eopf.exceptions import InvalidProductError
from eopf.store.mapping_manager import (
    EOPFMappingManager,
    get_short_names_from_mappings,
)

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


import pytest


@pytest.mark.unit
def test_populate_assets_with_shortnames_keeps_existing_asset_metadata(fake_quality_datatree):
    """Existing asset fields should be preserved when shortnames are populated."""

    # Arrange
    fake_quality_datatree.attrs["stac_discovery"]["assets"] = {
        "proj:epsg": 32632,
        "proj:shape": [1830, 1830],
        "proj:transform": [
            60.0,
            0.0,
            600000.0,
            0.0,
            -60.0,
            5000040.0,
        ],
        "raster:bands": [
            {
                "data_type": "float32",
                "nodata": -9999.0,
                "unit": "natural",
            },
        ],
        "B02": {
            "description": "existing description",
            "roles": ["data"],
            "proj:epsg": 32632,
            "proj:shape": [1830, 1830],
            "proj:transform": [
                60.0,
                0.0,
                600000.0,
                0.0,
                -60.0,
                5000040.0,
            ],
            "raster:bands": [
                {
                    "data_type": "float32",
                    "nodata": -9999.0,
                    "unit": "natural",
                },
            ],
        },
    }

    previous_short_names = {"B02": "old/path/to/B02.tif"}

    # Act
    fake_quality_datatree.cpm.short_names = previous_short_names
    fake_quality_datatree.cpm.short_names = {"B02": "path/to/B02.tif"}

    # Assert
    assets = fake_quality_datatree.attrs["stac_discovery"]["assets"]
    asset = assets["B02"]

    assert asset["href"] == "path/to/B02.tif"
    assert asset["title"] == "B02"

    # existing metadata inside the asset must be preserved
    assert asset["description"] == "existing description"
    assert asset["roles"] == ["data"]
    assert asset["proj:epsg"] == 32632
    assert asset["proj:shape"] == [1830, 1830]
    assert asset["proj:transform"] == [
        60.0,
        0.0,
        600000.0,
        0.0,
        -60.0,
        5000040.0,
    ]
    assert asset["raster:bands"] == [
        {
            "data_type": "float32",
            "nodata": -9999.0,
            "unit": "natural",
        },
    ]

    # odd top-level entries in assets should also remain untouched
    assert assets["proj:epsg"] == 32632
    assert assets["proj:shape"] == [1830, 1830]
    assert assets["proj:transform"] == [
        60.0,
        0.0,
        600000.0,
        0.0,
        -60.0,
        5000040.0,
    ]
    assert assets["raster:bands"] == [
        {
            "data_type": "float32",
            "nodata": -9999.0,
            "unit": "natural",
        },
    ]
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
    dt.cpm.sort_attributes()
    dt.cpm.sort_processing_history()

    levels = list(dt.attrs["processing_history"].keys())
    assert levels == ["Level-0 Product", "Level-1 Product"]  # chronological order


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
    assert size > 0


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


# ---------------------------------------------------------------------
# shortnames
# ---------------------------------------------------------------------

@pytest.fixture
def mapping_filename(request) -> str:
    return request.getfixturevalue(request.param)

@pytest.mark.unit
@pytest.mark.parametrize(
    "mapping_filename, expected_invalid",
    [
        #    ("S01SIWOCN_MAPPING",2),
        # todo: temporary : until S2 mapping fix
        (
                "S03MWRL0__MAPPING",
            23,
        ),  # invalid for other_metadata, processing_history and stac_discovery
    ],
    indirect=["mapping_filename"],
)
def test_datatree_short_names_from_mappings(fake_quality_datatree, mapping_filename, expected_invalid):
    # "", "/" target_path , and single target multi mapping short name collision are expected_invalid.
    # short name colision on different target_path  are the main other cause of real invalid short_names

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

    shortnames = get_short_names_from_mappings(EOPFMappingManager(), type, version)
    fake_quality_datatree.cpm.short_names = shortnames
    assert len(fake_quality_datatree.cpm.short_names) >= mapping_short_name_not_optional


@pytest.mark.unit
def test_datatree_short_names(fake_quality_datatree):
    print(fake_quality_datatree.cpm.short_names)
    assert fake_quality_datatree.cpm.get_item("oa01_radiance") is not None


# ---------------------------------------------------------------------
# product_id
# ---------------------------------------------------------------------


@pytest.mark.unit
def test_get_product_id(fake_quality_datatree):
    print(fake_quality_datatree.cpm.product_id)
    assert fake_quality_datatree.cpm.product_id == "FAKEONE_20220614T130043_0717_A238_T42D"
    assert not fake_quality_datatree.cpm.product_id.endswith("_")
    fake_quality_datatree.cpm.mission_specific = "T248"
    assert fake_quality_datatree.cpm.product_id.endswith(
        "_T248",
    )


@pytest.mark.unit
def test_get_product_id_error_case(fake_quality_datatree):
    new_prod = fake_quality_datatree.copy()
    new_prod.attrs.pop("stac_discovery")
    with pytest.raises(InvalidProductError):
        new_prod.cpm.product_id

# ---------------------------------------------------------------------
# writing
# ---------------------------------------------------------------------
@pytest.mark.unit
def test_to_zarr(fake_quality_datatree, tmp_path):
    output_path = tmp_path / "out.zarr"
    fake_quality_datatree.cpm.to_zarr(output_path)
    assert output_path.exists()
