import json
import os
import pathlib
from typing import Any, Optional
from unittest import mock
from unittest.mock import patch

import fsspec
import numpy
import numpy as np
import pytest
import xarray
from numpy import testing
from pytest_lazyfixture import lazy_fixture

from eopf.accessor import (
    EOAccessor,
    EOGribAccessor,
    EORasterIOAccessor,
    FromAttributesToFlagValueAccessor,
    FromAttributesToVariableAccessor,
    XMLAnglesAccessor,
    XMLManifestAccessor,
    XMLTPAccessor,
)
from eopf.accessor.conveniences import open_accessor
from eopf.exceptions.errors import (
    AccessorInvalidRequestError,
    AccessorNotOpenError,
    MissingArgumentError,
)
from eopf.product import EOGroup, EOVariable
from tests.product.test_eo_container import EmptyTestStore

EXPECTED_GRIB_MSL_ATTR = {
    "GRIB_paramId": 151,
    "GRIB_dataType": "fc",
    "GRIB_numberOfPoints": 81,
    "GRIB_typeOfLevel": "surface",
    "GRIB_stepUnits": 1,
    "GRIB_stepType": "instant",
    "GRIB_gridType": "regular_ll",
    "GRIB_NV": 0,
    "GRIB_Nx": 9,
    "GRIB_Ny": 9,
    "GRIB_cfName": "air_pressure_at_mean_sea_level",
    "GRIB_cfVarName": "msl",
    "GRIB_gridDefinitionDescription": "Latitude/Longitude Grid",
    "GRIB_iDirectionIncrementInDegrees": 0.126,
    "GRIB_iScansNegatively": 0,
    "GRIB_jDirectionIncrementInDegrees": 0.123,
    "GRIB_jPointsAreConsecutive": 0,
    "GRIB_jScansPositively": 0,
    "GRIB_latitudeOfFirstGridPointInDegrees": -9.042,
    "GRIB_latitudeOfLastGridPointInDegrees": -10.027,
    "GRIB_longitudeOfFirstGridPointInDegrees": 160.819,
    "GRIB_longitudeOfLastGridPointInDegrees": 161.826,
    "GRIB_missingValue": 9999,
    "GRIB_name": "Mean sea level pressure",
    "GRIB_shortName": "msl",
    "GRIB_totalNumber": 0,
    "GRIB_units": "Pa",
    "long_name": "Mean sea level pressure",
    "units": "Pa",
    "standard_name": "air_pressure_at_mean_sea_level",
    "_ARRAY_DIMENSIONS": ("latitude", "longitude"),
}

EXPECTED_GRIB_LON_ATTR = {
    "units": "degrees_east",
    "standard_name": "longitude",
    "long_name": "longitude",
    "_ARRAY_DIMENSIONS": ("longitude",),
}
EXPECTED_GRIB_LAT_ATTR = {
    "units": "degrees_north",
    "standard_name": "latitude",
    "long_name": "latitude",
    "stored_direction": "decreasing",
    "_ARRAY_DIMENSIONS": ("latitude",),
}

_FILES = {
    "netcdf": "test_ncdf_file_.nc",
    "netcdf0": "test_ncdf_read_file_.nc",
    "netcdf1": "test_ncdf_write_file_.nc",
    "json": "test_metadata_file_.json",
    "zarr": "test_zarr_files_.zarr",
    "zarr0": "test_zarr_read_files_.zarr",
    "zarr1": "test_zarr_write_files_.zarr",
    "cog": "test_cog.cog",
}


@pytest.mark.unit
@pytest.mark.parametrize(
    "eo_path, expected_set",
    [
        ("", {"msl", "tco3", "tcwv", "coordinates"}),
        ("/", {"msl", "tco3", "tcwv", "coordinates"}),
        ("coordinates", {"number", "surface", "valid_time", "time", "longitude", "latitude", "step"}),
    ],
)
def test_grib_store_iter(EMBEDED_TEST_DATA_FOLDER: str, eo_path: str, expected_set: set[str]):
    grib_store = EOGribAccessor(os.path.join(EMBEDED_TEST_DATA_FOLDER, "AUX_ECMWFT.grib"))
    grib_store.open(indexpath="")
    # test attributes

    # test iterator
    assert set(grib_store.iter(eo_path)) == expected_set
    grib_store.close()


@pytest.mark.unit
@pytest.mark.parametrize(
    "eo_path, shape, attrs, sampled_values",
    [
        ("msl", (9, 9), EXPECTED_GRIB_MSL_ATTR, {(4, 4): 100971.8125}),
        ("coordinates/longitude", (9,), EXPECTED_GRIB_LON_ATTR, {(4,): 161.3225}),
        ("coordinates/latitude", (9,), EXPECTED_GRIB_LAT_ATTR, {(4,): -9.534}),
    ],
)
def test_grib_store_get_item(
    EMBEDED_TEST_DATA_FOLDER: str,
    eo_path: str,
    shape: tuple[int, ...],
    attrs: dict[str, Any],
    sampled_values: dict[tuple[int, ...], float],
):
    grib_store = EOGribAccessor(os.path.join(EMBEDED_TEST_DATA_FOLDER, "AUX_ECMWFT.grib"))
    with open_accessor(grib_store, indexpath=""):
        assert grib_store[eo_path].shape == shape
        assert (
            dict(
                (key, value.strip() if isinstance(value, str) else value)
                for key, value in grib_store[eo_path].attrs.items()
            )
            == attrs
        )
        for key, value in sampled_values.items():
            testing.assert_allclose(grib_store[eo_path]._data.to_numpy()[key], value)


@pytest.mark.unit
def test_grib_exceptions(EMBEDED_TEST_DATA_FOLDER: str):
    grib_store = EOGribAccessor(os.path.join(EMBEDED_TEST_DATA_FOLDER, "AUX_ECMWFT.grib"))
    with open_accessor(grib_store, indexpath=""):
        with pytest.raises(KeyError):
            set(grib_store.iter("test"))
        with pytest.raises(KeyError):
            set(grib_store.iter("coordinates/test"))
        with pytest.raises(KeyError):
            grib_store["test"]
        with pytest.raises(KeyError):
            grib_store["coordinates/test"]


@pytest.mark.unit
@pytest.mark.parametrize("mapping", [lazy_fixture("S2_MSIL1C_MAPPING")])
@pytest.mark.parametrize(
    "array_size, expected_data, xpath",
    [
        (
            (23, 23),
            numpy.array([numpy.array(range(i * 23, (i + 1) * 23)) for i in range(23)]),
            "n1:Geometric_Info/Tile_Angles/Sun_Angles_Grid/Zenith/Values_List",
        ),
        (
            (23, 23),
            numpy.full((23, 23), 1.23, dtype=float),
            "n1:Geometric_Info/Tile_Angles/Sun_Angles_Grid/Azimuth/Values_List",
        ),
    ],
)
def test_xml_angles_accessor(EMBEDED_TEST_DATA_FOLDER, mapping, array_size, expected_data, xpath):
    # Create and open xml angles accessor
    with open(mapping) as mapping_file:
        map_config = json.load(mapping_file)
    config = {"namespace": map_config["xml_mapping"]["namespace"]}
    xml_accessor = XMLAnglesAccessor(os.path.join(EMBEDED_TEST_DATA_FOLDER, "MTD_TL.xml"))
    with open_accessor(xml_accessor, **config):
        # verify data shapes / data name / data type
        assert xml_accessor[xpath].data.shape == array_size
        assert isinstance(xml_accessor[xpath], EOVariable)
        # create an xarray with a user defined value
        # check if all data from an xpath match with user defined xarray
        assert numpy.all(xml_accessor[xpath].data == expected_data)


@pytest.mark.unit
@pytest.mark.parametrize("mapping", [lazy_fixture("S2_MSIL1C_MAPPING")])
@pytest.mark.parametrize("array_size", [(23,)])
@pytest.mark.parametrize("ul, dummy_array_factor, kind, reversed", [(300000, 1, "x", "y"), (4800000, -1, "y", "x")])
def test_xml_tiepoints_accessor(EMBEDED_TEST_DATA_FOLDER, mapping, ul, dummy_array_factor, kind, reversed, array_size):
    xpath = 'n1:Geometric_Info/Tile_Geocoding/Geoposition[@resolution="10"]/UL{}'
    # Compute a user defined tie points array with values similar with ones from XML.
    COL_STEP = 5000

    # Create XMLAccessors configuration
    with open(mapping) as mapping_file:
        map_config = json.load(mapping_file)

    config = {
        "namespace": map_config["xml_mapping"]["namespace"],
        "step_path": map_config["xml_mapping"]["xmltp_angles"][f"step_{kind}_angle"],
        "values_path": map_config["xml_mapping"]["xmltp_angles"]["angle_values"],
    }
    tp_accessor = XMLTPAccessor(os.path.join(EMBEDED_TEST_DATA_FOLDER, "MTD_TL.xml"))
    dummy_array = [
        ul + (dummy_array_factor * idx) * COL_STEP + (dummy_array_factor * COL_STEP / 2) for idx in range(array_size[0])
    ]

    # Create XMLAccessors
    tp_accessor = XMLTPAccessor(os.path.join(EMBEDED_TEST_DATA_FOLDER, "MTD_TL.xml"))
    with open_accessor(tp_accessor, **config):
        assert tp_accessor[xpath.format(kind.upper())].shape == array_size
        print(f"xpath {xpath.format(kind.upper())}")
        assert numpy.array_equal(dummy_array, tp_accessor[xpath.format(kind.upper())])

        # Verify incorrect path
        with pytest.raises(KeyError):
            tp_accessor["random_incorect_xpath"]


@pytest.mark.unit
@pytest.mark.parametrize(
    "store, kwargs",
    [
        (FromAttributesToVariableAccessor(""), {}),
        (FromAttributesToFlagValueAccessor(""), {"flag_values": [1, 2, 3], "flag_meanings": "23 1 5"}),
    ],
)
@pytest.mark.parametrize("attrs, attr_name, index", [({"a": [23]}, "a", 0), ({"a": [23], "B": [1, 5, 23]}, "B", 1)])
def test_fromattributestovarstore(
    attrs: dict,
    store: FromAttributesToVariableAccessor,
    attr_name: str,
    index: Any,
    kwargs: dict,
):
    with (
        mock.patch.object(EmptyTestStore, "__getitem__", return_value=EOGroup(attrs=attrs)),
        mock.patch.object(EmptyTestStore, "__iter__", return_value=iter(["value", "other"])),
        mock.patch.object(EmptyTestStore, "__len__", return_value=2),
    ):
        store.open(
            store_cls="tests.product.test_eo_container.EmptyTestStore", attr_name=attr_name, index=index, **kwargs
        )
        assert store._extract_data("value"), [attrs[attr_name][index]]

        assert len([i for i in store]) == len(store)
        assert len([i for i in store]) == len([i for i in store.iter("")])

    with pytest.raises(NotImplementedError):
        store.write_attrs("", {})


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.parametrize(
    "path, mapping",
    [(lazy_fixture("S3_OL_1_ZIP"), lazy_fixture("S3_OL_1_MAPPING"))],
)
def test_extended_xml_manifest_accessor(path: str, mapping: str, tmp_path: pathlib.Path):
    fsmap = fsspec.get_mapper(path)
    xmlfile = "xfdumanifest.xml"
    filepath = fsmap.fs.glob(f"*/{xmlfile}")[0]
    (tmp_path / xmlfile).write_bytes(fsmap[filepath])
    with open(mapping) as mapping_file:
        map_olci = json.load(mapping_file)
    config = {"namespaces": map_olci["namespaces"], "mapping": map_olci["stac_discovery"]}
    manifest_accessor = XMLManifestAccessor(tmp_path / xmlfile)
    with open_accessor(manifest_accessor, **config):
        eog = manifest_accessor[""]
        assert isinstance(eog, EOGroup)
        stac_discovery = eog.attrs
        expected_type = "Feature"
        expected_instrument = "OLCI"
        expected_FR_res = 270
        expected_bright_percent = 3.586159
        expected_links = [{"rel": "self", "href": "./.zattrs.json", "type": "application/json"}]
        assert stac_discovery["type"] == expected_type
        assert stac_discovery["properties"]["instrument"] == expected_instrument
        assert isinstance(stac_discovery["properties"]["eopf:resolutions"]["FR"], int)
        assert stac_discovery["properties"]["eopf:resolutions"]["FR"] == expected_FR_res
        assert isinstance(
            stac_discovery["properties"]["eopf:product"]["pixel_classification"]["bright"]["percent"],
            float,
        )
        assert (
            stac_discovery["properties"]["eopf:product"]["pixel_classification"]["bright"]["percent"]
            == expected_bright_percent
        )
        assert stac_discovery["links"] == expected_links
    config = {"namespaces": map_olci["namespaces"], "mapping": map_olci["conditions_metadata"]}
    manifest_accessor = XMLManifestAccessor(tmp_path / xmlfile)
    with open_accessor(manifest_accessor, **config):
        eog = manifest_accessor[""]
        assert isinstance(eog, EOGroup)
        conditions_metadata = eog.attrs
        expected_bands_number = 21
        expected_band_7_name = "Oa07"
        expected_band_7_central_wavelength = 620.0
        expected_ephemeris = {
            "start": {
                "TAI": "2020-01-01T09:33:53.825486",
                "UTC": "2020-01-01T09:33:16.825486Z",
                "UT1": "2020-01-01T09:33:16.648568",
                "position": {"x": -7134399.613, "y": -838641.089, "z": -0.004},
                "velocity": {"x": -183.334412, "y": 1631.071145, "z": 7366.537065},
            },
            "stop": {
                "TAI": "2020-01-01T11:14:52.990229",
                "UTC": "2020-01-01T11:14:15.990229Z",
                "UT1": "2020-01-01T11:14:15.813289",
                "position": {"x": -6810629.029, "y": 2284455.415, "z": -0.001},
                "velocity": {"x": 529.833647, "y": 1553.517139, "z": 7366.523391},
            },
        }
        assert len(conditions_metadata["band_descriptions"]) == expected_bands_number
        assert (
            conditions_metadata["band_descriptions"][expected_band_7_name]["central_wavelength"]
            == expected_band_7_central_wavelength
        )
        assert isinstance(conditions_metadata["band_descriptions"][expected_band_7_name]["central_wavelength"], float)
        assert conditions_metadata["orbit_reference"]["ephemeris"] == expected_ephemeris
        assert conditions_metadata
        from datetime import datetime

        assert datetime.strptime(
            conditions_metadata["orbit_reference"]["ephemeris"]["start"]["TAI"],
            "%Y-%m-%dT%H:%M:%S.%f",
        )
    with pytest.raises(NotImplementedError):
        manifest_accessor.open(mode="wrong_mode")


@pytest.mark.unit
@pytest.mark.parametrize("mapping", [lazy_fixture("S2_MSIL1C_MAPPING")])
def test_sub_xml_angle(EMBEDED_TEST_DATA_FOLDER, mapping):
    with open(mapping) as mapping_file:
        map_config = json.load(mapping_file)
    config = {"namespace": map_config["xml_mapping"]["namespace"]}
    accessor = XMLAnglesAccessor(os.path.join(EMBEDED_TEST_DATA_FOLDER, "MTD_TL.xml"))

    with pytest.raises(NotImplementedError):
        accessor.open(mode="wrong_mode")
        assert True

    with pytest.raises(TypeError):
        local_config = {}
        # Openening accessor with no configuration, should raise keyerror
        with open_accessor(accessor, **local_config):
            assert True

    with open_accessor(accessor, **config):
        assert len(accessor) == 0

    with pytest.raises(NotImplementedError):
        accessor["key"] = "value"
        assert True

    with pytest.raises(NotImplementedError):
        accessor.write_attrs(None, None)
        assert True


@pytest.mark.unit
def test_mtd_accessor_must_be_open():
    """Given a manifest store, when accessing items inside it without previously opening it,
    the function must raise a AccessorNotOpenError error.
    """
    store = XMLManifestAccessor(_FILES["json"])
    with pytest.raises(AccessorNotOpenError):
        store["a_group"]

    with pytest.raises(AccessorNotOpenError):
        for _ in store:
            continue


@pytest.mark.unit
def test_init_manifest_store():
    """Given a manifest store, with an XML file path as URL,
    the manifest's url must match the one given.
    """
    url = "/root/tmp"
    manifest: EOAccessor = XMLManifestAccessor(url)
    assert manifest.url == url


@pytest.mark.unit
@pytest.mark.parametrize(
    "config, exception_type",
    [
        ({"mapping": {}}, MissingArgumentError),
        ({"namespaces": {}}, MissingArgumentError),
        ({"namespaces": {}, "mapping": {}}, FileNotFoundError),
    ],
)
def test_open_manifest_store(config: Optional[dict], exception_type: Exception):
    """Given a manifest store, without passing configuration parameters
    the function must raise a MissingConfigurationParameter error.
    """
    store: EOAccessor = XMLManifestAccessor(_FILES["json"])
    with pytest.raises(exception_type):
        store.open(**config)


@pytest.mark.unit
def test_close_manifest_store():
    """Given a manifest store, when trying to close it while not previously opening it,
    the function must raise a AccessorNotOpenError error.
    """
    store: EOAccessor = XMLManifestAccessor(_FILES["json"])
    with pytest.raises(AccessorNotOpenError):
        store.close()


@pytest.mark.unit
@pytest.mark.parametrize(
    "store_cls, format_file, params",
    [
        (EORasterIOAccessor, "tiff", {}),
        (EORasterIOAccessor, "jp2", {}),
    ],
)
def test_rasters(dask_client_all, store_cls: type[EORasterIOAccessor], format_file: str, params: dict[str, Any]):
    file_name = f"a_file.{format_file}"
    raster = store_cls(file_name)

    with patch("rioxarray.open_rasterio") as mock_function:
        data_val = [[1, 2, 3], [3, 4, 5], [6, 7, 8]]
        coord_a = [1, 2, 4]
        coord_b = [14, 5, 7]
        mock_function.return_value = xarray.DataArray(
            data_val,
            coords={
                "a": coord_a,
                "b": coord_b,
            },
        )
        with open_accessor(raster, mode="r", **params):
            value = raster[""]
            assert isinstance(value, EOGroup)
            assert sum([1 for _ in raster]) == len(raster)

            assert isinstance(value["value"], EOVariable)
            assert np.array_equal(value["value"]._data, data_val)

            assert isinstance(raster["value"], EOVariable)
            assert np.array_equal(value["value"]._data, data_val)
            assert raster.is_variable("value")
            assert not raster.is_group("value")

            assert isinstance(raster["coordinates"], EOGroup)
            assert raster.is_group("coordinates")
            assert not raster.is_variable("coordinates")

            assert isinstance(raster["coordinates"]["a"], EOVariable)
            assert np.array_equal(raster["coordinates"]["a"]._data, coord_a)
            assert np.array_equal(raster["coordinates/a"]._data, coord_a)

            assert isinstance(raster["coordinates"]["b"], EOVariable)
            assert np.array_equal(raster["coordinates"]["b"]._data, coord_b)
            assert np.array_equal(raster["coordinates/b"]._data, coord_b)

            assert len([i for i in raster.iter("coordinates")]) == 2
            assert len([i for i in raster.iter("value")]) == 0

            not_existing_key = "not_existing_key"
            with pytest.raises(AccessorInvalidRequestError):
                raster[not_existing_key]
            assert not raster.is_group(not_existing_key)
            assert not raster.is_variable(not_existing_key)

        for return_val in [xarray.Dataset(data_vars={"a": xarray.DataArray()}), [xarray.Dataset()]]:
            mock_function.return_value = return_val
            with open_accessor(raster, mode="r", **params):
                with pytest.raises(NotImplementedError):
                    raster[""]
                with pytest.raises(NotImplementedError):
                    [i for i in raster.iter("")]
                with pytest.raises(NotImplementedError):
                    [i for i in raster.iter("not_implemeted")]

            with pytest.raises(AccessorNotOpenError):
                raster.close()
