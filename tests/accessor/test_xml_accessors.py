import json
import os
import pathlib
from typing import Optional

import fsspec
import numpy
import pytest
from pytest_lazyfixture import lazy_fixture

from eopf.accessor import (
    EOAccessor,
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
