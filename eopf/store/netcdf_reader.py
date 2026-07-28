#
# Copyright 2026 CS - SOPRA STERIA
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
xarray_zarr_reader.py


"""

import logging
from pathlib import Path
from typing import Any

import xarray as xr
from xarray import DataTree

from eopf.common.xarray_utils import restore_datatree_attrs_from_netcdf
from eopf.store.abstract import EOReader
from eopf.store.constants import NETCDF_EXTENSIONS
from eopf.store.reader_registry import EOReaderRegistry


@EOReaderRegistry.register("cpm_netcdf")
class EODataTreeNetCdfReader(EOReader):
    """
    Netcdf Datatree reader

    Unflatten in a best effort sttrategy the stac/other_metadata attrs

    """

    EXTENSIONS = NETCDF_EXTENSIONS

    def open_datatree(
        self,
        filename_or_obj: str | Path | Any,
        *,
        name: str | None = None,
        **kwargs: Any,
    ) -> DataTree:
        logger = logging.getLogger("eopf.store.netcdf_reader")

        logger.info(f"Opening {filename_or_obj}")
        dtree = xr.open_datatree(filename_or_obj=filename_or_obj, **kwargs)
        dtree = restore_datatree_attrs_from_netcdf(
            dtree,
        )
        dtree.name = name
        return dtree
