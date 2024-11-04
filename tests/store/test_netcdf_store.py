import os
import tempfile
from ast import literal_eval  # noqa: F401

import dask.array as da
import netCDF4
import numpy as np
import pytest

from eopf.common.constants import OpeningMode
from eopf.product import EOContainer, EOGroup, EOProduct, EOVariable  # noqa: F401
from eopf.store.netcdf3 import EONetCDFStore3


def recursive_traversal_eop(
    netcdf_node: netCDF4.Dataset | netCDF4.Group,
    safe_node: EOContainer | EOProduct | EOGroup,
) -> None:
    """
    Walk recursively through the structure of the netCDF dataset and EOObject to compare them
    """
    if isinstance(safe_node, EOContainer):
        for key, _ in safe_node.items():
            assert key in netcdf_node.groups
            recursive_traversal_eop(netcdf_node[key], safe_node[key])
    elif isinstance(safe_node, EOProduct) or isinstance(safe_node, EOGroup):
        if isinstance(safe_node, EOProduct):
            assert literal_eval(netcdf_node.getncattr("stac_discovery")) == literal_eval(
                str(safe_node.attrs["stac_discovery"]),
            )
            assert literal_eval(netcdf_node.getncattr("other_metadata")) == literal_eval(
                str(safe_node.attrs["other_metadata"]),
            )

        for group_name, _ in safe_node.groups:
            assert group_name in netcdf_node.groups  # check existence of the groups in the nc product
            recursive_traversal_eop(netcdf_node[group_name], safe_node[group_name])

        for variable_name, _ in safe_node.variables:
            assert variable_name in netcdf_node.variables  # check existence of the variable in the nc product
            assert set(netcdf_node[variable_name].ncattrs()) == set(
                safe_node[variable_name].attrs.keys(),
            )  # check the variable attributes are presents


@pytest.mark.unit
def test_write_netcdf_product():
    """
    Tests that the writing process to a NetCDF file of a product is working properly
    It creates the file and it also deletes it after the test ends
    """
    product = EOProduct("MY_CUSTOM_PRODUCT")
    product["measurements"] = EOGroup("measurements")
    product["measurements/packet_data"] = EOVariable(
        name="packet_data",
        data=np.array([[1, 2, 3], [4, 5, 6]]),
        dims=("c1", "c2"),
    )
    product["conditions"] = EOGroup("conditions")
    product["conditions/altitude"] = EOVariable(
        name="altitude",
        data=np.array([[1, 2, 3], [4, 5, 6]]),
        dims=("c3", "c4"),
    )
    product["conditions/orphans"] = EOGroup("orphans")
    product["conditions/orphans/first_orphan"] = EOVariable(
        name="altitude",
        data=np.array([[1.4343, 2.434343, 3.5454], [4.5454, 5.6565, 6.76766]]),
        dims=("r1", "r2"),
    )
    product.attrs["stac_discovery"] = {
        "type": "Feature",
        "stac_version": "1.0.0",
        "stac_extensions": [
            "https://stac-extensions.github.io/eopf/v1.0.0/schema.json",
            "https://stac-extensions.github.io/eo/v1.1.0/schema.json",
            "https://stac-extensions.github.io/sat/v1.0.0/schema.json",
            "https://stac-extensions.github.io/view/v1.0.0/schema.json",
            "https://stac-extensions.github.io/scientific/v1.0.0/schema.json",
            "https://stac-extensions.github.io/processing/v1.2.0/schema.json",
            "https://stac-extensions.github.io/product/v0.1.0/schema.json",
        ],
        "id": "S3A_OL_0_EFR____20221101T162118_20221101T162318_20221101T180111_0119_091_311______PS1_O_NR_002.SEN3",
        "collection": "002",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[-86.5292, 45.2229], [-86.7675, 44.5886], [-86.5292, 45.2229]]],
        },
        "bbox": [-86.5256, 38.2253, -88.9486, 45.2229],
        "properties": {
            "datetime": "null",
            "start_datetime": "2022-11-01T16:21:18.045549Z",
            "end_datetime": "2022-11-01T16:23:17.992896Z",
            "created": "2022-11-01T18:01:11Z",
            "mission": "Sentinel-3",
            "platform": "sentinel-3a",
            "instrument": "olci",
            "providers": [
                {"name": "S3A Processing Service [PS1]", "roles": ["processor"]},
                {"name": "ACRI-ST", "roles": ["producer"]},
            ],
            "product:type": "S03OLCL0_",
            "product:timeliness_category": "NRT",
            "product:timeliness": "PT3H",
            "eopf:instrument_mode": "Earth Observation",
            "processing:software": {"IPF-0": "06.14"},
            "sat:absolute_orbit": 34934,
            "sat:relative_orbit": 311,
            "sat:orbit_state": "descending",
            "sat:platform_international_designator": "2016-011A",
            "processing:version": "TODO",
        },
        "links": [{"rel": "collection", "href": "./.zattrs.json", "type": "application/json"}],
        "assets": {},
    }
    product.attrs["other_metadata"] = {
        "packet_version": 0,
        "packet_type": 0,
        "header_flag": True,
        "sequence_flag": 3,
        "packet_category": 16,
        "eopf_category": "eoproduct",
        "packet_count": 13635,
    }

    netcdf_file_name = "test_netcdf_product.nc"

    with tempfile.TemporaryDirectory() as temp_dir:

        ns = EONetCDFStore3(temp_dir)
        ns.open(mode=OpeningMode.CREATE)
        ns[netcdf_file_name] = product

        # check if the file exist
        assert os.path.exists(os.path.join(temp_dir, netcdf_file_name))

        ds = netCDF4.Dataset(os.path.join(temp_dir, netcdf_file_name), mode="r")

        # check that the netCDF is correctly written as structure
        recursive_traversal_eop(ds, product)


@pytest.mark.unit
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


@pytest.mark.unit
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


@pytest.mark.unit
def test_write_netcdf_container():
    """
    Tests that the writing process to a NetCDF file of a container is working properly
    It creates the file and it also deletes it after the test ends
    test_container:
        eo_product0
        eo_product1
        eo_container0
    """
    child_product0 = EOProduct("child_product_0")
    child_product0["measurements"] = EOGroup("measurements")
    child_product0["measurements/packet_data"] = EOVariable(
        name="packet_data",
        data=np.array([[1, 2, 3], [4, 5, 6]]),
        dims=("c1", "c2"),
    )
    child_product0["conditions"] = EOGroup("conditions")
    child_product0["conditions/altitude"] = EOVariable(
        name="altitude",
        data=np.array([[1, 2, 3], [4, 5, 6]]),
        dims=("c3", "c4"),
    )
    child_product0["conditions/orphans"] = EOGroup("orphans")
    child_product0["conditions/orphans/first_orphan"] = EOVariable(
        name="altitude",
        data=np.array([[1.4343, 2.434343, 3.5454], [4.5454, 5.6565, 6.76766]]),
        dims=("r1", "r2"),
    )
    child_product0.attrs["stac_discovery"] = {
        "type": "Feature",
        "stac_version": "1.0.0",
        "stac_extensions": [
            "https://stac-extensions.github.io/eopf/v1.0.0/schema.json",
            "https://stac-extensions.github.io/eo/v1.1.0/schema.json",
            "https://stac-extensions.github.io/sat/v1.0.0/schema.json",
            "https://stac-extensions.github.io/view/v1.0.0/schema.json",
            "https://stac-extensions.github.io/scientific/v1.0.0/schema.json",
            "https://stac-extensions.github.io/processing/v1.2.0/schema.json",
            "https://stac-extensions.github.io/product/v0.1.0/schema.json",
        ],
        "id": "S3A_OL_0_EFR____20221101T162118_20221101T162318_20221101T180111_0119_091_311______PS1_O_NR_002.SEN3",
        "collection": "002",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[-86.5292, 45.2229], [-86.7675, 44.5886], [-86.5292, 45.2229]]],
        },
        "bbox": [-86.5256, 38.2253, -88.9486, 45.2229],
        "properties": {
            "datetime": "null",
            "start_datetime": "2022-11-01T16:21:18.045549Z",
            "end_datetime": "2022-11-01T16:23:17.992896Z",
            "created": "2022-11-01T18:01:11Z",
            "mission": "Sentinel-3",
            "platform": "sentinel-3a",
            "instrument": "olci",
            "providers": [
                {"name": "S3A Processing Service [PS1]", "roles": ["processor"]},
                {"name": "ACRI-ST", "roles": ["producer"]},
            ],
            "product:type": "S03OLCL0_",
            "product:timeliness_category": "NRT",
            "product:timeliness": "PT3H",
            "eopf:instrument_mode": "Earth Observation",
            "processing:software": {"IPF-0": "06.14"},
            "sat:absolute_orbit": 34934,
            "sat:relative_orbit": 311,
            "sat:orbit_state": "descending",
            "sat:platform_international_designator": "2016-011A",
            "processing:version": "TODO",
        },
        "links": [{"rel": "collection", "href": "./.zattrs.json", "type": "application/json"}],
        "assets": {},
    }
    child_product0.attrs["other_metadata"] = {
        "packet_version": 0,
        "packet_type": 0,
        "header_flag": True,
        "sequence_flag": 3,
        "packet_category": 16,
        "eopf_category": "eoproduct",
        "packet_count": 13635,
    }

    child_product1 = EOProduct("child_product_1")
    child_product1["measurements"] = EOGroup("measurements")
    child_product1["measurements/packet_data"] = EOVariable(
        name="latitude",
        data=np.array([[1, 2, 3], [4, 5, 6]]),
        dims=("l0", "l1"),
    )
    child_product1["conditions"] = EOGroup("conditions")
    child_product1["conditions/meteorology"] = EOGroup("meteorology")
    child_product1["conditions/meteorology/clouds"] = EOVariable(
        name="clouds",
        data=np.array([[2.3, 4.3, 3.4], [4.4, 5.6, 6.6]]),
        dims=("r1", "r2"),
    )
    child_product1["conditions/orphans"] = EOGroup("orphans")
    child_product1["conditions/orphans/oaa"] = EOVariable(
        name="oaa",
        data=np.array([[1.4343, 2.434343, 3.5454], [4.5454, 5.6565, 6.76766]]),
        dims=("r1", "r2"),
    )
    child_product1.attrs["stac_discovery"] = {
        "type": "Feature",
        "stac_version": "1.0.0",
        "stac_extensions": [
            "https://stac-extensions.github.io/eopf/v1.0.0/schema.json",
            "https://stac-extensions.github.io/eo/v1.1.0/schema.json",
            "https://stac-extensions.github.io/sat/v1.0.0/schema.json",
            "https://stac-extensions.github.io/view/v1.0.0/schema.json",
            "https://stac-extensions.github.io/scientific/v1.0.0/schema.json",
            "https://stac-extensions.github.io/processing/v1.2.0/schema.json",
            "https://stac-extensions.github.io/product/v0.1.0/schema.json",
        ],
        "id": "S3A_OL_0_EFR____20210629T044945_20210629T045145_20210629T061945_0119_073_247______LN1_O_NR_002.SEN3",
        "collection": "002",
        "geometry": {"type": "Polygon", "coordinates": [[[78.3341, 4.59634], [78.1909, 3.95178], [78.3341, 4.59634]]]},
        "bbox": [78.3367, -2.49414, 76.7633, 4.59634],
        "properties": {
            "datetime": "null",
            "start_datetime": "2021-06-29T04:49:45.245435Z",
            "end_datetime": "2021-06-29T04:51:45.192805Z",
            "created": "2021-06-29T06:19:45Z",
            "mission": "Sentinel-3",
            "platform": "sentinel-3a",
            "instrument": "olci",
            "providers": [
                {"name": "Land OLCI Processing and Archiving Centre [LN1]", "roles": ["processor"]},
                {"name": "European Space Agency", "roles": ["producer"]},
            ],
            "product:type": "S03OLCL0_",
            "product:timeliness_category": "NRT",
            "product:timeliness": "PT3H",
            "eopf:instrument_mode": "Earth Observation",
            "processing:software": {"IPF-0": "06.13"},
            "sat:absolute_orbit": 27940,
            "sat:relative_orbit": 247,
            "sat:orbit_state": "descending",
            "sat:platform_international_designator": "2016-011A",
            "processing:version": "TODO",
        },
        "links": [{"rel": "collection", "href": "./.zattrs.json", "type": "application/json"}],
        "assets": {},
    }
    child_product1.attrs["other_metadata"] = {
        "packet_version": 0,
        "packet_type": 0,
        "header_flag": True,
        "sequence_flag": 3,
        "packet_category": 16,
        "eopf_category": "eoproduct",
        "packet_count": 13635,
    }

    child_container0 = EOContainer(
        name="sub_container",
        attrs={
            "stac_discovery": {"properties": {"product:type": "S03OLCL0_"}},
            "other_metadata": {"eopf_category": "eocontainer"},
        },
    )

    items = [child_product0, child_product1, child_container0]

    netcdf_file_name = "test_netcdf_container.nc"
    container = EOContainer.create_from_products("test_container", items)

    with tempfile.TemporaryDirectory() as temp_dir:

        ns = EONetCDFStore3(temp_dir)
        ns.open(mode=OpeningMode.CREATE)
        ns[netcdf_file_name] = container

        # check if the file exist
        assert os.path.exists(os.path.join(temp_dir, netcdf_file_name))

        ds = netCDF4.Dataset(os.path.join(temp_dir, netcdf_file_name), mode="r")

        # check that the netCDF is correctly written as structure
        recursive_traversal_eop(ds, container)
