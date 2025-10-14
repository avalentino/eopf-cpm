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
from typing import Tuple

import dask.array
import pytest

from eopf.accessor.netcdf_accessors import (
    EONetCDFAccessor,
    EONetCDFAccessorNCpy,
    EONetCDFDAttrAccessor,
    EONetCDFDimensionAccessor,
    EONetCDFMetadataAccessor,
)
from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.exceptions import AccessorNotOpenError
from eopf.exceptions.errors import (
    AccessorInvalidRequestError,
    MissingArgumentError,
)
from eopf.product.eo_group import EOGroup
from eopf.product.eo_variable import EOVariable
from tests.data_retrieval import (
    S3_CONFIG_REAL,
    S3_TEST_DATA_PATH,
    S3_TEST_DATA_PROTOCOL,
)

"""
NetCDFAccessor
"""


@pytest.mark.unit
@pytest.mark.parametrize(
    "key, point, value, attrs",
    [
        (
            "x_an",
            (0, 0),
            -1000000.0,
            {"long_name": "Geolocated x (across track) coordinate of detector FOV centre", "units": "m"},
        ),
        (
            "x_an",
            (500, 500),
            748094.0,
            {"long_name": "Geolocated x (across track) coordinate of detector FOV centre", "units": "m"},
        ),
        (
            "y_an",
            (0, 0),
            -5000000.0,
            {"long_name": "Geolocated y (along track) coordinate of detector FOV centre", "units": "m"},
        ),
        (
            "y_an",
            (500, 500),
            9982876.0,
            {"long_name": "Geolocated y (along track) coordinate of detector FOV centre", "units": "m"},
        ),
    ],
)
def test_netcdf_accessor(EMBEDED_TEST_DATA_FOLDER: str, key: str, point: Tuple, value: float, attrs: dict):
    netcdf_accessor = EONetCDFAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
        ),
    )

    netcdf_accessor.open()

    try:
        accessors_attrs = netcdf_accessor[key].attrs
        for k, v in attrs.items():
            assert k in accessors_attrs.keys()
            assert accessors_attrs[k] == v

        val = netcdf_accessor[key].data.data.compute()
        assert val.data[point[0], point[1]] == value
        assert EONetCDFAccessor.guess_can_read(
            os.path.join(
                EMBEDED_TEST_DATA_FOLDER,
                "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
            ),
        )
        assert len(netcdf_accessor) != 0
        assert netcdf_accessor.is_group("")
        assert not netcdf_accessor.is_variable("")
        for g in netcdf_accessor:
            assert isinstance(g, str)
    finally:
        netcdf_accessor.close()


@pytest.mark.unit
@pytest.mark.real_s3
@pytest.mark.parametrize(
    "key, point, value, attrs",
    [
        (
            "x_an",
            (0, 0),
            -1000000.0,
            {"long_name": "Geolocated x (across track) coordinate of detector FOV centre", "units": "m"},
        ),
        (
            "x_an",
            (500, 500),
            748094.0,
            {"long_name": "Geolocated x (across track) coordinate of detector FOV centre", "units": "m"},
        ),
        (
            "y_an",
            (0, 0),
            -5000000.0,
            {"long_name": "Geolocated y (along track) coordinate of detector FOV centre", "units": "m"},
        ),
        (
            "y_an",
            (500, 500),
            9982876.0,
            {"long_name": "Geolocated y (along track) coordinate of detector FOV centre", "units": "m"},
        ),
    ],
)
def test_netcdf_accessor_s3(key: str, point: Tuple, value: float, attrs: dict):
    netcdf_accessor = EONetCDFAccessor(
        AnyPath(
            f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}"
            f"/embedbed/S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
            **dict(S3_CONFIG_REAL),
        ),
    )

    netcdf_accessor.open()

    try:
        accessors_attrs = netcdf_accessor[key].attrs
        for k, v in attrs.items():
            assert k in accessors_attrs.keys()
            assert accessors_attrs[k] == v

        val = netcdf_accessor[key].data.data.compute()
        assert val.data[point[0], point[1]] == value
        assert EONetCDFAccessor.guess_can_read(
            AnyPath(
                f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}"
                f"/embedbed/S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
                **dict(S3_CONFIG_REAL),
            ),
        )
        assert len(netcdf_accessor) != 0
        assert netcdf_accessor.is_group("")
        assert not netcdf_accessor.is_variable("")
        for g in netcdf_accessor:
            assert isinstance(g, str)
    finally:
        netcdf_accessor.close()


@pytest.mark.unit
def test_netcdf_accessor_not_open_errors(EMBEDED_TEST_DATA_FOLDER: str):
    netcdf_accessor = EONetCDFAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
        ),
    )
    with pytest.raises(AccessorNotOpenError):
        len(netcdf_accessor)
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.close()
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.is_group("")
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.is_variable("")
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor["x_an"] = EOVariable()
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.write_attrs("/", {})
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.iter("")


@pytest.mark.unit
def test_netcdf_accessor_write(OUTPUT_DIR):
    netcdf_accessor = EONetCDFAccessor(
        os.path.join(
            OUTPUT_DIR,
            "tmp_data.nc",
        ),
    )
    netcdf_accessor.open(mode=OpeningMode.CREATE)
    netcdf_accessor["x_an"] = EOVariable(name="x_an", data=dask.array.zeros((500, 500)))
    netcdf_accessor.write_attrs("x_an", {"machin": "truc"})
    del netcdf_accessor["x_an"]


"""
NetCDFDimensionAccessor
"""


@pytest.mark.unit
@pytest.mark.parametrize(
    "key, point, value",
    [("orphan_pixels", 0, 0)],
)
def test_netcdf_dimension_accessor(EMBEDED_TEST_DATA_FOLDER: str, key: str, point: Tuple, value: float):
    netcdf_accessor = EONetCDFDimensionAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "S3B_SL_1_RBT____20230824T091058_cartesian_in.nc",
        ),
    )

    netcdf_accessor.open()
    val = netcdf_accessor[key].data.compute()

    try:
        # Doesn't support register_requested_parameter
        netcdf_accessor["truc"] = EOVariable()
        assert val.data[point] == value
        # see coment on the function
        assert not EONetCDFDimensionAccessor.guess_can_read(
            os.path.join(
                EMBEDED_TEST_DATA_FOLDER,
                "S3B_SL_1_RBT____20230824T091058_cartesian_in.nc",
            ),
        )
        assert len(netcdf_accessor) != 0
        assert not netcdf_accessor.is_group("")
        assert netcdf_accessor.is_variable("")
        for g in netcdf_accessor:
            assert isinstance(g, str)
        with pytest.raises(KeyError):
            netcdf_accessor["machin"]
    finally:
        netcdf_accessor.close()


@pytest.mark.unit
def test_netcdf_dimension_accessor_not_open_errors(EMBEDED_TEST_DATA_FOLDER: str):
    netcdf_accessor = EONetCDFDimensionAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
        ),
    )
    # Not supported, should raise an error ?
    with pytest.raises(NotImplementedError):
        netcdf_accessor.open(mode=OpeningMode.CREATE)
    with pytest.raises(AccessorNotOpenError):
        len(netcdf_accessor)
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor["x_an"]
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.close()
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.is_group("")
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.is_variable("")
    # no effect
    netcdf_accessor["x_an"] = EOVariable()
    with pytest.raises(NotImplementedError):
        netcdf_accessor.write_attrs("/", {})
    with pytest.raises(AccessorNotOpenError):
        for g in netcdf_accessor:
            assert isinstance(g, str)


"""
EONetCDFDAttrAccessor
"""


@pytest.mark.unit
@pytest.mark.parametrize(
    "mapping, values",
    [
        (
            {
                "voltage_gain_applied_to_detector_signal_s1_an": "to_float(S3B_SL_1_RBT____20230824T091058_S1_"
                "quality_an.nc:S1_FEE_gain_an)",
                "voltage_gain_applied_to_detector_signal_s1_an_str": "S3B_SL_1_RBT____20230824T091058_S1_"
                "quality_an.nc:S1_FEE_gain_an",
                "not_found": "S3B_SL_1_RBT____20230824T091058_S1_quality_an.nc:S1_FEE_an",
            },
            {
                "voltage_gain_applied_to_detector_signal_s1_an": 1.0,
                "voltage_gain_applied_to_detector_signal_s1_an_str": 1.0,
            },
        ),
    ],
)
def test_netcdf_to_attr_accessor(EMBEDED_TEST_DATA_FOLDER: str, mapping: dict, values: dict):
    netcdf_accessor = EONetCDFDAttrAccessor(os.path.join(EMBEDED_TEST_DATA_FOLDER))

    netcdf_accessor.open(mapping=mapping)
    val = netcdf_accessor[""]
    assert isinstance(val, EOGroup)
    try:
        for g in val.attrs.keys():
            assert values[g] == val.attrs[g]
        # see coment on the function
        assert not EONetCDFDAttrAccessor.guess_can_read(os.path.join(EMBEDED_TEST_DATA_FOLDER))
        assert len(netcdf_accessor) != 0
        assert netcdf_accessor.is_group("")
        assert not netcdf_accessor.is_variable("")
        for g in netcdf_accessor:
            assert isinstance(g, str)

    finally:
        netcdf_accessor.close()


@pytest.mark.unit
def test_netcdf_to_attr_accessor_not_open_errors(EMBEDED_TEST_DATA_FOLDER: str):
    netcdf_accessor = EONetCDFDAttrAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
        ),
    )
    with pytest.raises(MissingArgumentError):
        netcdf_accessor.open()
    # Not implemented, should raise exception ?
    netcdf_accessor.open(mode="w")
    netcdf_accessor["truc"] = EOVariable()
    netcdf_accessor.write_attrs("truc", {})
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor["x_an"]
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.close()
    with pytest.raises(AccessorNotOpenError):
        for g in netcdf_accessor[""]:
            assert isinstance(g, str)
    with pytest.raises(AccessorNotOpenError):
        len(netcdf_accessor)
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.iter("")


"""
NetCDFAccessorNCpy
"""


@pytest.mark.unit
@pytest.mark.parametrize(
    "key, point, value",
    [
        ("x_an", (0, 0), -1000000.0),
        ("x_an", (500, 500), 748094.0),
        ("y_an", (0, 0), -5000000.0),
        ("y_an", (500, 500), 9982876.0),
    ],
)
def test_netcdfNCpy_accessor(EMBEDED_TEST_DATA_FOLDER: str, key: str, point: Tuple, value: float):
    netcdf_accessor = EONetCDFAccessorNCpy(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
        ),
    )

    netcdf_accessor.open()
    val = netcdf_accessor[key].data.data.compute()

    try:
        assert val.data[point[0], point[1]] == value
        # See comment on function
        assert not EONetCDFAccessorNCpy.guess_can_read(
            os.path.join(
                EMBEDED_TEST_DATA_FOLDER,
                "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
            ),
        )
        assert len(netcdf_accessor) != 0
        assert netcdf_accessor.is_group("")
        assert not netcdf_accessor.is_variable("")
        for g in netcdf_accessor:
            assert isinstance(g, str)
        for g in netcdf_accessor.iter(""):
            assert isinstance(g, str)
        with pytest.raises(KeyError):
            netcdf_accessor["machin"]
    finally:
        netcdf_accessor.close()


@pytest.mark.unit
def test_netcdfNCpy_accessor_not_open_errors(EMBEDED_TEST_DATA_FOLDER: str):
    netcdf_accessor = EONetCDFAccessorNCpy(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
        ),
    )
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor["x_an"]
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.close()
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.is_group("")
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.is_variable("")
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor["x_an"] = EOVariable()
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.write_attrs("/", {})
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.iter("/")
    with pytest.raises(AccessorNotOpenError):
        for f in netcdf_accessor:
            pass
    with pytest.raises(AccessorNotOpenError):
        len(netcdf_accessor)
    with pytest.raises(AccessorInvalidRequestError):
        netcdf_accessor = EONetCDFAccessorNCpy("s3:machin.nc")
        netcdf_accessor.open(mode=OpeningMode.CREATE)


@pytest.mark.unit
def test_netcdfNCpy_accessor_write(OUTPUT_DIR):
    netcdf_accessor = EONetCDFAccessorNCpy(
        os.path.join(
            OUTPUT_DIR,
            "tmp_data.nc",
        ),
    )
    netcdf_accessor.open(mode=OpeningMode.CREATE)
    netcdf_accessor["x_an"] = EOVariable(name="x_an", data=dask.array.zeros((500, 500)))
    netcdf_accessor["machin/x_an"] = EOVariable(name="x_an", data=dask.array.zeros((500, 500)))
    netcdf_accessor.write_attrs("x_an", {"machin": "truc"})
    del netcdf_accessor["x_an"]
    with pytest.raises(AccessorInvalidRequestError):
        netcdf_accessor["x_an"] = ""


@pytest.mark.unit
def test_netcdfMetadataAccessor(EMBEDED_TEST_DATA_FOLDER):
    netcdf_accessor = EONetCDFMetadataAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "s1a-wv2-ocn-vv-20240926t080654-20240926t080657-055833-06d2b0-040.nc",
        ),
    )
    mapping = {
        "title": "Text('Sentinel-1 OCN OSW Product')",
        "mission_phase": "missionPhase",
        "polarisation": "polarisation",
        "algorithm_version": "oswAlgorithmVersion",
        "gmf": "gmf",
        "polarisation_ratio": "polarisationRatio",
        "processing_start_time": "processingStartTime",
        "processing_center": "processingCenter",
        "clm_source": "clmSource",
        "bathymetry_source": "bathySource",
        "wind_source": "windSource",
        "statevector_utc": "statevectorUtc",
        "statevector_pos": "statevectorPos",
        "statevector_vel": "statevectorVel",
        "statevector_acc": "statevectorAcc",
        "ground_velocity": "groundVelocity",
        "prf": "prf",
        "radar_frequency": "radarFrequency",
        "radar_sampling_freq": "raSamplingFreq",
        "azimuth_sampling_freq": "azSamplingFreq",
        "noise_correction": "oswNoiseCorrection",
        "l2rp_version": "Text(Product prototype)",
        "osw_status": "oswStatus",
        "eopf_category": "Text(eoproduct)",
    }

    netcdf_accessor.open(mapping=mapping)
    data = netcdf_accessor[""]
    assert data is not None
    assert data.attrs
    assert data.attrs["processing_start_time"] == "2024-09-26T09:23:53.977516Z"
    assert data.attrs["prf"] == 1650.168040094962
