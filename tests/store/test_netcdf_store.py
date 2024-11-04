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
from tests.data_retrieval import S3_CONFIG_REAL  # noqa: F401

# TODO: change all local paths to s3 bucket paths when all tests are ready

# Paths to s3 files to test:
# s3://cpm-input/cpm/s03/S3A_OL_0_EFR____20221101T162118_20221101T162318_20221101T180111_0119_091_311______PS1_O_NR_002.SEN3
# AnyPath(
#            "s3://cpm-input/cpm/s03/S3A_OL_0_EFR____20221101T162118_20221101T162318_20221101T180111_0119_091_311______PS1_O_NR_002.SEN3",  # noqa: E501
#            **dict(S3_CONFIG_REAL),
#        )

# Paths to local files to test:
# ../data/S3A_OL_0_EFR____20221101T162118_20221101T162318_20221101T180111_0119_091_311______PS1_O_NR_002.SEN3


def recursive_traversal_eop(netcdf_node: netCDF4.Dataset, safe_node: EOContainer | EOProduct | EOGroup) -> None:
    """
    Walk recursively through the structure of the netCDF dataset and EOObject to compare them
    """

    if isinstance(netcdf_node, (netCDF4.Dataset, netCDF4.Group)):
        if isinstance(safe_node, EOProduct):
            assert literal_eval(netcdf_node.getncattr("stac_discovery")) == literal_eval(
                str(safe_node.attrs["stac_discovery"]),
            )
            assert literal_eval(netcdf_node.getncattr("other_metadata")) == literal_eval(
                str(safe_node.attrs["other_metadata"]),
            )
        # TODO: Check for attrs at EOVariable level
        for group in netcdf_node.groups:
            # group == str | group node in netCDF4 is not an EOGroup!
            # but a collection which can be (container, product, group)
            assert group in safe_node
            recursive_traversal_eop(netcdf_node[group], safe_node[group])

        for variable in netcdf_node.variables:
            assert variable in safe_node  # check existence of the variable in the eop product
            assert set(netcdf_node[variable].ncattrs()) == set(
                safe_node[variable].attrs.keys(),
            )  # check the variable attributes are presents


@pytest.fixture
def get_product(request):
    """
    Use to retrieve a product or container locally or from S3
    """
    # one local path for a single product
    if isinstance(request.param, AnyPath | str):
        path = request.param
        ss = EOSafeStore(path)
        product = ss.load()
        return product
    # a list with multiple local paths of products
    elif isinstance(request.param, list):
        products = []
        for path in request.param:
            ss = EOSafeStore(path)
            product = ss.load()
            products.append(product)
        return products


# @pytest.mark.unit
@pytest.mark.parametrize(
    "get_product",
    [
        "../data/S3A_OL_0_EFR____20221101T162118_20221101T162318_20221101T180111_0119_091_311______PS1_O_NR_002.SEN3",  # noqa: E501
    ],
    indirect=True,
)
def test_write_eop_to_netcdf(get_product):
    """
    Tests that the writing process to a NetCDF file of a product is working properly
    It creates the file and it also deletes it after the test ends
    """
    netcdf_file_name = "test_netcdf_product.nc"

    with tempfile.TemporaryDirectory() as temp_dir:

        ns = EONetCDFStore3(temp_dir)
        ns.open(mode=OpeningMode.CREATE)
        ns[netcdf_file_name] = get_product

        # check if the file exist
        assert os.path.exists(os.path.join(temp_dir, netcdf_file_name))

        ds = netCDF4.Dataset(os.path.join(temp_dir, netcdf_file_name), mode="r")

        # check that the netCDF is correctly written as structure
        recursive_traversal_eop(ds, get_product)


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
    "get_product",
    [
        [
            "../data/S3A_OL_0_EFR____20221101T162118_20221101T162318_20221101T180111_0119_091_311______PS1_O_NR_002.SEN3",  # noqa: E501
            "../data/S3A_OL_0_EFR____20210629T044945_20210629T045145_20210629T061945_0119_073_247______LN1_O_NR_002.SEN3",  # noqa: E501
        ],
    ],
    indirect=True,
)
def test_write_netcdf_container_and_structure(get_product):
    """
    Tests that the writing process to a NetCDF file of a container is working properly
    It creates the file and it also deletes it after the test ends
    """

    netcdf_file_name = "test_netcdf_container.nc"
    container = EOContainer.create_from_products("test_container", get_product)

    with tempfile.TemporaryDirectory() as temp_dir:

        ns = EONetCDFStore3(temp_dir)
        ns.open(mode=OpeningMode.CREATE)
        ns[netcdf_file_name] = container

        # check if the file exist
        assert os.path.exists(os.path.join(temp_dir, netcdf_file_name))

        ds = netCDF4.Dataset(os.path.join(temp_dir, netcdf_file_name), mode="r")

        # check that the netCDF is correctly written as structure
        recursive_traversal_eop(ds, container)
