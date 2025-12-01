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
"""
datatree_cpm_utils.py

mixins for eovariables

"""
# scale_mask_utils_refactored.py
from __future__ import annotations

from typing import Optional, Tuple, Any

import numpy as np
import xarray as xr

from eopf.common.constants import (
    SCALE_FACTOR,
    ADD_OFFSET,
    TARGET_DTYPE,
    EOV_IS_SCALED,
    EOV_IS_MASKED,
    FILL_VALUE,
    XARRAY_FILL_VALUE,
    VALID_MIN,
    VALID_MAX,
    DTYPE,
)
from eopf.product.utils.scale_mask_utils import (
    scale_numpy_array,
    scale_dask_array,
    unscale_array,
    mask_array,
)


# ============================================================
#                      PARAMS RESOLUTION HELPERS
# ============================================================


def resolve_scale_params(
    da: xr.DataArray,
    attrs: dict[str, Any],
    scale_factor: Optional[np.number],
    add_offset: Optional[np.number],
    target_dtype: Optional[np.dtype],
) -> Tuple[Optional[np.number], Optional[np.number], Optional[np.dtype]]:
    """Return resolved scale parameters."""
    if scale_factor is None:
        scale_factor = da.attrs.get(SCALE_FACTOR, attrs.get(SCALE_FACTOR))
    if add_offset is None:
        add_offset = da.attrs.get(ADD_OFFSET, attrs.get(ADD_OFFSET))
    if target_dtype is None:
        if TARGET_DTYPE in attrs:
            target_dtype = np.dtype(attrs[TARGET_DTYPE])
        elif scale_factor is not None:
            target_dtype = np.dtype(type(scale_factor))
    return add_offset, scale_factor, target_dtype


def resolve_unscale_params(
    da: xr.DataArray,
    attrs: dict[str, Any],
    scale_factor: Optional[np.number],
    add_offset: Optional[np.number],
    target_dtype: Optional[np.dtype],
) -> Tuple[Optional[np.number[Any]], Optional[np.number[Any]], np.dtype[Any], Any]:
    """Return resolved unscale parameters."""
    scale_factor = scale_factor or attrs.get(SCALE_FACTOR)
    add_offset = add_offset or attrs.get(ADD_OFFSET)

    if target_dtype is None:
        target_dtype = attrs.get(DTYPE, da.dtype)

    fill_value = attrs.get(FILL_VALUE) or da.attrs.get(XARRAY_FILL_VALUE) or None

    return scale_factor, add_offset, target_dtype, fill_value


def resolve_mask_params(
    da: xr.DataArray,
    attrs: dict[str, Any],
    valid_min: Optional[np.number],
    valid_max: Optional[np.number],
    fill_value: Optional[np.number],
) -> Tuple[Optional[np.number], Optional[np.number], Optional[np.number]]:
    """Resolve masking parameters."""
    if fill_value is None:
        fill_value = attrs.get(FILL_VALUE) or da.attrs.get(XARRAY_FILL_VALUE)

    if valid_min is None:
        valid_min = attrs.get(VALID_MIN)
    if valid_max is None:
        valid_max = attrs.get(VALID_MAX)

    if valid_min is not None and np.isnan(valid_min):
        valid_min = None
    if valid_max is not None and np.isnan(valid_max):
        valid_max = None

    return valid_min, valid_max, fill_value


# ============================================================
#                          SCALING
# ============================================================


def scale_dataarray(
    da: xr.DataArray,
    attrs: dict[str, Any],
    scale_factor: Optional[np.number],
    add_offset: Optional[np.number],
    target_dtype: Optional[np.dtype],
) -> xr.DataArray:
    """Return a new scaled DataArray and updated metadata."""
    # resolve params
    add_offset, scale_factor, target_dtype = resolve_scale_params(
        da, attrs, scale_factor, add_offset, target_dtype
    )

    # NOTE: IMPORTANT — *pure* : do NOT modify input arrays
    if isinstance(da.data, np.ndarray):
        data_scaled, _ = scale_numpy_array(
            da.data,
            scale_factor=scale_factor,
            add_offset=add_offset,
            target_dtype=target_dtype,
        )
    else:
        data_scaled, _ = scale_dask_array(
            da.data,
            scale_factor=scale_factor,
            add_offset=add_offset,
            target_dtype=target_dtype,
        )

    out = da.copy(deep=False)
    out.data = data_scaled

    # metadata
    if scale_factor is not None:
        attrs[SCALE_FACTOR] = scale_factor
    if add_offset is not None:
        attrs[ADD_OFFSET] = add_offset
    if target_dtype is not None:
        attrs[TARGET_DTYPE] = np.dtype(target_dtype).str

    # mark DataArray as scaled
    out.attrs.pop(SCALE_FACTOR, None)
    out.attrs.pop(ADD_OFFSET, None)
    attrs[EOV_IS_SCALED] = True

    # coordinates
    out = scale_coordinates(out)

    return out


def scale_coordinates(da: xr.DataArray) -> xr.DataArray:
    """Return a new DataArray with scaled coordinates."""
    for cname in da.coords:
        if cname not in da.coords.indexes.dims:
            coord = da.coords[cname]
            sf = coord.attrs.get(SCALE_FACTOR)
            ao = coord.attrs.get(ADD_OFFSET)

            if sf is None and ao is None:
                continue

            target_dtype = coord.attrs.get(TARGET_DTYPE) or np.dtype(type(sf))

            data_scaled, applied = scale_dask_array(
                coord.data,
                scale_factor=sf,
                add_offset=ao,
                target_dtype=target_dtype,
            )

            if applied:
                new_coord = coord.copy(deep=False)
                new_coord.data = data_scaled
                new_coord.attrs[EOV_IS_SCALED] = True
                da = da.assign_coords({cname: new_coord})

    return da


# ============================================================
#                      UNSCALING
# ============================================================


def unscale_dataarray(
    da: xr.DataArray,
    attrs: dict[str, Any],
    scale_factor: Optional[np.number],
    add_offset: Optional[np.number],
    target_dtype: Optional[np.dtype],
) -> xr.DataArray:
    """Return a new unscaled DataArray."""

    scale_factor, add_offset, target_dtype, fill_value = resolve_unscale_params(
        da, attrs, scale_factor, add_offset, target_dtype
    )

    data_unscaled, _ = unscale_array(
        da.data,
        scale_factor=scale_factor,
        add_offset=add_offset,
        target_dtype=target_dtype,
        fill_value=fill_value,
    )

    out = da.copy(deep=False)
    out.data = data_unscaled

    # restore scale metadata so re-scaling is possible later
    out.attrs[SCALE_FACTOR] = scale_factor
    out.attrs[ADD_OFFSET] = add_offset

    # unscale coords
    out = unscale_coords(out)

    # update attrs
    attrs.pop(EOV_IS_SCALED, None)

    return out


def unscale_coords(da: xr.DataArray) -> xr.DataArray:
    """Return a new DataArray with unscaled coordinates."""
    for cname in da.coords:
        if cname not in da.coords.indexes.dims:
            coord = da.coords[cname]
            sf = coord.attrs.get(SCALE_FACTOR)
            ao = coord.attrs.get(ADD_OFFSET)
            target_dtype = coord.attrs.get(DTYPE, coord.data.dtype)
            fill_value = coord.attrs.get(FILL_VALUE)

            new_data, applied = unscale_array(
                coord.data,
                scale_factor=sf,
                add_offset=ao,
                target_dtype=target_dtype,
                fill_value=fill_value,
            )

            if applied:
                new_coord = coord.copy(deep=False)
                new_coord.data = new_data
                new_coord.attrs.pop(EOV_IS_SCALED, None)
                da = da.assign_coords({cname: new_coord})

    return da


# ============================================================
#                           MASKING
# ============================================================


def mask_dataarray(
    da: xr.DataArray,
    attrs: dict[str, Any],
    valid_min: Optional[np.number],
    valid_max: Optional[np.number],
    fill_value: Optional[np.number],
) -> xr.DataArray:
    """Return a masked DataArray (new object)."""
    valid_min, valid_max, fill_value = resolve_mask_params(
        da, attrs, valid_min, valid_max, fill_value
    )

    data_masked, applied = mask_array(
        da.data,
        valid_min=valid_min,
        valid_max=valid_max,
        fill_value=fill_value,
    )

    out = da.copy(deep=False)
    out.data = data_masked

    # metadata
    if applied:
        attrs[EOV_IS_MASKED] = True
        attrs[FILL_VALUE] = fill_value

    out.attrs[XARRAY_FILL_VALUE] = fill_value

    # coordinates
    out = mask_coords(out)

    return out


def mask_coords(da: xr.DataArray) -> xr.DataArray:
    """Mask coordinates."""
    for cname in da.coords:
        if cname not in da.coords.indexes.dims:
            coord = da.coords[cname]
            valid_min = coord.attrs.get(VALID_MIN)
            valid_max = coord.attrs.get(VALID_MAX)
            fill_value = coord.attrs.get(FILL_VALUE)

            data_masked, applied = mask_array(
                coord.data,
                valid_min=valid_min,
                valid_max=valid_max,
                fill_value=fill_value,
            )

            if applied:
                new_coord = coord.copy(deep=False)
                new_coord.data = data_masked
                new_coord.attrs[EOV_IS_MASKED] = True
                if fill_value is None:
                    fill_value = np.ma.default_fill_value(new_coord.data)
                new_coord.attrs[FILL_VALUE] = fill_value
                new_coord.attrs[XARRAY_FILL_VALUE] = fill_value
                da = da.assign_coords({cname: new_coord})

    return da
