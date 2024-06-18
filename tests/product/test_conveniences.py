import os
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
import xarray as xr
import zarr
import zarr.hierarchy
from datatree import DataTree

from eopf.common.file_utils import AnyPath
from eopf.product.conveniences import (
    create_dtree_from_zarr_group,
    open_datatree,
    path_leaf,
)
from tests.data_retrieval import (
    S3_CONFIG_REAL,
    S3_TEST_DATA_PATH,
    S3_TEST_DATA_PROTOCOL,
)


@pytest.mark.unit
@pytest.mark.parametrize(
    "path, expected, environment",
    [
        ("/path/to/file.txt", "file", "posix"),
        ("/another/path/to/file", "file", "posix"),
        ("file.txt", "file", "posix"),
        ("file", "file", "posix"),
        ("/path/to/directory/", "", "posix"),
        ("C:\\path\\to\\file.txt", "file", "nt"),
        ("C:\\path\\to\\file", "file", "nt"),
        ("C:\\path\\to\\directory\\", "", "nt"),
        ("/path/to/.hiddenfile", ".hiddenfile", "posix"),
        ("/path/to/.hiddenfile.ext", ".hiddenfile", "posix"),
        ("", "", "posix"),
        ("/", "", "posix"),
        ("relative/path/to/file.txt", "file", "posix"),
        ("relative/path/to/file", "file", "posix"),
    ],
)
def test_path_leaf(path, expected, environment):
    if os.name != environment:
        print(f"Skipping test on {os.name} environment, required: {environment}")
    else:
        assert path_leaf(path) == expected


# Helper function to create a mock zarr group
def create_mock_zarr_group(is_group=True, num_children=0):
    group = MagicMock(spec=zarr.hierarchy.Group)
    if is_group:
        group.items.return_value = {
            f"child_{i}": create_mock_zarr_group(is_group=(i % 2 == 0)) for i in range(num_children)
        }.items()
    else:
        group.items.return_value = {}
    return group


@pytest.mark.unit
@pytest.mark.parametrize(
    "is_group,num_children,expected_names",
    [
        (True, 0, ["sample"]),
        (True, 2, ["sample", "child_0", "child_1"]),
        (True, 3, ["sample", "child_0", "child_1", "child_2"]),
        (False, 0, ["sample"]),
    ],
)
@patch("xarray.open_zarr")
@patch("datatree.DataTree")
def test_create_dtree_from_zarr_group(mock_datatree, mock_open_zarr, is_group, num_children, expected_names):
    mock_open_zarr.return_value = xr.Dataset()
    root_group = create_mock_zarr_group(is_group=is_group, num_children=num_children)
    root_name = "sample"

    data_tree = create_dtree_from_zarr_group(root_group, root_name)
    assert isinstance(data_tree, MagicMock)

    if is_group and num_children == 0:
        mock_datatree.assert_called_once_with(children={}, name="sample")
    else:
        for call in mock_datatree.call_args_list:
            assert call.kwargs["name"] in expected_names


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
    dt = open_datatree(path_obj)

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
