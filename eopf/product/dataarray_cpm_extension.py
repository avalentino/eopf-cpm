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
import xarray as xr
from numpy.typing import DTypeLike
from xarray import DataArray
from xarray.core.types import ErrorOptionsWithWarn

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
    UNITS,
    XARRAY_FILL_VALUE,
)
from eopf.common.type_utils import Chunk

# ---------------------------------------------------------------------------
# Attribute mapping between "EOVariable" style and xarray style
# ---------------------------------------------------------------------------

# EOVar attrs that are gathered from xarray attrs
XARRAY_TO_EOV_ATTRS = [
    FILL_VALUE,
    ADD_OFFSET,
    SCALE_FACTOR,
    UNITS,
    FLAG_VALUES,
    FLAG_MASKS,
    FLAG_MEANINGS,
    DIMENSIONS,
    STANDARD_NAME,
    LONG_NAME,
    DTYPE,
]

# Conversion from xarray names to eovar names
XARRAY_TO_EOV_NAME_CONVERSION: dict[str, str] = {DIMENSIONS_NAME: DIMENSIONS, XARRAY_FILL_VALUE: FILL_VALUE}

# Conversion from eovar names to xarray names
EOV_TO_XARRAY_NAME_CONVERSION: dict[str, str] = {FILL_VALUE: XARRAY_FILL_VALUE, DIMENSIONS: DIMENSIONS_NAME}


@xr.register_dataarray_accessor("cpm")
class CPMVariableAccessor:
    """
    CPM accessor for xarray.DataArray.

    This replaces the old EOVariable wrapper and provides EO-specific
    helpers directly on a DataArray instance.
    """

    def __init__(self, xda: DataArray) -> None:
        self._da = xda

    # ------------------------------------------------------------------
    # EOVariable-style dim / coords / attrs helpers
    # ------------------------------------------------------------------
    def assign_dims(self, dims: Tuple[Hashable, ...]) -> DataArray:
        """
        Assign new dimension names and store them in DIMENSIONS_NAME attr,
        mimicking EOVariable.assign_dims behaviour.

        Returns a NEW DataArray.
        """
        dims = tuple(dims)
        if len(dims) != self._da.ndim:
            raise ValueError(
                f"Invalid number of dimensions: given {dims} while expected {self._da.ndim}.",
            )

        # rename dims in the DataArray
        rename_map = {old: new for old, new in zip(self._da.dims, dims)}
        out = self._da.rename(rename_map)

        # store EOV-style dimension information in attrs
        out.attrs[DIMENSIONS_NAME] = dims
        return out

    @property
    def dims_from_attrs(self) -> tuple[str, ...]:
        """
        Return dims as stored in DIMENSIONS_NAME attrs, or fall back to xarray dims.
        """
        dims = self._da.attrs.get(DIMENSIONS_NAME, None)
        if dims is None:
            return tuple(str(d) for d in self._da.dims)
        return tuple(str(d) for d in dims)

    @property
    def eov_attrs(self) -> dict[str, Any]:
        """
        Return an EOVariable-like attrs dict, converting xarray-style keys.
        """
        attrs: MutableMapping[str, Any] = dict(self._da.attrs)

        eovar_attrs: dict[str, Any] = {}
        for attr_name, attr_value in attrs.items():
            eovar_name = XARRAY_TO_EOV_NAME_CONVERSION.get(attr_name, attr_name)
            if eovar_name in XARRAY_TO_EOV_ATTRS:
                eovar_attrs[eovar_name] = attr_value

        # coordinates attr from data if any
        if self._da.coords:
            eovar_attrs[COORDINATES] = tuple(self._da.coords)
        else:
            eovar_attrs.pop(COORDINATES, None)

        return eovar_attrs

    def update_attrs_from_eov(self, eov_attrs: Mapping[str, Any]) -> DataArray:
        """
        Given an EOV-style attrs mapping, return a new DataArray with
        appropriate xarray attrs updated (FillValue, dimensions, etc).
        """
        attrs = dict(self._da.attrs)

        for attr_name, attr_value in eov_attrs.items():
            xarray_name = EOV_TO_XARRAY_NAME_CONVERSION.get(attr_name, attr_name)
            attrs[xarray_name] = attr_value

        out = self._da.copy()
        out.attrs = attrs
        return out

    # ------------------------------------------------------------------
    # Scaling / masking flags
    # ------------------------------------------------------------------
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
    # Chunking / dask helpers
    # ------------------------------------------------------------------
    @property
    def chunksizes(self) -> Mapping[Any, tuple[int, ...]] | None:
        return self._da.chunksizes

    @property
    def chunks(self) -> tuple[tuple[int, ...], ...] | None:
        return self._da.chunks

    def chunk(
        self,
        chunks: Optional[Chunk] = None,
        name_prefix: str = "eopf-",
        token: Optional[str] = None,
        lock: bool = False,
    ) -> DataArray:
        """
        EOVariable-style chunk helper.

        If chunks is a dict, we map from dimension names to int.
        If chunks is int/tuple, we pass it directly to xarray.
        Returns a NEW DataArray.
        """
        if chunks is None:
            chunks = {}

        if not isinstance(chunks, dict):
            return self._da.chunk(chunks, name_prefix=name_prefix, token=token, lock=lock)

        chunk_size_by_dim: dict[Hashable, int] = {}
        for dim, _ in self._da.sizes.items():
            dim_str = str(dim)
            if dim_str in chunks:
                chunk_size_by_dim[dim] = chunks[dim_str]

        return self._da.chunk(chunk_size_by_dim, name_prefix=name_prefix, token=token, lock=lock)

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

    # ------------------------------------------------------------------
    # Simple spatial subset helper
    # ------------------------------------------------------------------
    def subset(
        self,
        region: tuple[int, int, int, int],
        x_dim: str = "x",
        y_dim: str = "y",
    ) -> DataArray:
        """
        Simple spatial subset assuming (y, x) or (x, y) dims.

        region = (x, y, width, height)

        If the dims are not present, the original DataArray is returned.
        This is intentionally much simpler than the old EOVariable subset
        logic, because DataTree now handles most product-level logic.
        """
        x, y, width, height = region

        dims = list(self._da.dims)
        if x_dim in dims and y_dim in dims:
            return self._da.isel(
                {y_dim: slice(y, y + height), x_dim: slice(x, x + width)},
            )

        # Fallback: no spatial subset possible → return unchanged
        return self._da

