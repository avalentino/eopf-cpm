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
datarray_cpm_extension.py

CPM extension for xarray.DataArray

This is the spiritual successor of EOVariable, but implemented as an
xarray accessor instead of a wrapper class.

Usage:
    import xarray as xr
    import eopf.product.datarray_cpm_extension  # ensure module imported

    da = xr.DataArray(...)
    size_bytes = da.cpm.datasize
    da2 = da.cpm.chunk({"x": 512, "y": 512})
    da_sub = da.cpm.subset((0, 1000, 0, 1000))
"""
# ruff: noqa: F401

from __future__ import annotations

from typing import Any, Hashable, Mapping, MutableMapping, Optional, Tuple

import dask.array as da
import numpy as np
import xarray as xr
from numpy.typing import DTypeLike
from xarray import DataArray
from xarray.core.types import ErrorOptionsWithWarn

from eopf import EOConfiguration, EOLogging
from eopf.common.constants import (
    ADD_OFFSET,
    COORDINATES,
    DIMENSIONS,
    DIMENSIONS_NAME,
    DTYPE,
    EOV_IS_MASKED,
    EOV_IS_SCALED,
    FILL_VALUE,
    FLAG_MASKS,
    FLAG_MEANINGS,
    FLAG_VALUES,
    LONG_NAME,
    SCALE_FACTOR,
    STANDARD_NAME,
    TARGET_DTYPE,
    UNITS,
    XARRAY_FILL_VALUE,
    ZARR_EOV_ATTRS,
)
from eopf.product.utils.scale_mask_utils import scale_dask_array, scale_numpy_array


# ---------------------------------------------------------------------
# Helpers for CPM attrs in a "cpm" namespace
# ---------------------------------------------------------------------
def _get_cpm_attrs(data: DataArray) -> dict[str, Any]:
    cpm = data.attrs.get(ZARR_EOV_ATTRS)
    return cpm if isinstance(cpm, dict) else {}


def _ensure_cpm_attrs(data: DataArray) -> dict[str, Any]:
    """
    Ensure da.attrs["cpm"] exists and is a mutable dict, and return it.
    """
    cpm = _get_cpm_attrs(data)
    cpm = dict(cpm)  # always work on our own copy
    data.attrs[ZARR_EOV_ATTRS] = cpm
    return cpm



@xr.register_dataarray_accessor("cpm")
class CPMVariableAccessor:
    """
    CPM accessor for xarray.DataArray.

    This replaces the old EOVariable wrapper and provides EO-specific
    helpers directly on a DataArray instance.
    """

    def __init__(self, xda: DataArray) -> None:
        self._da = xda
        self._logger = EOLogging().get_logger(__file__)

    # ------------------------------------------------------------------
    # Scaling / masking
    # ------------------------------------------------------------------
    def scale(
        self,
        scale_factor: Optional[np.number[Any]] = None,
        add_offset: Optional[np.number[Any]] = None,
        scale_apply: Optional[bool] = None,
        target_dtype: Optional[np.dtype[Any]] = None,
    ) -> DataArray:
        """
        Scale the data of this DataArray (and relevant coords).

        Behaviour mirrors EOVariable.scale(), but:
        - input DA is not modified
        - returns a new DataArray
        - CPM/EOV attrs live under new.attrs["cpm"]
        """
        # config: apply scaling?
        if scale_apply is None:
            cfg = EOConfiguration()
            scale_apply = cfg.get("product__mask_and_scale")

        if not scale_apply:
            self._logger.debug(f"{self._da.name!r}. Scaling not applied: scale_apply is False")
            return self._da

        # already scaled → no-op
        if self._da.attrs.get(EOV_IS_SCALED, False):
            self._logger.debug(f"{self._da.name!r}. DataArray is already scaled")
            return self._da

        # resolve scale params from attrs + cpm
        add_offset, scale_factor, target_dtype = self._resolve_scale_params(
            add_offset, scale_factor, target_dtype
        )

        # work on deep copy
        new = self._da.copy(deep=True)
        new_cpm = _ensure_cpm_attrs(new)

        # if marked masked -> re-apply mask on the copy before scaling
        if new_cpm.get(EOV_IS_MASKED, False):
            new = new.cpm.mask()
            new_cpm = _ensure_cpm_attrs(new)

        # scale main data
        if isinstance(new.data, np.ndarray):
            new_data, scale_applied = scale_numpy_array(
                new.data,
                scale_factor=scale_factor,
                add_offset=add_offset,
                target_dtype=target_dtype,
            )
            new.data = new_data
        else:
            new_data, scale_applied = scale_dask_array(
                new.data,
                scale_factor=scale_factor,
                add_offset=add_offset,
                target_dtype=target_dtype,
            )
            new.data = new_data

        # update CPM/EOV attrs
        if scale_factor is not None:
            new_cpm[SCALE_FACTOR] = scale_factor
        if add_offset is not None:
            new_cpm[ADD_OFFSET] = add_offset
        if target_dtype is not None:
            new_cpm[TARGET_DTYPE] = np.dtype(target_dtype).str
        new.attrs["cpm"] = new_cpm  # write back

        # remove scale_factor/add_offset from xarray attrs once scaled
        new.attrs.pop(SCALE_FACTOR, None)
        new.attrs.pop(ADD_OFFSET, None)

        # scale coordinates (non-index coords only)
        scale_applied = self._scale_coordinates(new, scale_applied)

        if scale_applied:
            new_cpm[EOV_IS_SCALED] = True
            new.attrs["cpm"] = new_cpm

        return new

    def _resolve_scale_params(
        self,
        add_offset: Optional[np.number[Any]],
        scale_factor: Optional[np.number[Any]],
        target_dtype: Optional[np.dtype[Any]],
    ) -> Tuple[Optional[np.number[Any]], Optional[np.number[Any]], Optional[np.dtype[Any]]]:
        # if scale_factor, add_offset and target_dtype are not provided via parameters
        # retrieve them from the EOV attrs
        if scale_factor is None:
            if SCALE_FACTOR in self._da.attrs:
                scale_factor = self._da.attrs.get(SCALE_FACTOR)
        if add_offset is None:
            if ADD_OFFSET in self._da.attrs:
                add_offset = self._da.attrs.get(ADD_OFFSET)
        if target_dtype is None:
            if TARGET_DTYPE in self._da.attrs:
                target_dtype = np.dtype(self._da.attrs[TARGET_DTYPE])
            elif scale_factor is not None:
                target_dtype = np.dtype(type(scale_factor))
        return add_offset, scale_factor, target_dtype

    def _scale_coordinates(self, da: DataArray, scale_applied: bool) -> Tuple[DataArray,bool]:
        """
        Scale non-index coordinates safely, using xarray.assign_coords.
        Returns a NEW DataArray with updated coordinates.
        """
        new = da

        for coord_name in da.coords:
            if coord_name not in da.coords.indexes.dims:
                coord = da.coords[coord_name]

                scale_factor = coord.attrs.get(SCALE_FACTOR)
                add_offset = coord.attrs.get(ADD_OFFSET)

                if scale_factor is None and add_offset is None:
                    continue

                # determine dtype
                if TARGET_DTYPE in coord.attrs:
                    target_dtype = np.dtype(coord.attrs[TARGET_DTYPE])
                elif scale_factor is not None:
                    target_dtype = np.dtype(type(scale_factor))
                else:
                    target_dtype = None

                # apply scaling (numpy or dask)
                new_coord_data, coord_scaled = scale_dask_array(
                    coord.data,
                    scale_factor=scale_factor,
                    add_offset=add_offset,
                    target_dtype=target_dtype,
                )

                # update attrs
                new_attrs = dict(coord.attrs)
                if target_dtype is not None:
                    new_attrs[TARGET_DTYPE] = np.dtype(target_dtype).str
                if coord_scaled:
                    new_attrs[EOV_IS_SCALED] = True

                # update coordinate safely
                new = new.assign_coords({coord_name: (coord.dims, new_coord_data, new_attrs)})

                if coord_scaled:
                    scale_applied = True

        return new, scale_applied

    @property
    def is_scaled(self) -> bool:
        """
        EOV-style: True if EOV_IS_SCALED is True in attrs.
        """
        return bool(self._da.attrs.get(EOV_IS_SCALED, False))

    @property
    def is_masked(self) -> bool:
        """
        EOV-style: True if EOV_IS_MASKED is True in attrs.
        """
        return bool(self._da.attrs.get(EOV_IS_MASKED, False))

    # ------------------------------------------------------------------
    # Datasize
    # ------------------------------------------------------------------
    @property
    def datasize(self) -> int:
        """
        Compute the data size in bytes for this variable including coords.
        """
        base = self._da.size * self._da.dtype.itemsize
        coords_bytes = 0
        for coord in self._da.coords.values():
            try:
                coords_bytes += coord.size * coord.dtype.itemsize
            except Exception:
                # Non-numeric coords or object dtype; ignore for size
                pass
        return base + coords_bytes



