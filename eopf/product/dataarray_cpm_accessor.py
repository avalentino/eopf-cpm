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

"""
# ruff: noqa: F401

from __future__ import annotations

import xarray as xr
from xarray import DataArray

from eopf import EOLogging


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
            coords_bytes += coord.size * coord.dtype.itemsize
        return base + coords_bytes
