import os
import os.path
import shutil
from time import sleep
from typing import Any, Type

import numpy as np
import pytest
import xarray
import zarr
from hypothesis import given
from hypothesis import strategies as st
from pytest_lazyfixture import lazy_fixture

from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.exceptions import StoreNotOpenError
from eopf.exceptions.warnings import AlreadyOpen, StoreNotOpen
from eopf.product import EOGroup, EOProduct, EOVariable
from eopf.product.conveniences import init_product
from eopf.store import EOProductStore
from eopf.store.cog import EOCogStore
from eopf.store.conveniences import convert, convert_file
from eopf.store.netcdf import EONetCDFStore
from eopf.store.safe import EOSafeStore
from eopf.store.zarr import EOZarrStore
from tests.data_retrieval import (
    S3_CONFIG_REAL,
    S3_OUTPUT_CONFIG_REAL,
    S3_OUTPUT_TEST_DATA_PATH,
    S3_OUTPUT_TEST_DATA_PROTOCOL,
    S3_TEST_DATA_PATH,
    S3_TEST_DATA_PROTOCOL,
)
from tests.decoder import Netcdfdecoder
from tests.utils import assert_contain, assert_has_coords, couple_combinaison_from

_FILES = {
    "netcdf": "test_ncdf_file_.nc",
    "netcdf0": "test_ncdf_read_file_.nc",
    "netcdf1": "test_ncdf_write_file_.nc",
    "json": "test_metadata_file_.json",
    "zarr": "test_zarr_files_.zarr",
    "zarr0": "test_zarr_read_files_.zarr",
    "zarr1": "test_zarr_write_files_.zarr",
    "cog": "test_cog.cog",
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
    file_name = f"file://{os.path.join(OUTPUT_DIR, _FILES['zarr'])}"
    dims = "_ARRAY_DIMENSIONS"

    root = zarr.open(file_name, mode="w")
    root.attrs["top_level"] = True
    root.create_group("coordinates")

    root["coordinates"].attrs["description"] = "coordinates Data Group"
    root["coordinates"].create_group("grid")
    root["coordinates"].create_group("tie_point")
    xarray.Dataset(
        {"radiance": (("rows", "columns"), np.zeros((2, 3))), "orphan": (("depths", "length"), np.zeros((2, 3)))},
    ).to_zarr(
        store=f"{file_name}/coordinates/grid",
        mode="a",
    )
    xarray.Dataset(
        {"radiance": (("rows", "columns"), np.zeros((2, 3))), "orphan": (("depths", "length"), np.zeros((2, 3)))},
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
            "polarian": xarray.DataArray([[12, 4], [3, 8]], attrs={dims: ["rows", "dim2"]}),
            "cartesian": xarray.DataArray([[5, -3], [-55, 66]], attrs={dims: ["rows", "dim2"]}),
        },
    ).to_zarr(store=f"{file_name}/measurements/geo_position/altitude", mode="a")
    xarray.Dataset(
        {
            "polarian": xarray.DataArray([[1, 2], [3, 4]], attrs={dims: ["rows", "dim2"]}),
            "cartesian": xarray.DataArray([[9, 7], [-12, 81]], attrs={dims: ["rows", "dim2"]}),
        },
    ).to_zarr(store=f"{file_name}/measurements/geo_position/latitude", mode="a")
    xarray.Dataset(
        {
            "polarian": xarray.DataArray([[6, 7, 8], [2, 1, -6]], attrs={dims: ["rows", "columns"]}),
            "cartesian": xarray.DataArray([[25, 0, 11], [-5, 72, 44]], attrs={dims: ["rows", "columns"]}),
        },
    ).to_zarr(store=f"{file_name}/measurements/geo_position/longitude", mode="a")
    zarr.consolidate_metadata(root.store)
    return file_name


@pytest.mark.unit
def test_load_product_from_zarr(dask_context, zarr_file: str):
    product = EOProduct("a_product")
    print(f"store: {zarr_file}")
    with product.open(mode=OpeningMode.OPEN, url=zarr_file):
        product.load()
        assert product.attrs["top_level"]
        assert_contain(product, "coordinates", EOGroup)
        assert product["coordinates"].attrs["description"] == "coordinates Data Group"
        assert_contain(product.coordinates, "grid", EOGroup, "/coordinates/")
        assert_contain(product.coordinates.grid, "radiance", EOVariable, "/coordinates/grid/")
        assert_contain(product.coordinates.grid, "orphan", EOVariable, "/coordinates/grid/")
        assert_contain(product.coordinates, "tie_point", EOGroup, "/coordinates/")
        assert_contain(product.coordinates.tie_point, "radiance", EOVariable, "/coordinates/tie_point/")
        assert_contain(product.coordinates.tie_point, "orphan", EOVariable, "/coordinates/tie_point/")

        assert_contain(product, "measurements", EOGroup)
        assert product["measurements"].attrs["description"] == "measurements Data Group"
        assert_contain(product.measurements, "geo_position", EOGroup, "/measurements/")
        assert_contain(product.measurements.geo_position, "altitude", EOGroup, "/measurements/geo_position/")
        assert_contain(product.measurements.geo_position, "latitude", EOGroup, "/measurements/geo_position/")
        assert_contain(product.measurements.geo_position, "longitude", EOGroup, "/measurements/geo_position/")

        assert_contain(
            product.measurements.geo_position.altitude,
            "polarian",
            EOVariable,
            "/measurements/geo_position/altitude/",
        )
        coords = ["/coordinates/grid/radiance", "/coordinates/tie_point/radiance"]
        assert_has_coords(product.measurements.geo_position.altitude.polarian, coords)
        assert_contain(
            product.measurements.geo_position.altitude,
            "cartesian",
            EOVariable,
            "/measurements/geo_position/altitude/",
        )
        assert_has_coords(product.measurements.geo_position.altitude.cartesian, coords)

        assert_contain(
            product.measurements.geo_position.latitude,
            "polarian",
            EOVariable,
            "/measurements/geo_position/latitude/",
        )
        assert_has_coords(product.measurements.geo_position.latitude.polarian, coords)
        assert_contain(
            product.measurements.geo_position.latitude,
            "cartesian",
            EOVariable,
            "/measurements/geo_position/latitude/",
        )
        assert_has_coords(product.measurements.geo_position.latitude.cartesian, coords)

        assert_contain(
            product.measurements.geo_position.longitude,
            "polarian",
            EOVariable,
            "/measurements/geo_position/longitude/",
        )
        assert_has_coords(product.measurements.geo_position.longitude.polarian, coords)
        assert_contain(
            product.measurements.geo_position.longitude,
            "cartesian",
            EOVariable,
            "/measurements/geo_position/longitude/",
        )
        assert_has_coords(product.measurements.geo_position.longitude.cartesian, coords)

        with pytest.raises(KeyError):
            assert_contain(product, "measurements/group2", EOGroup)
        with pytest.raises(KeyError):
            assert_contain(product, "measurements/group1/variable_d", EOVariable)

    with product.open(mode=OpeningMode.OPEN), pytest.raises(TypeError):
        product.store["an_utem"] = "A_Value"


@pytest.mark.unit
@pytest.mark.parametrize(
    "store, file, readable, writable, listable, erasable",
    [
        (EOZarrStore, zarr.MemoryStore(), True, True, True, True),
        (EONetCDFStore, _FILES["netcdf"], True, True, True, True),
    ],
)
def test_check_capabilities(store, file, readable, writable, listable, erasable):
    store_instance = store(file)
    assert store_instance.is_readable == readable
    assert store_instance.is_writeable == writable
    assert store_instance.is_listable == listable
    assert store_instance.is_erasable == erasable


@pytest.mark.unit
@pytest.mark.parametrize(
    "store, file, decoder_type",
    [
        (EOZarrStore, zarr.MemoryStore(), zarr.open),
        (EONetCDFStore, _FILES["netcdf"], Netcdfdecoder),
    ],
)
def test_write_stores(dask_context, store: Type[EOProductStore], file, decoder_type: Any):
    store_instance = store(file)
    with store_instance.open(mode=OpeningMode.CREATE):
        store_instance["a_group"] = EOGroup()
        store_instance.write_attrs("a_group", attrs={"description": "value"})
        store_instance["a_group/a_variable"] = EOVariable(data=[])
        store_instance["coordinates/a_coord"] = EOVariable(data=[1, 2, 3], dims=["a"])

    decoder = decoder_type(file, mode=OpeningMode.OPEN.value.file_opening_mode)
    assert dict(decoder["a_group"].attrs) == {"description": "value"}

    assert decoder["a_group"] is not None
    assert decoder["a_group/a_variable"] is not None


@pytest.mark.unit
@pytest.mark.parametrize(
    "store, file",
    [
        (EOZarrStore, zarr.MemoryStore()),
        (EONetCDFStore, _FILES["netcdf"]),
        (EOCogStore, _FILES["cog"]),
    ],
)
def test_read_stores(dask_context, store: Type[EOProductStore], file):
    store_instance = store(file)
    with store_instance.open(mode=OpeningMode.CREATE):
        store_instance["a_group"] = EOGroup()
        store_instance["a_group/a_variable"] = EOVariable(data=[])

    if not isinstance(store_instance, EONetCDFStore):
        with store_instance.open(mode=OpeningMode.OPEN):
            assert isinstance(store_instance["a_group"], EOGroup)
            # TODO : this is the part that triggers an fsspec thread leak
            # assert isinstance(store_instance["a_group/a_variable"], EOVariable)
            assert len(store_instance) == 1
            assert "a_group" in [_ for _ in store_instance]
            with pytest.raises(KeyError):
                store_instance["invalid_key"]


@pytest.mark.unit
@pytest.mark.parametrize(
    "store, file",
    [
        (EOZarrStore, _FILES["notfound"] + ".zarr"),
        (EONetCDFStore, _FILES["notfound"] + ".nc"),
        (EOCogStore, _FILES["notfound"] + ".cog"),
        (
            EOZarrStore,
            "zip::olci_zarr_test_nothere.zarr.zip",
        ),
        (
            EOZarrStore,
            "olci_zarr_test_nothere.zarr",
        ),
        (
            EONetCDFStore,
            "olci_netcdf_test_nothere.nc",
        ),
        (
            EONetCDFStore,
            "zip::olci_netcdf_test_nothere.nc.zip",
        ),
        (
            EOSafeStore,
            "zip::" + "S3A_OL_1_EFR____20200101T101517_20200101T101817_20200102T1411"
            "02_0179_053_179_2520_LN1_O_NT_002_nothere.SAFE.zip",
        ),
        (
            EOCogStore,
            "OLCI_COG_nothere.cog",
        ),
        (
            EOCogStore,
            "zip::OLCI_COG_nothere.cog.zip",
        ),
    ],
)
def test_read_stores_notfound_products(dask_context, store: Type[EOProductStore], file):
    store_instance = store(file)
    with pytest.raises(FileNotFoundError):
        with store_instance.open(mode=OpeningMode.OPEN):
            pass


@pytest.mark.unit
def test_abstract_store_cant_be_instantiate():
    with pytest.raises(TypeError):
        EOProductStore("not_instantiable")


@pytest.mark.unit
@pytest.mark.parametrize(
    "store_cls, filename",
    [
        (EOZarrStore, "a_product.zarr"),
        (EONetCDFStore, "a_product.nc"),
        (EOSafeStore, "a_product.SAFE"),
        (EOCogStore, "a_product.cog"),
    ],
)
def test_store_must_be_open_read_method(store_cls, filename):
    store = store_cls(filename)
    with pytest.raises(StoreNotOpenError):
        store["a_group"]

    with pytest.raises(StoreNotOpenError):
        store.is_group("a_group")

    with pytest.raises(StoreNotOpenError):
        store.is_variable("a_group")

    with pytest.raises(StoreNotOpenError):
        len(store)

    with pytest.raises(StoreNotOpenError):
        set(store.iter("a_group"))

    with pytest.raises(StoreNotOpenError):
        for _ in store:
            continue


@pytest.mark.unit
@pytest.mark.parametrize(
    "store_cls, filename",
    [
        (EOZarrStore, "a_product.zarr"),
        (EONetCDFStore, "a_product.nc"),
        (EOSafeStore, "a_product.SAFE"),
        (EOCogStore, "a_product.cog"),
    ],
)
def test_store_must_be_open_write_method(store_cls, filename):
    store = store_cls(filename)
    with pytest.raises(StoreNotOpenError):
        store["a_group"] = EOGroup(variables={})

    with pytest.raises(StoreNotOpenError):
        store.write_attrs("a_group", attrs={})


@pytest.mark.unit
@pytest.mark.parametrize(
    "store, file",
    [
        (EOZarrStore, _FILES["zarr"]),
        (EONetCDFStore, _FILES["netcdf"]),
    ],
)
def test_store_structure(dask_context, store: Type[EOProductStore], file):
    store_instance = store(file)
    with store_instance.open(mode=OpeningMode.CREATE):
        store_instance["a_group"] = EOGroup()
        store_instance["another_one"] = EOGroup()
        store_instance["a_final_one"] = EOGroup()

        assert isinstance(store_instance["a_group"], EOGroup)
        assert isinstance(store_instance["another_one"], EOGroup)
        assert isinstance(store_instance["a_final_one"], EOGroup)

        assert store_instance.is_group("another_one")
        assert not store_instance.is_variable("another_one")


@pytest.mark.unit
@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize(
    "store, file, exceptions",
    [
        (EOZarrStore, zarr.MemoryStore(), (AlreadyOpen, StoreNotOpen)),
        (EONetCDFStore, _FILES["netcdf"], (AlreadyOpen, StoreNotOpen)),
        (EOCogStore, _FILES["cog"], (AlreadyOpen, StoreNotOpen)),
    ],
)
def test_open_close_already(store, file, exceptions):
    store_instance = store(file)
    with store_instance.open(mode=OpeningMode.CREATE):
        with pytest.raises(exceptions[0]):
            store_instance.open()
    with pytest.warns(exceptions[1]):
        store_instance.close()


@pytest.mark.unit
@pytest.mark.parametrize(
    "store, ok_formats",
    [
        (EOZarrStore, (".zarr", ".zarr.zip")),
        (EONetCDFStore, (".nc", ".nc.zip")),
        (EOSafeStore, (".SAFE", ".SEN3", ".SAFE.zip", ".SEN3.zip")),
        (EOCogStore, (".cog", ".cog.zip")),
    ],
)
def test_accepted_filenames(store, ok_formats):
    all_guessed_formats = (
        "",
        ".cog",
        ".cog",
        ".cog.zip",
        ".false",
        ".grib",
        ".jp2",
        ".json",
        ".nc",
        ".nc.zip",
        ".SAFE",
        ".SAFE.zip",
        ".SEN3",
        ".SEN3.zip",
        ".tiff",
        ".zarr",
        ".zarr.zip",
    )
    for format in ok_formats:
        assert format in all_guessed_formats
    for format in all_guessed_formats:
        print(f"file{format}")
        guess = store.is_valid_url(f"file{format}")
        print(f"guess: {guess}")
        print((format in ok_formats))
        assert store.is_valid_url(f"file{format}") == (format in ok_formats)


_FORMAT = {
    EOZarrStore: "zarr",
    EONetCDFStore: "netcdf",
}


@pytest.mark.unit
@given(
    st.sampled_from(couple_combinaison_from(elements=[EOZarrStore, EONetCDFStore])),
)
def test_convert(dask_context, read_write_stores):
    cls_read_store, cls_write_store = read_write_stores
    read_store = cls_read_store(_FILES[f"{_FORMAT[cls_read_store]}0"])
    write_store = cls_write_store(_FILES[f"{_FORMAT[cls_write_store]}1"])

    product = init_product("a_product")
    with product.open(
        mode=OpeningMode.CREATE_OVERWRITE,
        storage_driver=cls_read_store,
        url=_FILES[f"{_FORMAT[cls_read_store]}0"],
    ):
        product.write()
    converted_store = convert(read_store, write_store, target_kwargs={"mode": OpeningMode.CREATE_OVERWRITE})
    new_product = EOProduct("new_one")
    with new_product.open(mode=OpeningMode.OPEN, storage_driver=cls_write_store, url=converted_store.url):
        new_product["measurements"]
        new_product["coordinates"]


@pytest.mark.unit
@given(
    st.sampled_from(couple_combinaison_from(elements=[EOZarrStore, EONetCDFStore])),
)
def test_convert_file(dask_context, read_write_stores):
    cls_read_store, cls_write_store = read_write_stores
    # write_store = cls_write_store(_FILES[f"{_FORMAT[cls_write_store]}1"])

    product = init_product("a_product")
    with product.open(
        mode=OpeningMode.CREATE_OVERWRITE,
        storage_driver=cls_read_store,
        url=_FILES[f"{_FORMAT[cls_read_store]}0"],
    ):
        product.write()
    print(product._url)
    if isinstance(cls_read_store, EONetCDFStore):
        sleep(60)
    converted_store = convert_file(
        _FILES[f"{_FORMAT[cls_read_store]}0"],
        _FILES[f"{_FORMAT[cls_write_store]}1"],
        target_kwargs={"mode": OpeningMode.CREATE_OVERWRITE},
    )
    new_product = EOProduct("new_one")
    with new_product.open(mode=OpeningMode.OPEN, storage_driver=cls_write_store, url=converted_store.url):
        new_product["measurements"]
        new_product["coordinates"]
        new_product.measurements
        new_product.coordinates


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
            EOZarrStore,
            f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test.zip",
            S3_CONFIG_REAL,
        ),
        (EOZarrStore, f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test.zarr", S3_CONFIG_REAL),
        (EONetCDFStore, f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_netcdf_test.nc", S3_CONFIG_REAL),
        (
            EOSafeStore,
            f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/"
            + "S3A_OL_1_EFR____20200101T101517_20200101T101817_20200102T141102_0179_053_179_2520_LN1_O_NT_002.zip",
            S3_CONFIG_REAL,
        ),
        # (EOCogStore, f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/OLCI_COG.cog", S3_CONFIG_REAL),
    ],
)
def test_read_real_s3(dask_context, store: Type[EOProductStore], path: str, open_kwargs: dict[str, Any]):
    print(f"Opening : {path}")
    url = AnyPath(path, **dict(open_kwargs))
    product = EOProduct("s3_test_product")
    with product.open(storage_driver=store, url=url):
        product.load()
        product.compute()
        print(*product)


@pytest.mark.real_s3
@pytest.mark.unit
@pytest.mark.parametrize(
    "store, path, open_kwargs",
    [
        (
            EOZarrStore,
            f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test_nothere.zarr.zip",
            dict(S3_CONFIG_REAL),
        ),
        (
            EOZarrStore,
            f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test_nothere.zarr",
            dict(S3_CONFIG_REAL),
        ),
        (
            EONetCDFStore,
            f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_netcdf_test_nothere.nc",
            dict(S3_CONFIG_REAL),
        ),
        (
            EONetCDFStore,
            f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_netcdf_test_nothere.nc.zip",
            dict(S3_CONFIG_REAL),
        ),
        (
            EOSafeStore,
            f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/"
            + "S3A_OL_1_EFR____20200101T101517_20200101T101817_20200102T1411"
            "02_0179_053_179_2520_LN1_O_NT_002_nothere.zip",
            dict(S3_CONFIG_REAL),
        ),
        (
            EOCogStore,
            f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/OLCI_COG_nothere.cog",
            dict(S3_CONFIG_REAL),
        ),
        (
            EOCogStore,
            f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/OLCI_COG_nothere.cog.zip",
            dict(S3_CONFIG_REAL),
        ),
    ],
)
def test_read_real_s3_not_found(store: Type[EOProductStore], path: str, open_kwargs: dict[str, Any]):
    print(f"Opening : {path}")
    url = AnyPath(path, **open_kwargs)
    product = EOProduct("s3_test_product")
    with pytest.raises(FileNotFoundError):
        with product.open(storage_driver=store, url=url):
            print(*product)


@pytest.mark.real_s3
@pytest.mark.integration
@pytest.mark.parametrize(
    "w_store, w_path, w_kwargs",
    [
        (
            EOZarrStore,
            f"{S3_OUTPUT_TEST_DATA_PROTOCOL}://{S3_OUTPUT_TEST_DATA_PATH}/olci_zarr_test_cpy.zarr/",
            S3_OUTPUT_CONFIG_REAL,
        ),
    ],
)
def test_write_real_s3(dask_context, w_store: type, w_path: str, w_kwargs: dict[str, Any]):
    in_path = AnyPath(f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test.zip", **S3_CONFIG_REAL)
    in_store = EOZarrStore(in_path)
    out_path = AnyPath(w_path, **w_kwargs)
    out_store = w_store(out_path)
    convert(
        in_store,
        out_store,
        dict(),
        dict(mode=OpeningMode.APPEND),
    )


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.parametrize(
    "store_cls, target, store_params",
    [
        (EOSafeStore, lazy_fixture("S3_OL_1_ZIP"), {}),
        (EOZarrStore, lazy_fixture("S3_OL_1_ZARR"), {}),
    ],
)
def test_iterate_variables_and_groups(store_cls, target: str, store_params):
    store = store_cls
    product = EOProduct("opened_product")
    with product.open(**store_params, storage_driver=store, url=target):
        for item in product.walk():
            if isinstance(item, EOGroup):
                # initial condition: nothing loaded
                assert len(item._groups) == 0
                assert len(item._variables) == 0
                for _, gr in item.groups:
                    assert isinstance(gr, EOGroup)
                # groups should not load_file variables
                assert len(item._variables) == 0
                for _, variable in item.variables:
                    assert isinstance(variable, EOVariable)
                # after calling .groups and .variables, everything should be loaded
                assert len(item._variables) + len(item._groups) == len(item)
