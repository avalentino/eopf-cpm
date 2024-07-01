import os
from unittest.mock import MagicMock

import datatree
import numpy as np
import pytest
import xarray as xr
import zarr
import zarr.hierarchy
from datatree import DataTree

from eopf.common.constants import ROOT_PATH_DATATREE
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


# Sample fixture to create a mock Zarr group and dataset
@pytest.fixture
def mock_zarr_group(tmp_path):
    zarr_group_path = tmp_path / "test_zarr_group.zarr"
    zgroup = zarr.group(str(zarr_group_path))
    # Create some subgroups and datasets
    zgroup.create_group("subgroup1")
    zgroup.create_group("subgroup2")
    ds = xr.Dataset({"data": ("dim", [1, 2, 3])})
    ds.to_zarr(str(zarr_group_path / "subgroup1"), mode="w")
    ds.to_zarr(str(zarr_group_path / "subgroup2"), mode="w")
    return str(zarr_group_path)


@pytest.mark.unit
@pytest.mark.parametrize(
    "product_path,product_name,expected_group_names,expected_data_vars,expect_error",
    [
        (
            pytest.lazy_fixture("mock_zarr_group"),
            "product1",
            [ROOT_PATH_DATATREE, "subgroup1", "subgroup2"],
            "data",
            None,
        ),
        ("non_existent_path.zarr", "product2", None, None, pytest.raises(zarr.errors.GroupNotFoundError)),
        (pytest.lazy_fixture("mock_zarr_group"), "", [ROOT_PATH_DATATREE, "subgroup1", "subgroup2"], "data", None),
        (
            pytest.lazy_fixture("mock_zarr_group"),
            "product3",
            [ROOT_PATH_DATATREE, "subgroup1", "subgroup2"],
            "data",
            None,
        ),
    ],
)
def test_create_dtree_from_zarr_group(
    product_path,
    product_name,
    expected_group_names,
    expected_data_vars,
    expect_error,
):
    if expect_error:
        with expect_error:
            create_dtree_from_zarr_group(product_path, product_name)
    else:
        tree = create_dtree_from_zarr_group(product_path, product_name)

        # Check the tree root name
        assert tree.name == product_name

        # Extract group names excluding the root
        group_names = [node.name for node in tree.subtree if node.name != tree.name]
        expected_group_names = [name for name in expected_group_names if name != ROOT_PATH_DATATREE]

        # Check the presence of the expected groups in the tree
        assert set(group_names) == set(expected_group_names)

        # Check if data variables are present in the dataset
        for node in tree.subtree:
            if node.get("data", None) is not None:
                assert node.data.name == expected_data_vars

        for node in tree.subtree:
            if node.get("data", None) is None:
                assert isinstance(node, datatree.datatree.DataTree)
                assert len(node) > 0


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
