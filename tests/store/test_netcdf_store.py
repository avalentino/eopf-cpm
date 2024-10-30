import logging  # noqa: F401
import os
import tempfile
from ast import literal_eval  # noqa: F401
from pathlib import PurePosixPath  # noqa: F401

import dask.array as da
import netCDF4
import numpy as np
import pytest

from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.product import EOContainer, EOGroup, EOProduct, EOVariable  # noqa: F401
from eopf.store.netcdf3 import EONetCDFStore3
from eopf.store.safe import EOSafeStore
from tests.data_retrieval import S3_CONFIG_REAL

# Paths to s3 files to test:
# s3://cpm-input/cpm/s03/S3A_OL_0_EFR____20221101T162118_20221101T162318_20221101T180111_0119_091_311______PS1_O_NR_002.SEN3

# Paths to local files to test:
# ../data/S3A_OL_0_EFR____20221101T162118_20221101T162318_20221101T180111_0119_091_311______PS1_O_NR_002.SEN3


@pytest.fixture
def get_s3_bucket_product(request):
    path = AnyPath(request.param, **dict(S3_CONFIG_REAL))
    ss = EOSafeStore(path)
    product = ss.load()
    return product


@pytest.fixture
def get_local_product(request):
    local_path = request.param
    ss = EOSafeStore(local_path)
    product = ss.load()
    return product


# @pytest.mark.unit
@pytest.mark.parametrize(
    "get_local_product",
    [
        "../data/S3A_OL_0_EFR____20221101T162118_20221101T162318_20221101T180111_0119_091_311______PS1_O_NR_002.SEN3",
    ],
    indirect=True,
)
def test_write_eop_to_netcdf(get_local_product):
    """
    Tests that the writing process to a NetCDF file of a product is working properly
    It creates the file and it also deletes it after the test ends
    """
    netcdf_file_name = "test_netcdf_product.nc"

    with tempfile.TemporaryDirectory() as temp_dir:

        ns = EONetCDFStore3(temp_dir)
        ns.open(mode=OpeningMode.CREATE)
        ns[netcdf_file_name] = get_local_product

        # check if the file exist
        assert os.path.exists(os.path.join(temp_dir, netcdf_file_name))


# @pytest.mark.unit
@pytest.mark.parametrize(
    "variable",
    [
        EOVariable("test_variable", data=da.random.random((13635,), chunks=(13635,))),
        EOVariable("test_variable", data=da.random.random((1000, 1000), chunks=(100, 100))),
    ],
)
def test_write_netcdf_variable(variable):
    """
    Tests that the writing process to a NetCDF file of a variable is working properly
    It creates the file and it also deletes it after the test ends
    """
    netcdf_file_name = "test_netcdf_variable.nc"

    with tempfile.TemporaryDirectory() as temp_dir:

        ns = EONetCDFStore3(temp_dir)
        ns.open(mode=OpeningMode.CREATE)
        ns[netcdf_file_name] = variable

        # check if the file exist
        assert os.path.exists(os.path.join(temp_dir, netcdf_file_name))


# @pytest.mark.unit
@pytest.mark.parametrize(
    "group",
    [
        EOGroup(
            "group_0",
            dims=("c1", "c2"),
            variables={
                "variable_0": EOVariable(
                    "/group_0/variable_0",
                    np.array([[1, 2, 3], [4, 5, 6]]),
                    dims=("c1", "c2"),
                ),
            },
        ),
        EOGroup(
            "group_with_subgroup",
            dims=("c1", "c2"),
            variables={
                "variable_1": EOVariable(
                    "variable_1",
                    np.array([[1, 2, 3], [4, 5, 6]]),
                    dims=("c1", "c2"),
                ),
            },
        ),
    ],
)
def test_write_netcdf_group(group):
    """
    Tests that the writing process to a NetCDF file of a group is working properly
    It creates the file and it also deletes it after the test ends
    """
    netcdf_file_name = "test_netcdf_group.nc"

    # add for testing purposes a subgroup
    if group.name == "group_with_subgroup":
        group["subgroup"] = EOGroup("subgroup", dims=("c1", "c2"))

    with tempfile.TemporaryDirectory() as temp_dir:

        ns = EONetCDFStore3(temp_dir)
        ns.open(mode=OpeningMode.CREATE)
        ns[netcdf_file_name] = group

        # check if the file exist
        assert os.path.exists(os.path.join(temp_dir, netcdf_file_name))

        # check if the group has the variables and subgroups given
        ds = netCDF4.Dataset(os.path.join(temp_dir, netcdf_file_name), mode="r")

        for variable_name, _ in group.variables:
            assert variable_name in ds.variables

        for group_name, _ in group.groups:
            assert group_name in ds.groups


# @pytest.mark.unit
@pytest.mark.parametrize(
    "container",
    [EOContainer("test_container")],
)
def test_write_netcdf_container(container):
    """
    Tests that the writing process to a NetCDF file of a container is working properly
    It creates the file and it also deletes it after the test ends
    """
    # TODO : finish writing this test
    pass
