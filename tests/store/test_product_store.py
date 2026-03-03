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
import os.path
import shutil
import tempfile
import uuid
from typing import Any, Type

import numpy as np
import pytest
import xarray
import zarr
from pytest_lazyfixture import lazy_fixture
from xarray import DataArray, DataTree

from eopf import EODataTreeSafeStore
from eopf.common.constants import (
    EOCONTAINER_CATEGORY, SHORT_NAME,
    ZARR_EOV_ATTRS, )
from eopf.common.file_utils import AnyPath
from eopf.common.functions_utils import change_working_dir
from eopf.exceptions.errors import EOStoreInvalidPathError, StoreNotOpenError
from eopf.product.conveniences import init_datatree
from eopf.store.abstract import EOAbstractDataTreeStore
from eopf.store.datatree_store import EODataTreeStore
from tests.data_retrieval import (
    S3_CONFIG_REAL, S3_OUTPUT_CONFIG_REAL,
    S3_OUTPUT_TEST_DATA_PATH,
    S3_OUTPUT_TEST_DATA_PROTOCOL,
    S3_TEST_DATA_PATH, S3_TEST_DATA_PROTOCOL,
)
from tests.utils import assert_contain

_FILES = {
    "json": "test_metadata_file_.json",
    "zarr": "test_zarr_files_.zarr",
    "zarr0": "test_zarr_read_files_.zarr",
    "zarr1": "test_zarr_write_files_.zarr",
    "zarrcontainer": "test_zarr_container.zarr",
    "notfound": "test_not_here",
}


# needed because Netcdf4 have no convenience way to test without create a file ...
@pytest.fixture(autouse=True)
def setup_and_cleanup_files(FOLDER_WITH_CONFIGS, EMBEDED_TEST_DATA_FOLDER):
    yield
    for file in _FILES.values():
        if os.path.isfile(file):
            try:
                os.remove(file)
            except PermissionError:
                pass
        if os.path.isdir(file):
            shutil.rmtree(file)


@pytest.fixture
def zarr_file(OUTPUT_DIR: str):
    file_name = f"{os.path.join(OUTPUT_DIR, _FILES['zarr'])}"
    any = AnyPath(os.path.join(OUTPUT_DIR, _FILES['zarr']))
    any.mkdir(exist_ok=True)
    assert any.exists()

    dims = "_ARRAY_DIMENSIONS"
    shn = SHORT_NAME
    eova = ZARR_EOV_ATTRS

    root = zarr.open_group(file_name, mode="w")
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
            "polarian": xarray.DataArray(
                [[1, 2], [3, 4]], attrs={dims: ["rows", "dim2"], eova: {shn: "lat_pol"}},
            ),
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
    assert AnyPath(file_name).exists()
    return file_name


@pytest.fixture
def zarr_container_written_on_disk(OUTPUT_DIR: str):
    file_name = f"file://{os.path.join(OUTPUT_DIR, )}"
    st: EOAbstractDataTreeStore = EODataTreeStore(url=file_name).open(
        mode="w",
    )
    container = DataTree(name="test")
    container.cpm.product_kind = EOCONTAINER_CATEGORY
    container.attrs = {"stac_discovery": {"properties": {"product:type": "S02MSIL1C"}}}

    attrs = {
        "stac_discovery": {
            "properties": {
                "product:type": "S02MSIL1C",
                "start_datetime": "2021-01-01T01:01:01",
                "end_datetime": "2021-01-01T01:01:01",
                "platform": "S2B",
                "sat:relative_orbit": 128,
                "product:timeline": "NR",
            },
        },
    }

    container["test"] = init_datatree("test", attrs=attrs)
    sub_container = DataTree(name="subcont")
    sub_container.cpm.product_kind = EOCONTAINER_CATEGORY
    sub_container["subprod"] = init_datatree("subprod", attrs=attrs)
    container["subcont"] = sub_container
    st.write(_FILES["zarrcontainer"], container)
    return f"file://{os.path.join(OUTPUT_DIR, _FILES['zarrcontainer'])}"


@pytest.mark.unit
def test_iter_zarr_store(dask_context, OUTPUT_DIR, zarr_file: str):
    st = EODataTreeStore(url=OUTPUT_DIR).open()
    assert os.path.splitext(_FILES["zarr"])[0] in st


@pytest.mark.unit
def test_load_product_from_zarr(dask_context, zarr_file: str):
    st = EODataTreeStore(url=zarr_file).open()
    product = st.load("a_product")
    validate_zarr_product_load(product)


@pytest.mark.unit
def test_load_product_from_zarr_folder(dask_context, OUTPUT_DIR, zarr_file: str):
    st = EODataTreeStore(url=zarr_file).open()
    product = st.load(os.path.splitext(_FILES["zarr"])[0])
    validate_zarr_product_load(product)


@pytest.mark.unit
def test_load_product_from_relative(dask_context, OUTPUT_DIR, zarr_file: str):
    with change_working_dir(AnyPath(OUTPUT_DIR)):
        print(os.getcwd())
        print(AnyPath("./" + _FILES["zarr"]).exists())
        print(AnyPath("./" + _FILES["zarr"]).ls())
        print(AnyPath("./" + _FILES["zarr"]).find(".*zgroup"))
        st = EODataTreeStore(url="./" + _FILES["zarr"]).open()
        product = st.load()
        print(repr(product))
        validate_zarr_product_load(product)


@pytest.mark.unit
def test_load_product_from_zarr_getitem(dask_context, OUTPUT_DIR, zarr_file: str):
    st = EODataTreeStore(url=zarr_file).open()
    product = st.load()
    validate_zarr_product_load(product)


# TODO: to be reimplemented as it is not that easy in xarray
# @pytest.mark.unit
# def test_update_product_from_zarr(OUTPUT_DIR, zarr_file: str):
#     st = EODataTreeStore(url=zarr_file).open(mode="r+")
#     # write a single variable
#     #st.write(key= value=DataArray(name="a_coord", data=[1, 2, 3], dims=["columns"]), zarr_group="coordinates")
#     # write a group which already exists
#     grp = DataTree(name="test")
#     grp["b_coord"] = DataArray(data=[4, 5, 6], dims=["columns"])
#     st.write("coordinates", grp)
#     # override an existing variable
#     st.write("coordinates/grid/radiance", DataArray(
#         data=np.ones((2, 3)), dims=["rows", "columns"]
#     ))
#
#     st = EODataTreeStore(url=zarr_file).open()
#     product = st.load()
#     validate_zarr_product_load(product)
#     assert_contain(product.coordinates, "a_coord", DataArray, "/coordinates/")
#     assert_contain(product.coordinates, "b_coord", DataArray, "/coordinates/")
#     assert np.all(
#         np.array(product.coordinates.grid["radiance"].data) == np.ones((2, 3))
#     )


# @pytest.mark.unit
# def test_update_product_from_local_workers(dask_context, OUTPUT_DIR, zarr_file: str):
#     # define fake processing step storing to zarr
#     def worker_step(zarr_file: str, idx: int):
#         # set delayed_writing to False
#         with EODataTreeStore(url=zarr_file).open(
#                 mode="r+", delayed_writing=False
#         ) as st:
#             st[f"new_group/var_{idx}"] = DataArray(
#                 data=[idx, idx, idx], dims=["columns"]
#             )
#
#     # Setup local cluster
#     local_config = {"n_workers": 2, "processes": True, "threads_per_worker": 1}
#     client = Client(**local_config)
#
#     # embed the store update in a worker function, submit it as a future
#     results = [client.submit(worker_step, zarr_file, idx) for idx in range(1, 20)]
#
#     # gather results and release the tasks
#     outputs = []
#     for res in results:
#         outputs.append(res.result())
#         res.release()
#
#     st = EODataTreeStore(url=zarr_file).open(
#         mode="r+", delayed_writing=True
#     )
#     # set delayed writing to True, add another group with several variables
#     grp = DataTree(name="test")
#     for idx in range(1, 20):
#         grp[f"var_{idx}"] = DataArray(data=[idx, idx, idx], dims=["columns"])
#     st.write("another_group", grp)
#
#     client.close()
#
#     # Check the content of the zarr dataset
#     st = EODataTreeStore(url=zarr_file).open()
#     product = st.load()
#     assert np.all(np.array(product.new_group["var_1"].data) == np.ones((3,)))
#     assert np.all(np.array(product.new_group["var_2"].data) == 2 * np.ones((3,)))
#     assert np.all(
#         np.array(product.another_group["var_3"].data) == 3 * np.ones((3,))
#     )
#     assert np.all(
#         np.array(product.another_group["var_4"].data) == 4 * np.ones((3,))
#     )


# TODO : to be re-added after the dask image has been update with the dask_image
# @pytest.mark.real_s3
# @pytest.mark.only_ci
# @pytest.mark.unit
# def test_update_product_from_remote_workers(dask_gateway_context, zarr_file: str):
#     path = f"{S3_OUTPUT_TEST_DATA_PROTOCOL}://{S3_OUTPUT_TEST_DATA_PATH}"
#     url = AnyPath(path, **S3_OUTPUT_CONFIG_REAL)
#     remote_zarr_path = url / "test_update_product_from_remote_workers.zarr"
#     in_store = EODataTreeStore(url=zarr_file)
#     in_store.open()
#     eop = in_store.load()
#
#     # only for initialization
#     with EODataTreeStore(url).open(mode="w") as st:
#         st["test_update_product_from_remote_workers"] = eop
#
#     in_store.close()
#
#     # choose a random value for this test
#     rand_value = random.random()
#     data_array = xarray.DataArray(
#         data=np.full((6, 3), rand_value, dtype="float64"),
#         coords={"rows": np.arange(6), "columns": np.arange(3)},
#         dims=["rows", "columns"],
#     )
#     data_da = data_array.chunk({"rows": 2})
#     chunked_var = DataArray(data=data_da, dims=["rows", "columns"])
#
#     with EODataTreeStore(url=remote_zarr_path).open(mode="r+", delayed_writing=True) as st:
#         st["measurement/chunked_var"] = chunked_var
#
#     # check the written zarr
#     with EODataTreeStore(url=remote_zarr_path).open() as st:
#         product = st.load()
#         assert np.all(np.array(product.measurement["chunked_var"].data) == rand_value)


#
# TODO: to be reimplemented as it is not that easy in xarray to update a group
# @pytest.mark.unit
# def test_append_product_from_zarr(OUTPUT_DIR, zarr_file: str):
#     st = EODataTreeStore(url=zarr_file).open(mode="a")
#     # write a new chunk of data
#     st.write("coordinates/grid/radiance", DataArray(
#         data=np.ones((2, 3)), dims=["rows", "columns"]
#     ))
#     # write an other chunk of data
#     st.write("coordinates/grid/radiance", DataArray(
#         data=2.0 * np.ones((2, 3)), dims=["rows", "columns"]
#     ))
#
#     full_data = np.array(
#         [
#             [0, 0, 0],
#             [0, 0, 0],
#             [1, 1, 1],
#             [1, 1, 1],
#             [2, 2, 2],
#             [2, 2, 2],
#         ],
#         dtype="float64",
#     )
#     st = EODataTreeStore(url=zarr_file).open()
#     product = st.load()
#     validate_zarr_product_load(product)
#
#     assert np.all(np.array(product.coordinates.grid["radiance"].data) == full_data)
#
#
# @pytest.mark.unit
# def test_append_product_with_chunks(OUTPUT_DIR, zarr_file: str):
#     rand_value = random.random()
#     data_array = xarray.DataArray(
#         data=np.full((1, 6, 3), rand_value, dtype="float64"),
#         coords={"time": np.array([1.2]), "rows": np.arange(6), "columns": np.arange(3)},
#         dims=["time", "rows", "columns"],
#     )
#     data_da = data_array.chunk({"rows": 2})
#     chunked_var = DataArray(data=data_da, dims=["time", "rows", "columns"])
#
#     data_array = xarray.DataArray(
#         data=np.full((1, 6, 3), 2.0 * rand_value, dtype="float64"),
#         coords={"time": np.array([1.4]), "rows": np.arange(6), "columns": np.arange(3)},
#         dims=["time", "rows", "columns"],
#     )
#     data_da = data_array.chunk({"rows": 2})
#     sec_chunked_var = DataArray(data=data_da, dims=["time", "rows", "columns"])
#
#     st = EODataTreeStore(url=zarr_file).open(mode="a")
#     # write a first chunk of data
#     st.write("measurements/grid/reflectance", chunked_var)
#     # write an other chunk of data
#     st.write("measurements/grid/reflectance", sec_chunked_var)
#
#     full_data = rand_value * np.stack([np.ones((6, 3)), 2 * np.ones((6, 3))])
#
#     st = EODataTreeStore(url=zarr_file).open()
#     product = st.load()
#     validate_zarr_product_load(product)
#
#     merged_var = product.measurements.grid["reflectance"]
#     assert np.all(np.array(merged_var.data) == full_data[np.newaxis, ...])
#     assert np.all(merged_var._data.coords["time"] == [1.2, 1.4])
#
#     data_array = xarray.DataArray(
#         data=np.full((1, 6, 3), 3.0 * rand_value, dtype="float64"),
#         coords={"time": np.array([1.8]), "rows": np.arange(6), "columns": np.arange(3)},
#         dims=["time", "rows", "columns"],
#     )
#     data_da = data_array.chunk({"rows": 3})
#     ter_chunked_var = DataArray(data=data_da, dims=["time", "rows", "columns"])
#
#     st = EODataTreeStore(url=zarr_file).open(mode="a")
#     # write new chunk of data with different chunking
#     with pytest.raises(ValueError):
#         st.write("measurements/grid/reflectance", ter_chunked_var)
#
#
# @pytest.mark.unit
# def test_append_product_from_zarr_new_var(OUTPUT_DIR, zarr_file: str):
#     st = EODataTreeStore(url=zarr_file).open(mode="a")
#     # write a new variable
#     st.write("coordinates/a_coord", DataArray(data=[1, 2, 3], dims=["columns"]))
#
#     st = EODataTreeStore(url=zarr_file).open()
#     product = st.load()
#     validate_zarr_product_load(product)
#
#     assert np.all(np.array(product.coordinates["a_coord"].data) == [1, 2, 3])


@pytest.mark.unit
def test_load_container_from_zarr(dask_context, zarr_container_written_on_disk: str):
    print(f"store: {zarr_container_written_on_disk}")
    st = EODataTreeStore(url=zarr_container_written_on_disk).open()
    print(f"zarr_container {zarr_container_written_on_disk}")
    container = st.load("a_container")
    assert len(container) == 2
    for x in container:
        print(x)
        assert isinstance(container[x], DataTree)
    container = st.load()
    assert len(container) == 2
    for x in container:
        print(x)
        assert isinstance(container[x], DataTree)


@pytest.mark.unit
def test_load_container_from_zarr_2(
        dask_context, zarr_container_written_on_disk: str, OUTPUT_DIR,
):
    zarr_container_path = AnyPath.cast(OUTPUT_DIR) / _FILES["zarrcontainer"]
    print(f"store: {zarr_container_written_on_disk} from {str(zarr_container_path)}")
    st = EODataTreeStore(url=zarr_container_path).open()
    print(f"OUTPUT_DIR {OUTPUT_DIR} / {_FILES['zarrcontainer']}")
    container = st.load(os.path.splitext(_FILES["zarrcontainer"])[0])
    assert len(container) == 2
    for x in container.keys():
        assert isinstance(container[x], DataTree)


@pytest.mark.unit
def test_write_product_to_zarr_folder(dask_context, OUTPUT_DIR):
    # Build custom product
    product = DataTree(name="MY_CUSTOM_PRODUCT")
    product["/measurements/group1"] = DataTree(
        name="group1",
    )
    product.measurements["group1"]["variable_a"] = DataArray("variable_a")

    product["/measurements/group1/group2/variable_b"] = DataArray("group2/variable_b")
    product["/measurements/group1"]["group2"][
        "/measurements/group1/group2/variable_c"
    ] = DataArray(
        name="/measurements/group1/group2/variable_c",
        data=np.array([[1, 2, 3], [4, 5, 6]]),
        dims=("c1", "c2"),
    )

    # Set custom short names
    ref_short_names = {
        "var_a": "measurements/group1/variable_a",
        "var_b": "measurements/group1/group2/variable_b",
        "var_c": "measurements/group1/group2/variable_c",
    }
    product.cpm.short_names = ref_short_names

    out_name = "test_write_custom_product.zarr"
    st = EODataTreeStore(url=OUTPUT_DIR).open(mode="w")
    st.write(out_name, product)

    ds = zarr.open(os.path.join(OUTPUT_DIR, out_name))
    # TODO update short_names test after short name refactor
    # assert ds.measurements.group1.variable_a.attrs["eov_attrs"].get("short_name") == "var_a"
    # assert ds.measurements.group1.group2.variable_b.attrs["eov_attrs"].get("short_name") == "var_b"
    # assert ds.measurements.group1.group2.variable_c.attrs["eov_attrs"].get("short_name") == "var_c"

    # # check the short name is not present in variable attributes
    # for key in ref_short_names:
    #     assert SHORT_NAME in product[key].attrs

    assert isinstance(ds["measurements"]["group1"]["variable_a"], zarr.Array)
    assert isinstance(ds["measurements"]["group1"]["group2"]["variable_b"], zarr.Array)
    assert isinstance(ds["measurements"]["group1"]["group2"]["variable_c"], zarr.Array)
    st = EODataTreeStore(url=os.path.join(OUTPUT_DIR, out_name)).open(mode="r")
    newt = st.load()
    print(newt)


@pytest.mark.real_s3
@pytest.mark.unit
@pytest.mark.parametrize(
    "store, path, open_kwargs",
    [
        (
                EODataTreeStore,
                f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/test_zarr_container.zarr",
                S3_CONFIG_REAL,
        ),
    ],
)
def test_read_container_s3(
        dask_context,
        store: Type[EOAbstractDataTreeStore],
        path: str,
        open_kwargs: dict[str, Any],
):
    print(f"Opening : {path}")
    url = AnyPath(path, **dict(open_kwargs))
    instore = store(url=url)
    instore.open()
    cont = instore.load()
    instore.close()
    print(cont)


def validate_zarr_product_load(product: DataTree):
    assert product.attrs["top_level"]
    assert_contain(product, "measurements", DataTree)
    assert product["measurements"].attrs["description"] == "measurements Data Group"
    assert_contain(product.measurements, "geo_position", DataTree, "/measurements/")
    assert_contain(
        product.measurements.geo_position,
        "altitude",
        DataTree,
        "/measurements/geo_position/",
    )
    assert_contain(
        product.measurements.geo_position,
        "latitude",
        DataTree,
        "/measurements/geo_position/",
    )
    assert_contain(
        product.measurements.geo_position,
        "longitude",
        DataTree,
        "/measurements/geo_position/",
    )
    assert_contain(
        product.measurements.geo_position.altitude,
        "polarian",
        DataArray,
        "/measurements/geo_position/altitude/",
    )
    assert_contain(
        product.measurements.geo_position.altitude,
        "cartesian",
        DataArray,
        "/measurements/geo_position/altitude/",
    )
    # assert_has_coords(product.measurements.geo_position.altitude.cartesian, coords)
    assert_contain(
        product.measurements.geo_position.latitude,
        "polarian",
        DataArray,
        "/measurements/geo_position/latitude/",
    )
    # assert_has_coords(product.measurements.geo_position.latitude.polarian, coords)
    assert_contain(
        product.measurements.geo_position.latitude,
        "cartesian",
        DataArray,
        "/measurements/geo_position/latitude/",
    )
    # assert_has_coords(product.measurements.geo_position.latitude.cartesian, coords)
    assert_contain(
        product.measurements.geo_position.longitude,
        "polarian",
        DataArray,
        "/measurements/geo_position/longitude/",
    )
    # assert_has_coords(product.measurements.geo_position.longitude.polarian, coords)
    assert_contain(
        product.measurements.geo_position.longitude,
        "cartesian",
        DataArray,
        "/measurements/geo_position/longitude/",
    )
    # assert_has_coords(product.measurements.geo_position.longitude.cartesian, coords)
    with pytest.raises(KeyError):
        assert_contain(product, "measurements/group2", DataTree)
    with pytest.raises(KeyError):
        assert_contain(product, "measurements/group1/variable_d", DataArray)

    # TODO retest short names after short names update
    # check short_name
    # shn = product.short_names
    # ref_shn = {
    #     "alt_pol": "measurements/geo_position/altitude/polarian",
    #     "alt_cart": "measurements/geo_position/altitude/cartesian",
    #     "lat_pol": "measurements/geo_position/latitude/polarian",
    #     "lat_cart": "measurements/geo_position/latitude/cartesian",
    #     "lon_pol": "measurements/geo_position/longitude/polarian",
    #     "lon_cart": "measurements/geo_position/longitude/cartesian",
    # }
    # for key, target in ref_shn.items():
    #     assert shn.get(key) == target

    # # check the short name is present in variable attributes
    # for key in ref_shn:
    #     assert SHORT_NAME in product[key].attrs


@pytest.mark.unit
@pytest.mark.parametrize(
    "store, file",
    [
        # (EODataTreeStore, _FILES["notfound"] + ".zarr"),
        (
                EODataTreeStore,
                "zip::olci_zarr_test_nothere.zarr.zip",
        ),
        (
                EODataTreeStore,
                "olci_zarr_test_nothere.zarr",
        ),
        (
                EODataTreeSafeStore,
                "S3A_OL_1_EFR____20200101T101517_20200101T101817_20200102T1411"
                "02_0179_053_179_2520_LN1_O_NT_002_nothere.SAFE.zip",
        ),
    ],
)
def test_read_stores_notfound_products(store: Type[EOAbstractDataTreeStore], file):
    from eopf.exceptions.errors import EOStoreInvalidPathError

    with pytest.raises(EOStoreInvalidPathError):
        _ = store(file)


@pytest.mark.unit
def test_abstract_store_cant_be_instantiate():
    with pytest.raises(TypeError):
        EOAbstractDataTreeStore("not_instantiable")


@pytest.mark.unit
@pytest.mark.parametrize(
    "store_cls, filename",
    [
        (EODataTreeStore, lazy_fixture("S3_OL_1")),
        # (EONetCDFStore, "a_product.nc"),
        (EODataTreeSafeStore, lazy_fixture("S3_OL_1")),
        # (EOCogStore, "a_product.cog"),
    ],
)
def test_store_must_be_open_read_method(store_cls, filename):
    store = store_cls(filename)

    with pytest.raises(StoreNotOpenError):
        set(store.iter("a_group"))
    with pytest.raises(StoreNotOpenError):
        for _ in store:
            continue


@pytest.mark.unit
@pytest.mark.parametrize(
    "store_cls, filename",
    [
        (EODataTreeStore, tempfile.mkdtemp(suffix="eopf")),
        # (EONetCDFStore, "a_product.nc"),
        # (EODataTreeSafeStore, "a_product.SAFE"),
        # (EOCogStore, "a_product.cog"),
    ],
)
def test_store_must_be_open_write_method(store_cls, filename):
    store = store_cls(filename)
    with pytest.raises(StoreNotOpenError):
        store.write("a_group", DataTree())

    with pytest.raises(StoreNotOpenError):
        store.write_attrs("a_group", attrs={})


@pytest.mark.unit
@pytest.mark.parametrize(
    "store, ok_formats",
    [
        (EODataTreeStore, (".zarr", ".zarr.zip")),
        (EODataTreeSafeStore, (".SAFE", ".SEN3", ".SAFE.zip", ".SEN3.zip")),
    ],
)
def test_accepted_filenames(store, ok_formats):
    for format in ok_formats:
        print(f"file{format}")
        assert store.guess_can_read(f"file{format}")


_FORMAT = {
    EODataTreeStore: "zarr",
}


# test needs to be rewritten as there is no longer a get mapper in dask
# @pytest.mark.unit
# @pytest.mark.parametrize(
#    "product_name, product_storage, fakefilename, open_kwargs",
#    [
#        ("", "s3://a_simple_zarr.zarr", lazy_fixture("zarr_file"), S3_CONFIG_FAKE),
#        (
#            "",
#            "zip::s3://a_simple_zarr.zarr",
#            lazy_fixture("zarr_file"),
#            dict(s3=S3_CONFIG_FAKE),
#        ),
#    ],
# )
# def test_zarr_open_on_different_fs(
#    dask_context,
#    product_name: str,
#    product_storage: str,
#    fakefilename: str,
#    open_kwargs: dict[str, Any],
# ):
#    product: EOProduct = EOProduct(product_name, url=product_storage)
#    with patch("dask.array.core.get_mapper") as mock_dask:
#        with patch("fsspec.get_mapper") as mock_zarr:
#            with patch("eopf.common.file_utils.exists") as file_utils_mock:
#                with patch("eopf.common.file_utils.is_dir") as file_utils_dir_mock:
#                    file_utils_mock.return_value = True
#                    file_utils_dir_mock.return_value = True
#                    mock_dask.return_value = fsspec.FSMap(fakefilename, LocalFileSystem())
#                    mock_zarr.return_value = fsspec.FSMap(fakefilename, LocalFileSystem())
#                    with product.open(storage_options=open_kwargs):
#                        product.load()
#                    assert mock_zarr.call_count == 1
#                    mock_zarr.assert_called_with(product.store.url, **open_kwargs)
#                    assert mock_dask.call_count == 10


@pytest.mark.real_s3
@pytest.mark.integration
@pytest.mark.parametrize(
    "store, path, open_kwargs",
    [
        (
                EODataTreeStore,
                f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test.zip",
                S3_CONFIG_REAL,
        ),
    ],
)
def test_read_real_s3(
        dask_context,
        store: Type[EOAbstractDataTreeStore],
        path: str,
        open_kwargs: dict[str, Any],
):
    print(f"Opening : {path}")
    url = AnyPath(path, **dict(open_kwargs))
    store(url=url)
    store.open()
    product = store.load()
    store.close()
    product.compute()
    print(*product)


@pytest.mark.real_s3
@pytest.mark.unit
@pytest.mark.parametrize(
    "store, path, open_kwargs",
    [
        (
                EODataTreeStore,
                f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test_nothere.zarr.zip",
                dict(S3_CONFIG_REAL),
        ),
        (
                EODataTreeStore,
                f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test_nothere.zarr",
                dict(S3_CONFIG_REAL),
        ),
        # (
        #     EODataTreeSafeStore,
        #     f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/"
        #     + "S3A_OL_1_EFR____20200101T101517_20200101T101817_20200102T1411"
        #     "02_0179_053_179_2520_LN1_O_NT_002_nothere.zip",
        #     dict(S3_CONFIG_REAL),
        # )
    ],
)
def test_read_real_s3_not_found(
        store: Type[EOAbstractDataTreeStore], path: str, open_kwargs: dict[str, Any],
):
    url = AnyPath(path, **open_kwargs)
    with pytest.raises(EOStoreInvalidPathError):
        store(url=url)


@pytest.mark.real_s3
@pytest.mark.unit
@pytest.mark.parametrize(
    "w_store, w_path, w_kwargs",
    [
        (
                EODataTreeStore,
                f"{S3_OUTPUT_TEST_DATA_PROTOCOL}://{S3_OUTPUT_TEST_DATA_PATH}/{str(uuid.uuid4())}",
                S3_OUTPUT_CONFIG_REAL,
        ),
    ],
)
def test_write_real_s3(
        dask_context, w_store: type, w_path: str, w_kwargs: dict[str, Any],
):
    in_path = AnyPath(
        f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test.zip",
        **S3_CONFIG_REAL,
    )
    in_store = EODataTreeStore(in_path)
    in_store.open()
    eop = in_store.load()
    in_store.close()
    out_path = AnyPath(w_path, **w_kwargs)
    out_path.mkdir(exist_ok=True)
    out_store = w_store(out_path)
    out_store.open(mode="w")
    out_store.write("olci_zarr_test_cpy", eop)
    out_store.close()
    copied_olci_path = out_path / "olci_zarr_test_cpy.zarr"
    assert copied_olci_path.exists() is True
    out_path.rm(recursive=True)

# should be moved to product
# @pytest.mark.need_files
# @pytest.mark.integration
# @pytest.mark.parametrize(
#     "store_cls, target, store_params",
#     [
#         (EODataTreeSafeStore, lazy_fixture("S3_OL_1_ZIP"), {}),
#         (EODataTreeStore, lazy_fixture("S3_OL_1_ZARR"), {}),
#     ],
# )
# def test_iterate_variables_and_groups(store_cls, target: str, store_params):
#     store = store_cls
#     product = EOProduct("opened_product")
#     with product.open(**store_params, storage_driver=store, url=target):
#         for item in product.walk():
#             if isinstance(item, DataTree):
#                 # initial condition: nothing loaded
#                 assert len(item._groups) == 0
#                 assert len(item._variables) == 0
#                 for _, gr in item.groups:
#                     assert isinstance(gr, DataTree)
#                 # groups should not load_file variables
#                 assert len(item._variables) == 0
#                 for _, variable in item.variables:
#                     assert isinstance(variable, DataArray)
#                 # after calling .groups and .variables, everything should be loaded
#                 assert len(item._variables) + len(item._groups) == len(item)
