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
from typing import Any
from unittest.mock import patch

import numpy as np
import pyproj
import pytest
import xarray
from rioxarray.crs import crs_from_user_input
from rioxarray.raster_array import RasterArray

from eopf.accessor.rasterio import EORasterIOAccessor, EORasterIOAccessorToAttr
from eopf.accessor.conveniences import open_accessor
from eopf.accessor.rasterio import EOMultiSourceRasterIOAccessor
from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.exceptions.errors import (
    AccessorInvalidRequestError,
    AccessorNotOpenError,
    MissingArgumentError,
)
from eopf.product import EOGroup, EOVariable
from tests.data_retrieval import (
    S3_CONFIG_REAL,
    S3_TEST_DATA_PATH,
    S3_TEST_DATA_PROTOCOL,
)


@pytest.mark.unit
@pytest.mark.parametrize(
    "store_cls, format_file, params",
    [(EORasterIOAccessor, "tiff", {}), (EORasterIOAccessor, "jp2", {})],
)
def test_read_rasters_mock(store_cls: type[EORasterIOAccessor], format_file: str, params: dict[str, Any]):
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

        with open_accessor(raster, mode=OpeningMode.OPEN, **params):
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
            with open_accessor(raster, mode=OpeningMode.OPEN, **params):
                with pytest.raises(NotImplementedError):
                    raster[""]
                with pytest.raises(NotImplementedError):
                    [i for i in raster.iter("")]
                with pytest.raises(NotImplementedError):
                    [i for i in raster.iter("not_implemeted")]

            with pytest.raises(AccessorNotOpenError):
                raster.close()


@pytest.mark.unit
@pytest.mark.parametrize(
    "format_file, params, shape",
    [
        # TODO : I don't hace a small enougth tiff for unit tests
        # ("tiff", {"source_order": ["hh", "hv", "vv", "vh"]}, (32, 5490, 5490)),
        ("jp2", {"source_order": ["hh", "hv", "vv", "vh"]}, (32, 5490, 5490)),
    ],
)
def test_read_multi_rasters(EMBEDED_TEST_DATA_FOLDER: str, format_file: str, params: dict[str, Any], shape: Any):
    file_pattern = os.path.join(EMBEDED_TEST_DATA_FOLDER, "rasterio", f"*.{format_file}")
    raster = EOMultiSourceRasterIOAccessor(file_pattern)

    with pytest.raises(NotImplementedError):
        raster.open(mode=OpeningMode.CREATE)
    with pytest.raises(MissingArgumentError):
        raster.open()
    with raster.open(mode=OpeningMode.OPEN, **params):
        value = raster[""]
        assert value.data.shape == shape
        assert isinstance(value, EOVariable)
        assert len(raster) == 0
        with pytest.raises(NotImplementedError):
            raster[""] = EOGroup()
        with pytest.raises(NotImplementedError):
            raster.write_attrs("", {})
        assert not raster.is_group("")
        assert not raster.is_group("truc")
        assert not raster.is_variable("")
        assert raster.is_variable("truc")


@pytest.mark.unit
@pytest.mark.real_s3
@pytest.mark.parametrize(
    "format_file, params, shape",
    [
        # TODO : I don't hace a small enougth tiff for unit tests
        # ("tiff", {"source_order": ["hh", "hv", "vv", "vh"]}, (32, 5490, 5490)),
        ("jp2", {"source_order": ["hh", "hv", "vv", "vh"]}, (32, 5490, 5490)),
    ],
)
def test_read_multi_rasters_s3(format_file: str, params: dict[str, Any], shape: Any):
    file_pattern = AnyPath(
        f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/embedbed/rasterio/*.{format_file}",
        **dict(S3_CONFIG_REAL),
    )
    print(S3_CONFIG_REAL)
    raster = EOMultiSourceRasterIOAccessor(file_pattern)

    with pytest.raises(NotImplementedError):
        raster.open(mode=OpeningMode.CREATE)
    with pytest.raises(MissingArgumentError):
        raster.open()
    with raster.open(mode=OpeningMode.OPEN, **params):
        value = raster[""]
        assert value.data.shape == shape
        assert isinstance(value, EOVariable)
        assert len(raster) == 0
        with pytest.raises(NotImplementedError):
            raster[""] = EOGroup()
        with pytest.raises(NotImplementedError):
            raster.write_attrs("", {})
        assert not raster.is_group("")
        assert not raster.is_group("truc")
        assert not raster.is_variable("")
        assert raster.is_variable("truc")


@pytest.mark.unit
def test_read_multi_rasters_errors():
    with pytest.raises(FileNotFoundError):
        EOMultiSourceRasterIOAccessor("truc")


@pytest.mark.unit
@pytest.mark.parametrize(
    "store_cls, format_file, params",
    [
        (EORasterIOAccessor, "tiff", {}),
        (EORasterIOAccessor, "jp2", {}),
    ],
)
def test_rasters(store_cls: type[EORasterIOAccessor], format_file: str, params: dict[str, Any]):
    file_name = f"a_file.{format_file}"
    raster = store_cls(file_name)
    OpeningMode.CREATE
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
        with raster.open(mode=OpeningMode.OPEN, **params):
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
            with raster.open(mode=OpeningMode.OPEN, **params):
                with pytest.raises(NotImplementedError):
                    raster[""]
                with pytest.raises(NotImplementedError):
                    [i for i in raster.iter("")]
                with pytest.raises(NotImplementedError):
                    [i for i in raster.iter("not_implemeted")]

            with pytest.raises(AccessorNotOpenError):
                raster.close()


class DataArrayWithRio(xarray.DataArray):
    """Subclass that exposes a .rio attribute."""

    @property
    def rio(self):
        rio = RasterArray(self)
        rio._crs = crs_from_user_input(32633)
        return rio


def test_rasterio_to_attr_accessor():
    mapping = {
        "properties": {
            "p1": "jp2metadata:bounds",
            "p2": "jp2metadata:epgs",
            "p3": "jp2metadata:transform",
            "p4": "jp2metadata:shape",
            "p5": "jp2metadata:crs_wkt",
        },
    }

    data_val = [[[1, 2, 3], [3, 4, 5], [6, 7, 8]]]
    coord_x = [1, 2, 3]
    coord_y = [2, 3, 4]
    array = DataArrayWithRio(
        data_val,
        coords={"band": [0], "x": coord_x, "y": coord_y, "spatial_ref": 1},
        dims=["band", "x", "y"],
    )
    crs = pyproj.CRS.from_epsg(4326)
    attrs = crs.to_cf()
    array = array.assign_coords(dict(spatial_ref=xarray.DataArray(0, attrs=attrs)))

    with patch("rioxarray.open_rasterio") as mock_function:

        mock_function.return_value = array

        accessor = EORasterIOAccessorToAttr("fakepath")
        accessor.open(OpeningMode.OPEN, mapping=mapping)
        eog = accessor[""]

        assert eog.attrs == {
            "properties": {
                "p1": [0.5, 1.5, 3.5, 4.5],
                "p2": 32633,
                "p3": [1.0, 0.0, 0.5, 0.0, 1.0, 1.5, 0.0, 0.0, 1.0],
                "p4": (3, 3),
                "p5": attrs["crs_wkt"],
            },
        }


if __name__ == "__main__":
    test_rasterio_to_attr_accessor()
