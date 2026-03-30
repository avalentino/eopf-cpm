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
from xarray import DataArray

from eopf.accessor.netcdf_accessors import (
    EONetCDFAccessor,
    EONetCDFAccessorNCpy,
    EONetCDFDAttrAccessor,
    EONetCDFDimensionAccessor,
    EONetCDFMetadataAccessor,
)
from eopf.common.file_utils import AnyPath
from eopf.exceptions import AccessorNotOpenError
from eopf.exceptions.errors import (
    AccessorInvalidRequestError,
    MissingArgumentError,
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
def test_netcdf_accessor(EMBEDED_TEST_DATA_FOLDER_UNIT: str, key: str, point: Tuple, value: float, attrs: dict):
    netcdf_accessor = EONetCDFAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER_UNIT,
            "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
        ),
    )

    netcdf_accessor.open()

    try:
        accessors_attrs = netcdf_accessor.get_data(key).attrs
        for k, v in attrs.items():
            assert k in accessors_attrs.keys()
            assert accessors_attrs[k] == v

        val = netcdf_accessor.get_data(key).compute()
        assert val[point[0], point[1]] == value
        assert EONetCDFAccessor.guess_can_read(
            os.path.join(
                EMBEDED_TEST_DATA_FOLDER_UNIT,
                "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
            ),
        )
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
def test_netcdf_accessor_s3(key: str, point: Tuple, value: float, attrs: dict, s3_test_data, s3_config_real):

    in_path = AnyPath(
        f"{s3_test_data[0]}://{s3_test_data[1]}/embedbed/S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
        **dict(s3_config_real),
    )
    assert in_path.exists()
    netcdf_accessor = EONetCDFAccessor(in_path)

    netcdf_accessor.open()

    try:
        accessors_attrs = netcdf_accessor.get_data(key).attrs
        for k, v in attrs.items():
            assert k in accessors_attrs.keys()
            assert accessors_attrs[k] == v

        val = netcdf_accessor.get_data(key).compute()
        assert val[point[0], point[1]] == value
        assert EONetCDFAccessor.guess_can_read(
            AnyPath(
                f"{s3_test_data[0]}://{s3_test_data[1]}/embedbed/S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
                **dict(s3_config_real),
            ),
        )

    finally:
        netcdf_accessor.close()


@pytest.mark.unit
def test_netcdf_accessor_not_open_errors(EMBEDED_TEST_DATA_FOLDER_UNIT: str):
    netcdf_accessor = EONetCDFAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER_UNIT,
            "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
        ),
    )
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.close()
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.write_data("x_an", DataArray())
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.write_attrs("/", {})


"""
NetCDFDimensionAccessor
"""


@pytest.mark.unit
@pytest.mark.parametrize(
    "key, point, value",
    [("orphan_pixels", 0, 0)],
)
def test_netcdf_dimension_accessor(EMBEDED_TEST_DATA_FOLDER_UNIT: str, key: str, point: Tuple, value: float):
    netcdf_accessor = EONetCDFDimensionAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER_UNIT,
            "S3B_SL_1_RBT____20230824T091058_cartesian_in.nc",
        ),
    )

    netcdf_accessor.open()
    val = netcdf_accessor.get_data(key).compute()

    try:
        # Doesn't support register_requested_parameter
        with pytest.raises(NotImplementedError):
            netcdf_accessor.write_data("truc", DataArray())
        assert val[point] == value
        # see coment on the function
        assert not EONetCDFDimensionAccessor.guess_can_read(
            os.path.join(
                EMBEDED_TEST_DATA_FOLDER_UNIT,
                "S3B_SL_1_RBT____20230824T091058_cartesian_in.nc",
            ),
        )

        with pytest.raises(TypeError):
            netcdf_accessor["machin"]
    finally:
        netcdf_accessor.close()


@pytest.mark.unit
def test_netcdf_dimension_accessor_not_open_errors(EMBEDED_TEST_DATA_FOLDER_UNIT: str):
    netcdf_accessor = EONetCDFDimensionAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER_UNIT,
            "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
        ),
    )
    # Not supported, should raise an error ?
    with pytest.raises(NotImplementedError):
        netcdf_accessor.open(mode="w")
    with pytest.raises(TypeError):
        len(netcdf_accessor)
    with pytest.raises(TypeError):
        netcdf_accessor["x_an"]
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.close()

    # no effect
    with pytest.raises(NotImplementedError):
        netcdf_accessor.write_data("x_an", DataArray())
    with pytest.raises(NotImplementedError):
        netcdf_accessor.write_attrs("/", {})
    with pytest.raises(TypeError):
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
def test_netcdf_to_attr_accessor(EMBEDED_TEST_DATA_FOLDER_UNIT: str, mapping: dict, values: dict):
    netcdf_accessor = EONetCDFDAttrAccessor(os.path.join(EMBEDED_TEST_DATA_FOLDER_UNIT))

    netcdf_accessor.open(mapping=mapping)
    val = netcdf_accessor.get_data("")
    assert isinstance(val, DataArray)
    try:
        for g in val.attrs.keys():
            assert values[g] == val.attrs[g]
        # see coment on the function
        assert not EONetCDFDAttrAccessor.guess_can_read(os.path.join(EMBEDED_TEST_DATA_FOLDER_UNIT))

    finally:
        netcdf_accessor.close()


@pytest.mark.unit
def test_netcdf_to_attr_accessor_not_open_errors(EMBEDED_TEST_DATA_FOLDER_UNIT: str):
    netcdf_accessor = EONetCDFDAttrAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER_UNIT,
            "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
        ),
    )
    with pytest.raises(MissingArgumentError):
        netcdf_accessor.open()
    # Not implemented, should raise exception ?
    netcdf_accessor.open(mode="w")
    with pytest.raises(NotImplementedError):
        netcdf_accessor.write_data("truc", DataArray())
    with pytest.raises(NotImplementedError):
        netcdf_accessor.write_attrs("truc", {})
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.get_data("x_an")
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.close()
    with pytest.raises(AccessorNotOpenError):
        for g in netcdf_accessor.get_data(""):
            assert isinstance(g, str)
    with pytest.raises(TypeError):
        len(netcdf_accessor)
    with pytest.raises(AttributeError):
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
def test_netcdfNCpy_accessor(EMBEDED_TEST_DATA_FOLDER_UNIT: str, key: str, point: Tuple, value: float):
    netcdf_accessor = EONetCDFAccessorNCpy(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER_UNIT,
            "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
        ),
    )

    netcdf_accessor.open()
    val = netcdf_accessor.get_data(key).compute()

    try:
        print("valoute")
        print(val)
        print(val[point[0], point[1]])
        assert val[point[0], point[1]] == value
        # See comment on function
        assert not EONetCDFAccessorNCpy.guess_can_read(
            os.path.join(
                EMBEDED_TEST_DATA_FOLDER_UNIT,
                "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
            ),
        )
        with pytest.raises(TypeError):
            netcdf_accessor["machin"]
    finally:
        netcdf_accessor.close()


@pytest.mark.unit
def test_netcdfNCpy_accessor_not_open_errors(EMBEDED_TEST_DATA_FOLDER_UNIT: str):
    netcdf_accessor = EONetCDFAccessorNCpy(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER_UNIT,
            "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc",
        ),
    )
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.get_data("x_an")
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.close()
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.write_data("x_an", DataArray())
    with pytest.raises(AccessorNotOpenError):
        netcdf_accessor.write_attrs("/", {})
    with pytest.raises(AccessorInvalidRequestError):
        netcdf_accessor = EONetCDFAccessorNCpy("s3:machin.nc")
        netcdf_accessor.open(mode="w")


@pytest.mark.unit
def test_netcdfNCpy_accessor_write(OUTPUT_DIR):
    netcdf_accessor = EONetCDFAccessorNCpy(
        os.path.join(
            OUTPUT_DIR,
            "tmp_data.nc",
        ),
    )
    netcdf_accessor.open(mode="w")
    netcdf_accessor.write_data("x_an", DataArray(name="x_an", data=dask.array.zeros((500, 500))))
    netcdf_accessor.write_data("machin/x_an", DataArray(name="x_an", data=dask.array.zeros((500, 500))))
    netcdf_accessor.write_attrs("x_an", {"machin": "truc"})


@pytest.mark.unit
def test_netcdfMetadataAccessor(EMBEDED_TEST_DATA_FOLDER_UNIT):
    netcdf_accessor = EONetCDFMetadataAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER_UNIT,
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
    data = netcdf_accessor.get_data("")
    assert data is not None
    assert data.attrs
    assert data.attrs["processing_start_time"] == "2024-09-26T09:23:53.977516Z"
    assert data.attrs["prf"] == 1650.168040094962
