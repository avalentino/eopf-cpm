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

import dask.array as da
import numpy as np
import pytest
import xarray as xr

from eopf.common.constants import (
    DIMENSIONS_NAME,
    FILL_VALUE,
    UNITS,
    STANDARD_NAME,
    EOV_IS_SCALED,
    EOV_IS_MASKED,
    COORDINATES,
)
from eopf.product.dataarray_cpm_extension import CPMVariableAccessor  # noqa: F401


# ---------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------


@pytest.fixture
def da_simple():
    return xr.DataArray(
        da.random.random((10, 20), chunks=(5, 10)),
        dims=("y", "x"),
        name="var",
        attrs={
            "units": "m",
            "long_name": "test variable",
            "dtype": "float32",
            "fill_value": 255,
        },
    )


@pytest.fixture
def da_with_coords():
    y = xr.DataArray(np.arange(10), dims=("y",))
    x = xr.DataArray(np.arange(20), dims=("x",))
    return xr.DataArray(
        da.random.random((10, 20), chunks=(5, 10)),
        dims=("y", "x"),
        coords={"y": y, "x": x},
        attrs={"scale_factor": 0.5, "fill_value": -999},
    )


# ---------------------------------------------------------------------
# assign_dims
# ---------------------------------------------------------------------


@pytest.mark.unit
def test_assign_dims_valid(da_simple):
    out = da_simple.cpm.assign_dims(("row", "col"))
    assert out.dims == ("row", "col")
    assert out.attrs[DIMENSIONS_NAME] == ("row", "col")


@pytest.mark.unit
def test_assign_dims_invalid_length(da_simple):
    with pytest.raises(ValueError):
        da_simple.cpm.assign_dims(("only_one_dim",))


# ---------------------------------------------------------------------
# dims_from_attrs
# ---------------------------------------------------------------------


@pytest.mark.unit
def test_dims_from_attrs_when_absent(da_simple):
    assert da_simple.cpm.dims_from_attrs == ("y", "x")


@pytest.mark.unit
def test_dims_from_attrs_when_present(da_simple):
    modified = da_simple.assign_attrs({DIMENSIONS_NAME: ("A", "B")})
    assert modified.cpm.dims_from_attrs == ("A", "B")


# ---------------------------------------------------------------------
# eov_attrs
# ---------------------------------------------------------------------


@pytest.mark.unit
def test_eov_attrs_basic(da_simple):
    attrs = da_simple.cpm.eov_attrs

    assert attrs["units"] == "m"
    assert attrs["long_name"] == "test variable"
    assert attrs[FILL_VALUE] == 255
    assert STANDARD_NAME not in attrs  # not provided
    assert COORDINATES not in attrs  # no coords in da_simple


@pytest.mark.unit
def test_eov_attrs_with_coords(da_with_coords):
    attrs = da_with_coords.cpm.eov_attrs
    assert COORDINATES in attrs
    assert set(attrs[COORDINATES]) == {"y", "x"}


# ---------------------------------------------------------------------
# update_attrs_from_eov
# ---------------------------------------------------------------------


@pytest.mark.unit
def test_update_attrs_from_eov(da_simple):
    new = da_simple.cpm.update_attrs_from_eov({FILL_VALUE: 10, UNITS: "kg"})
    assert new.attrs["fill_value"] == 10
    assert new.attrs["units"] == "kg"


# ---------------------------------------------------------------------
# is_scaled / is_masked
# ---------------------------------------------------------------------


@pytest.mark.unit
def test_is_scaled_flag():
    da = xr.DataArray(np.ones((2, 2)), attrs={EOV_IS_SCALED: True})
    assert da.cpm.is_scaled is True

    da = xr.DataArray(np.ones((2, 2)), attrs={})
    assert da.cpm.is_scaled is False


@pytest.mark.unit
def test_is_masked_flag():
    da = xr.DataArray(np.ones((2, 2)), attrs={EOV_IS_MASKED: True})
    assert da.cpm.is_masked is True

    da = xr.DataArray(np.ones((2, 2)))
    assert da.cpm.is_masked is False


# ---------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------


@pytest.mark.unit
def test_chunk_with_int_tuple(da_simple):
    new = da_simple.cpm.chunk((2, 4))
    assert new.chunks == ((2, 2, 2, 2, 2), (4, 4, 4, 4, 4))


@pytest.mark.unit
def test_chunk_with_dict(da_simple):
    da2 = da_simple.cpm.chunk({"y": 3, "x": 5})
    assert da2.chunks[0] == (3, 3, 3, 1)  # y dim=10 grouped in chunks of 3
    assert da2.chunks[1] == (5, 5, 5, 5)  # x dim=20 grouped in chunks of 5


# ---------------------------------------------------------------------
# datasize
# ---------------------------------------------------------------------


@pytest.mark.unit
def test_datasize_includes_coords(da_with_coords):
    da = da_with_coords
    expected = da.size * da.dtype.itemsize
    expected += da.coords["y"].size * da.coords["y"].dtype.itemsize
    expected += da.coords["x"].size * da.coords["x"].dtype.itemsize

    assert da.cpm.datasize == expected


@pytest.mark.unit
def test_datasize_no_coords(da_simple):
    da = da_simple
    expected = da.size * da.dtype.itemsize
    assert da.cpm.datasize == expected


# ---------------------------------------------------------------------
# subset
# ---------------------------------------------------------------------


@pytest.mark.unit
def test_subset_basic():
    da = xr.DataArray(np.arange(100).reshape(10, 10), dims=("y", "x"))

    sub = da.cpm.subset((2, 3, 4, 5))  # x=2, y=3, width=4, height=5
    expected = da.isel(y=slice(3, 3 + 5), x=slice(2, 2 + 4))

    np.testing.assert_array_equal(sub.values, expected.values)


@pytest.mark.unit
def test_subset_ignores_when_dims_missing():
    da = xr.DataArray(np.random.random((5, 5)), dims=("t", "z"))

    # Subset should do nothing because x/y dims do not exist
    sub = da.cpm.subset((2, 3, 4, 5))
    assert sub is da


# ---------------------------------------------------------------------
# End of test suite
# ---------------------------------------------------------------------
