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
xarray_zarr_reader.py


"""

from pathlib import Path
from typing import Any

import xarray as xr
from xarray import DataTree

from eopf.common.xarray_utils import get_xarray_zarr_read_kwargs
from eopf.logging.log import EOLogging
from eopf.store.abstract import EOReader
from eopf.store.reader_registry import EOReaderRegistry


@EOReaderRegistry.register("cpm_zarr")
class EODataTreeZarrReader(EOReader):
    """ """

    EXTENSIONS = (".zarr", ".zarr.zip")

    def open_datatree(
        self,
        filename_or_obj: str | Path | Any,
        *,
        name: str | None = None,
        **kwargs: Any,
    ) -> DataTree:
        logger = EOLogging().get_logger("eopf.store.xarray_zarr_reader")
        used_read_kwargs: dict[str, Any] = get_xarray_zarr_read_kwargs(filename_or_obj=filename_or_obj, **kwargs)

        logger.info("used_read_kwargs")
        logger.info(used_read_kwargs)

        dtree = xr.open_datatree(filename_or_obj=filename_or_obj, **used_read_kwargs)
        dtree.name = name
        return dtree
