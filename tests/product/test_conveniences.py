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
import numpy as np
import pytest
import zarr
import zarr.hierarchy
from xarray.core.datatree import DataTree

from eopf.common.dtree_utils import (
    create_dtree_from_zarr_group,
    open_datatree,
    open_eop_datatree,
)
from eopf.common.file_utils import AnyPath
from tests.data_retrieval import (
    S3_CONFIG_REAL,
    S3_TEST_DATA_PATH,
    S3_TEST_DATA_PROTOCOL,
)


@pytest.mark.unit
@pytest.mark.real_s3
@pytest.mark.parametrize(
    "url, config, id, dict_empty_children_expect",
    [
        (
            f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test.zarr",
            S3_CONFIG_REAL,
            "product1",
            {"product1": True, "coordinates": True, "measurements": True, "radiances": False},
        ),
        (
            f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/S03SLSRBT_20191227T124111_0179_A109_T248.zarr",
            S3_CONFIG_REAL,
            "product2",
            {
                "product2": False,
                "conditions": True,
                "processing": True,
                "anadir": False,
                "orphan": False,
                "quality": True,
            },
        ),
    ],
)
def test_create_dtree_from_zarr_group2(url, config, id, dict_empty_children_expect):
    path_obj = AnyPath(url, **dict(config))
    zarr_store = path_obj._fs.get_mapper(path_obj.path)
    root_group = zarr.open_group(zarr_store, mode="r")

    data_tree = create_dtree_from_zarr_group(root_group, id)
    dict_empty_children_from_datatree = dict()
    for node in data_tree.subtree:
        dict_empty_children_from_datatree[node.name] = node.is_empty
    for node_name, is_node_empty in dict_empty_children_expect.items():
        assert dict_empty_children_from_datatree[node_name] == is_node_empty


@pytest.mark.unit
@pytest.mark.real_s3
@pytest.mark.parametrize(
    "url, config",
    [
        (f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test.zarr", S3_CONFIG_REAL),
    ],
)
def test_open_eop_datatree(url, config):
    path_obj = AnyPath(url, **dict(config))
    dt = open_eop_datatree(path_obj, "olci_zarr_test")

    # Define the expected structure
    expected_datatree = DataTree(name="olci_zarr_test")
    expected_datatree["coordinates"] = DataTree(name="coordinates")
    expected_datatree["measurements"] = DataTree(name="measurements")
    expected_datatree["measurements"]["radiances"] = DataTree(name="radiances")

    # Add expected dimensions and data variables
    radiances = expected_datatree["measurements"]["radiances"]
    radiances["Oa00"] = np.empty((2, 2), dtype=np.float64)
    radiances["Oa01"] = np.empty((2, 2), dtype=np.float64)
    radiances["Oa02"] = np.empty((2, 2), dtype=np.float64)
    radiances["Oa03"] = np.empty((2, 2), dtype=np.float64)
    radiances["Oa04"] = np.empty((2, 2), dtype=np.float64)

    # Assert that the resulting DataTree matches the expected structure
    assert dt.name == expected_datatree.name
    assert set(dt.keys()) == set(expected_datatree.keys())
    assert set(dt["measurements"].keys()) == set(expected_datatree["measurements"].keys())
    assert set(dt["measurements"]["radiances"].data_vars.keys()) == set(
        expected_datatree["measurements"]["radiances"].data_vars.keys(),
    )

    for var in dt["measurements"]["radiances"].data_vars:
        assert dt["measurements"]["radiances"][var].shape == expected_datatree["measurements"]["radiances"][var].shape
        assert dt["measurements"]["radiances"][var].dtype == expected_datatree["measurements"]["radiances"][var].dtype


@pytest.mark.unit
@pytest.mark.real_s3
@pytest.mark.parametrize(
    "url, config",
    [
        (f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test.zarr", S3_CONFIG_REAL),
    ],
)
def test_open_datatree(url, config):
    path_obj = AnyPath(url, **dict(config))
    dt = open_datatree(path_obj, "olci_zarr_test")

    # Define the expected structure
    expected_datatree = DataTree(name="olci_zarr_test")
    expected_datatree["coordinates"] = DataTree(name="coordinates")
    expected_datatree["measurements"] = DataTree(name="measurements")
    expected_datatree["measurements"]["radiances"] = DataTree(name="radiances")

    # Add expected dimensions and data variables
    radiances = expected_datatree["measurements"]["radiances"]
    radiances["Oa00"] = np.empty((2, 2), dtype=np.float64)
    radiances["Oa01"] = np.empty((2, 2), dtype=np.float64)
    radiances["Oa02"] = np.empty((2, 2), dtype=np.float64)
    radiances["Oa03"] = np.empty((2, 2), dtype=np.float64)
    radiances["Oa04"] = np.empty((2, 2), dtype=np.float64)

    # Assert that the resulting DataTree matches the expected structure
    assert dt.name == expected_datatree.name
    assert set(dt.keys()) == set(expected_datatree.keys())
    assert set(dt["measurements"].keys()) == set(expected_datatree["measurements"].keys())
    assert set(dt["measurements"]["radiances"].data_vars.keys()) == set(
        expected_datatree["measurements"]["radiances"].data_vars.keys(),
    )

    for var in dt["measurements"]["radiances"].data_vars:
        assert dt["measurements"]["radiances"][var].shape == expected_datatree["measurements"]["radiances"][var].shape
        assert dt["measurements"]["radiances"][var].dtype == expected_datatree["measurements"]["radiances"][var].dtype


@pytest.mark.unit
@pytest.mark.real_s3
@pytest.mark.parametrize(
    "url, config, id",
    [
        (
            f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/S03SLSRBT_20191227T124111_0179_A109_T248.zarr",
            S3_CONFIG_REAL,
            "product",
        ),
    ],
)
def test_create_dtree_from_zarr_group3(url, config, id):
    path_obj = AnyPath(url, **dict(config))
    zarr_store = path_obj._fs.get_mapper(path_obj.path)
    root_group = zarr.open_group(zarr_store, mode="r")
    data_tree = create_dtree_from_zarr_group(root_group, id, mask_and_scale=False)

    for gp in data_tree.groups:
        group = data_tree[gp]
        for var in group.data_vars:
            variable = group.data_vars[var]
            assert variable.attrs.get("_FillValue", None) is not None
