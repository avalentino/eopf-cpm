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
    EOV_IS_SCALED,
    EOV_IS_MASKED,
)


# -----------------------------------------------------------
# Helpers
# -----------------------------------------------------------


def make_da(shape=(20, 20), chunks=(4, 4), attrs=None):
    arr = da.random.random(shape, chunks=chunks)
    da_xr = xr.DataArray(arr, dims=("dim_0", "dim_1"))
    if attrs:
        da_xr.attrs.update(attrs)
    return da_xr


# ===========================================================
# 1. SUBSETTING BEHAVIOUR (EOVariable.subset)
# ===========================================================


@pytest.mark.unit
@pytest.mark.parametrize(
    "region",
    [
        (0, 0, 10, 10),
        (3, 3, 10, 17),
        (1, 5, 8, 12),
    ],
)
def test_subset_equivalent(region):
    da = make_da()

    x0, y0, w, h = region
    subset = da.cpm.subset(region)

    expected = da[x0 : x0 + w, y0 : y0 + h]

    assert isinstance(subset, xr.DataArray)
    np.testing.assert_allclose(subset.compute(), expected.compute())


# ===========================================================
# 2. DATA SIZE (EOVariable.datasize)
# ===========================================================


@pytest.mark.unit
def test_datasize_equivalent():
    da = make_da((10, 22))
    expected = 10 * 22 * da.dtype.itemsize
    assert da.cpm.datasize == expected


# ===========================================================
# 3. CHUNK REPORTING (EOVariable.chunks, chunksizes)
# ===========================================================


@pytest.mark.unit
def test_chunk_introspection():
    da = make_da((20, 20), chunks=(3, 3))

    assert da.cpm.chunks[0] == (3, 3, 3, 3, 3, 3, 2)
    assert da.cpm.chunksizes["dim_0"] == (3, 3, 3, 3, 3, 3, 2)


@pytest.mark.unit
def test_rechunking_equivalent():
    da = make_da((20, 20), chunks=(3, 3))

    da2 = da.cpm.chunk((1, 1))
    assert da2.cpm.chunks[0] == (1,) * 20
    assert da2.cpm.chunks[1] == (1,) * 20


# ===========================================================
# 4. SCALE / UNSCALE BEHAVIOURS (EOVariable.scale / unscale)
# ===========================================================


@pytest.fixture
def scaled_masked():
    da = make_da(
        (20, 20),
        chunks=(3, 3),
        attrs={
            "valid_min": 0.1,
            "valid_max": 0.8,
            "scale_factor": 0.5,
        },
    )

    return da.cpm.mask(valid_min=0.1, valid_max=0.8).cpm.scale(scale_factor=0.5)


@pytest.mark.unit
def test_scale_unscale_equivalent(scaled_masked):
    assert scaled_masked.attrs[EOV_IS_SCALED]
    assert scaled_masked.attrs[EOV_IS_MASKED]

    original = scaled_masked.data.compute()

    unscaled = scaled_masked.cpm.unscale()

    assert EOV_IS_SCALED not in unscaled.attrs

    rescaled = unscaled.cpm.scale()
    np.testing.assert_allclose(original, rescaled.data.compute(), rtol=1e-2)


# ===========================================================
# 5. COORDINATE SCALING (EOVariable.scale w/ coords)
# ===========================================================


@pytest.mark.unit
def test_scale_coordinates_unscaled_to_scaled():
    arr = da.ones((10, 10), chunks=(10, 10))
    rows = da.arange(10, chunks=(10,))
    cols = da.arange(10, chunks=(10,))

    da_xr = xr.DataArray(
        arr,
        dims=("rows", "cols"),
        coords={"rows": rows, "cols": cols},
        attrs={"scale_factor": 0.1},
    )

    longvals = da.linspace(-180e6, 180e6, 10, chunks=(10,))
    lon_2d = da.meshgrid(rows, longvals)[1]

    da_xr = da_xr.assign_coords(longitude=(("rows", "cols"), lon_2d))
    da_xr.coords["longitude"].attrs.update(
        {
            "scale_factor": 1e-6,
            "add_offset": 2.0,
            "valid_min": -180e6,
            "valid_max": 180e6,
        }
    )

    before = lon_2d.compute()
    scaled = da_xr.cpm.scale(scale_apply=True)
    after = scaled.coords["longitude"].compute()

    np.testing.assert_allclose(after, before * 1e-6 + 2.0)


# ===========================================================
# 6. COORDINATE SCALING WHEN ALREADY SCALED
# ===========================================================


@pytest.mark.unit
@pytest.mark.parametrize("scale_apply", [True, False])
def test_scale_coordinates_do_not_rescale_when_marked_scaled(scale_apply):
    rows = da.arange(10, chunks=(10,))
    longvals = da.linspace(-180e6, 180e6, 10, chunks=(10,))
    scaled_coord = da.meshgrid(rows, longvals)[1] * 1e-6 + 2.0

    da_xr = xr.DataArray(
        da.ones((10, 10)),
        dims=("rows", "cols"),
    ).assign_coords(longitude=(("rows", "cols"), scaled_coord))

    da_xr.coords["longitude"].attrs.update({"scale_factor": 1e-6, "add_offset": 2.0})
    da_xr.attrs[EOV_IS_SCALED] = True

    before = scaled_coord.compute()
    out = da_xr.cpm.scale(scale_apply=scale_apply)

    after = out.coords["longitude"].compute()
    np.testing.assert_allclose(after, before)


# ===========================================================
# 7. COORDINATE UNSCALE
# ===========================================================


@pytest.mark.unit
def test_unscale_coordinates():
    rows = da.arange(10, chunks=(10,))
    longvals = da.linspace(-180e6, 180e6, 10, chunks=(10,))

    original = da.meshgrid(rows, longvals)[1]
    scaled = original * 1e-6 + 2.0

    da_xr = xr.DataArray(da.ones((10, 10))).assign_coords(
        longitude=(("dim_0", "dim_1"), scaled)
    )

    da_xr.coords["longitude"].attrs.update({"scale_factor": 1e-6, "add_offset": 2.0})
    da_xr.attrs[EOV_IS_SCALED] = True

    out = da_xr.cpm.unscale(scale_apply=True)

    np.testing.assert_allclose(out.coords["longitude"].compute(), original.compute())


# ===========================================================
# 8. COORDINATE MASKING
# ===========================================================


@pytest.mark.unit
def test_mask_coordinates():
    rows = da.arange(10, chunks=(10,))
    longvals = da.linspace(-180000001, 180000001, 10, chunks=(10,))
    lon_2d = da.meshgrid(rows, longvals)[1]

    da_xr = xr.DataArray(
        da.ones((10, 10)),
        dims=("rows", "cols"),
        coords={"rows": rows, "cols": longvals},
        attrs={"fill_value": 65535},
    ).assign_coords(longitude=(("rows", "cols"), lon_2d))

    da_xr.coords["longitude"].attrs.update(
        {
            "valid_min": -180e6,
            "valid_max": 180e6,
            "fill_value": -2147483648,
        }
    )

    masked = da_xr.cpm.mask(mask_apply=True)
    arr = masked.coords["longitude"].compute()

    assert np.isnan(arr[0]).all()
    assert np.isnan(arr[-1]).all()
