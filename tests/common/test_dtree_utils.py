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
import os

import numpy as np
import pandas as pd
import pytest
import xarray
import zarr
from dask.array import Array
from xarray.testing import assert_equal

from eopf.common.constants import SHORT_NAME, ZARR_EOV_ATTRS
from eopf.common.dtree_utils import (
    open_datatree, open_eop_datatree,
    write_datatree,
)
from eopf.common.file_utils import AnyPath
from tests.utils import assert_contain


@pytest.fixture
def zarr_file(OUTPUT_DIR: str):
    file_name = os.path.join(OUTPUT_DIR, "test_zarr_files_.zarr")
    dims = "_ARRAY_DIMENSIONS"
    shn = SHORT_NAME
    eova = ZARR_EOV_ATTRS

    root = zarr.open(file_name, mode="w")
    root.attrs["top_level"] = True
    root.attrs["other_metadata"] = {"eopf_category": "eoproduct"}
    root.create_group("coordinates")

    root["coordinates"].attrs["description"] = "coordinates Data Group"
    root["coordinates"].create_group("grid")
    root["coordinates"].create_group("tie_point")
    xarray.Dataset(
        {
            "radiance": (("rows", "columns"), np.zeros((2, 3))),
            "orphan": (("depths", "length"), np.zeros((2, 3))),
        },
    ).to_zarr(
        store=f"{file_name}/coordinates/grid",
        mode="a",
    )
    xarray.Dataset(
        {
            "radiance": (("rows", "columns"), np.zeros((2, 3))),
            "orphan": (("depths", "length"), np.zeros((2, 3))),
        },
    ).to_zarr(
        store=f"{file_name}/coordinates/tie_point",
        mode="a",
    )

    root.create_group("measurements")
    root["measurements"].attrs["description"] = "measurements Data Group"
    root["measurements"].create_group("geo_position")
    root["measurements"]["geo_position"].create_group("altitude")
    root["measurements"]["geo_position"].create_group("latitude")
    root["measurements"]["geo_position"].create_group("longitude")

    xarray.Dataset(
        {
            "polarian": xarray.DataArray(
                [[12, 4], [3, 8]],
                attrs={dims: ["rows", "dim2"], eova: {shn: "alt_pol"}},
            ),
            "cartesian": xarray.DataArray(
                [[5, -3], [-55, 66]],
                attrs={dims: ["rows", "dim2"], eova: {shn: "alt_cart"}},
            ),
        },
    ).to_zarr(store=f"{file_name}/measurements/geo_position/altitude", mode="a")
    xarray.Dataset(
        {
            "polarian": xarray.DataArray([[1, 2], [3, 4]], attrs={dims: ["rows", "dim2"], eova: {shn: "lat_pol"}}),
            "cartesian": xarray.DataArray(
                [[9, 7], [-12, 81]],
                attrs={dims: ["rows", "dim2"], eova: {shn: "lat_cart"}},
            ),
        },
    ).to_zarr(store=f"{file_name}/measurements/geo_position/latitude", mode="a")
    xarray.Dataset(
        {
            "polarian": xarray.DataArray(
                [[6, 7, 8], [2, 1, -6]],
                attrs={dims: ["rows", "columns"], eova: {shn: "lon_pol"}},
            ),
            "cartesian": xarray.DataArray(
                [[25, 0, 11], [-5, 72, 44]],
                attrs={dims: ["rows", "columns"], eova: {shn: "lon_cart"}},
            ),
        },
    ).to_zarr(store=f"{file_name}/measurements/geo_position/longitude", mode="a")
    zarr.consolidate_metadata(root.store)
    return file_name


@pytest.mark.unit
def test_open_eop_datatree(zarr_file: str):
    dtree = open_eop_datatree(product_anypath=AnyPath.cast(zarr_file), product_id="a_product", chunks="auto")
    assert dtree is not None
    print(type(dtree["/coordinates/grid/orphan"].data))
    assert isinstance(dtree["/coordinates/grid/orphan"].data, Array)
    validate_zarr_product_load_dtree(dtree)


@pytest.mark.unit
def test_open_datatree(zarr_file: str):
    dtree = open_datatree(product_anypath=AnyPath.cast(zarr_file), product_id="a_product", chunks="auto")
    assert dtree is not None
    print(type(dtree["/coordinates/grid/orphan"].data))
    assert isinstance(dtree["/coordinates/grid/orphan"].data, Array)
    validate_zarr_product_load_dtree(dtree)


@pytest.fixture
def dtree_mem():
    # Create coordinates
    time = pd.date_range("2024-01-01", periods=3)
    lat = [10, 20]
    lon = [100, 110]
    bands = ["B02", "B03", "B04", "B08"]

    # Create synthetic temperature data
    temperature = xarray.DataArray(
        np.random.rand(3, 2, 2),
        coords={"time": time, "lat": lat, "lon": lon},
        dims=["time", "lat", "lon"],
        name="temperature",
    )
    temperature_ds = xarray.Dataset({"temperature": temperature})

    # Create synthetic reflectance data
    reflectance = xarray.DataArray(
        np.random.rand(3, 4, 2, 2),
        coords={"time": time, "band": bands, "lat": lat, "lon": lon},
        dims=["time", "band", "lat", "lon"],
        name="reflectance",
    )
    measurements_ds = xarray.Dataset({"reflectance": reflectance})

    # Create DataTree
    tree = xarray.DataTree(name="groot")
    tree["temperature"] = xarray.DataTree(dataset=temperature_ds)
    tree["measurements"] = xarray.DataTree(dataset=measurements_ds)
    tree.attrs["stac_discovery"] = {}
    tree.attrs["other_metadata"] = {}

    #    assert product.is_valid()
    tree.attrs["stac_discovery"] = {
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
                [[50.28376, -13.843143], [47.965759, -13.308908], [48.387905, -11.565237], [50.69191, -12.0927]],
            ],
            "type": "Polygon",
        },
        "gsd": "1000",
        "bbox": [50.69191, -13.843143, 47.965759, -11.565237],
        "properties": {
            "collection": {},
            "datetime": None,
            "start_datetime": "2022-06-14T13:00:43.459284Z",
            "end_datetime": "2022-06-14T13:03:43.459284Z",
            "created": "2022-06-14T13:57:37Z",
            "platform": "sentinel-3A",
            "instrument": "slstr",
            "mission": "sentinel-3",
            "sat:anx_datetime": "2022-06-14T12:40:20.457854",
            "sat:absolute_orbit": 32936,
            "sat:relative_orbit": 238,
            "sat:orbit_state": "ascending",
            "sat:platform_international_designator": "2016-011A",
            "eopf:instrument_mode": "Earth Observation",
            "eopf:datatake_id": "350542",
            "product:type": "S3SLSLST",
            "product:timeliness": "PT1H30M",
            "processing:facility": "ESA S3MPC",
            "processing:software": {"Sentinel-1 IPF": "002.71"},
            "processing:level": "L2",
            "providers": [{"name": "S3MPC", "roles": ["processor"]}, {"name": "ACRI-ST", "roles": ["producer"]}],
        },
        "links": [{"rel": "self", "href": "./.zattrs.json", "type": "application/json"}],
        "assets": {},
    }
    return tree


@pytest.mark.unit
def test_write_datatree(dtree_mem: xarray.DataTree, OUTPUT_DIR):
    assert dtree_mem is not None
    assert isinstance(dtree_mem, xarray.DataTree)

    write_datatree(dtree_mem, AnyPath.cast(os.path.join(OUTPUT_DIR, "test_zarr_dtree_.zarr")))

    dtree_read = open_eop_datatree(AnyPath.cast(os.path.join(OUTPUT_DIR, "test_zarr_dtree_.zarr")), product_id="groot")

    assert dtree_read is not None
    # Compare trees
    compare_dtrees(dtree_mem, dtree_read)


def compare_dtrees(tree1, tree2):
    assert tree1.name == tree2.name

    if tree1.ds is not None and tree2.ds is not None:
        assert_equal(tree1.ds, tree2.ds)
        assert tree1.attrs == tree2.attrs
    elif tree1.ds is None and tree2.ds is None:
        pass
    else:
        raise AssertionError(f"Mismatch in dataset presence at node '{tree1.name}'")

    assert set(tree1.children) == set(tree2.children)
    for child_name in tree1.children:
        compare_dtrees(tree1[child_name], tree2[child_name])


def validate_zarr_product_load_dtree(dtree):
    assert dtree.attrs["top_level"]
    assert_contain(dtree, "measurements", xarray.DataTree)
    assert dtree["measurements"].attrs["description"] == "measurements Data Group"
    assert_contain(dtree.measurements, "geo_position", xarray.DataTree, "/measurements/")
    assert_contain(
        dtree.measurements.geo_position,
        "altitude",
        xarray.DataTree,
        "/measurements/geo_position/",
    )
    assert_contain(
        dtree.measurements.geo_position,
        "latitude",
        xarray.DataTree,
        "/measurements/geo_position/",
    )
    assert_contain(
        dtree.measurements.geo_position,
        "longitude",
        xarray.DataTree,
        "/measurements/geo_position/",
    )
    assert isinstance(dtree.measurements.geo_position.altitude.cartesian, xarray.DataArray)
    assert isinstance(dtree.measurements.geo_position.altitude.polarian, xarray.DataArray)
    assert isinstance(dtree.measurements.geo_position.latitude.cartesian, xarray.DataArray)
    assert isinstance(dtree.measurements.geo_position.latitude.polarian, xarray.DataArray)
    # assert_has_coords(product.measurements.geo_position.longitude.cartesian, coords)
    with pytest.raises(KeyError):
        dtree["measurements/group2"]
    with pytest.raises(KeyError):
        dtree["measurements/group1/variable_d"]
