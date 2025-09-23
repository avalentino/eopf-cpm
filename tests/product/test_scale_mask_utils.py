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
import numpy as np
import pytest
import xarray as xr

from eopf.exceptions.errors import ScalingError
from eopf.product.utils.scale_mask_utils import (
    scale_numpy_array,
    scale_val,
    unscale_val,
)


@pytest.mark.unit
def test_no_scaling_applied():
    """Nothing changes if all scaling arguments are None."""
    arr = xr.DataArray(np.array([1, 2, 3], dtype=np.float32))
    out, scaled = scale_numpy_array(arr, None, None, None)
    assert isinstance(out, xr.DataArray)
    assert np.allclose(out, arr)
    assert scaled is False


@pytest.mark.unit
def test_only_scale_factor():
    arr = xr.DataArray(np.array([1, 2, 3], dtype=np.float32))
    out, scaled = scale_numpy_array(arr, 2.0, None, None)
    assert scaled is True
    assert np.allclose(out, [2, 4, 6])
    assert out.dtype == arr.dtype


@pytest.mark.unit
def test_only_add_offset():
    arr = xr.DataArray(np.array([1, 2, 3], dtype=np.float32))
    out, scaled = scale_numpy_array(arr, None, 5.0, None)
    assert scaled is True
    assert np.allclose(out, [6, 7, 8])
    assert out.dtype == arr.dtype


@pytest.mark.unit
def test_scale_and_offset_with_dtype():
    arr = xr.DataArray(np.array([1, 2], dtype=np.float32))
    out, scaled = scale_numpy_array(arr, 2.0, 3.0, np.int16)
    assert scaled is True
    # (1*2+3, 2*2+3) => (5,7)
    assert np.array_equal(out.values, np.array([5, 7], dtype=np.int16))
    assert out.dtype == np.int16


@pytest.mark.unit
def test_masked_array_scaling():
    """Check that masked elements (NaN) are not scaled or offset."""
    base = np.array([1.0, 2.0, 3.0])
    mask = [False, True, False]
    masked = np.ma.array(base, mask=mask)

    # xarray will convert masked element to NaN
    arr = xr.DataArray(masked)
    out, scaled = scale_numpy_array(arr, 10.0, None, None)
    assert scaled is True

    # Expected: unmasked scaled, masked stays NaN
    expected = np.array([10.0, np.nan, 30.0])

    # Compare with NaN-safe method
    assert np.allclose(out.values, expected, equal_nan=True)
    # Verify mask is still represented as NaN
    assert np.isnan(out.values[1])


@pytest.mark.unit
def test_non_numeric_dtype():
    """Non-numeric data are returned unchanged and unscaled."""
    arr = xr.DataArray(np.array(["a", "b", "c"], dtype=object))
    out, scaled = scale_numpy_array(arr, 2.0, 3.0, None)
    assert scaled is False
    assert np.array_equal(out.values, arr.values)


@pytest.mark.unit
def test_exception_handling(monkeypatch):
    """Any internal exception should be wrapped in ScalingError."""
    arr = xr.DataArray(np.array([1, 2, 3], dtype=np.float32))

    def boom(*args, **kwargs):
        raise ValueError("forced error")

    monkeypatch.setattr(np, "multiply", boom)

    with pytest.raises(ScalingError) as excinfo:
        scale_numpy_array(arr, 2.0, None, None)
    assert "forced error" in str(excinfo.value)


@pytest.mark.unit
def test_scale_val_only_scale_factor():
    assert scale_val(2.0, 3.0, None, None) == 6.0


@pytest.mark.unit
def test_scale_val_only_add_offset():
    assert scale_val(2.0, None, 5.0, None) == 7.0


@pytest.mark.unit
def test_scale_val_scale_and_offset_and_dtype():
    # (2 * 3) + 4 = 10 -> int16
    val = scale_val(2.0, 3.0, 4.0, np.int16)
    assert val == np.int16(10)
    assert isinstance(val, (np.int16,))


@pytest.mark.unit
def test_scale_val_no_change():
    val = 2.0
    assert scale_val(val, None, None, None) == val


@pytest.mark.unit
def test_unscale_val_only_offset():
    # reverse of adding 5 => subtract 5
    assert unscale_val(7.0, None, 5.0, None) == 2.0


@pytest.mark.unit
def test_unscale_val_only_scale_factor():
    # reverse of multiplying by 3 => divide by 3
    assert unscale_val(6.0, 3.0, None, None) == 2.0


@pytest.mark.unit
def test_unscale_val_scale_and_offset_and_dtype():
    # Reverse of (2*3)+4
    val = unscale_val(10.0, 3.0, 4.0, np.int16)
    assert val == np.int16(2)
    assert isinstance(val, (np.int16,))


@pytest.mark.unit
def test_round_trip_scale_unscale():
    """Scaling then unscaling returns the original value within tolerance."""
    original = 5.5
    scaled = scale_val(original, 2.0, 1.0, None)
    unscaled = unscale_val(scaled, 2.0, 1.0, None)
    assert np.isclose(unscaled, original)


@pytest.mark.unit
def test_error_wrapping(monkeypatch):
    """Any internal exception is wrapped in ScalingError."""
    # Patch np.multiply to raise an error to trigger the decorator
    monkeypatch.setattr(np, "multiply", lambda *a, **k: (_ for _ in ()).throw(ValueError("boom")))
    with pytest.raises(ScalingError) as excinfo:
        scale_val(2.0, 3.0, None, None)
    assert "boom" in str(excinfo.value)
