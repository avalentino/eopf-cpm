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

from eopf.common.file_utils import (
    s3_zarr_to_obstore,
)
from eopf.common.xarray_utils import get_xarray_zarr_read_kwargs
from eopf.logging import obfuscate_passwords
from eopf.store.abstract import EOReader
from eopf.store.constants import ZARR_EXTENSIONS
from eopf.store.reader_registry import EOReaderRegistry


@EOReaderRegistry.register("cpm_zarr")
class EODataTreeZarrReader(EOReader):
    """
    Custom zarr reader
    """

    EXTENSIONS = ZARR_EXTENSIONS

    def open_datatree(
        self,
        filename_or_obj: str | Path | Any,
        *,
        name: str | None = None,
        use_obstore: bool = True,
        **kwargs: Any,
    ) -> DataTree:
        logger = logging.getLogger("eopf.store.zarr_reader")

        logger.info(f"Opening {filename_or_obj}")
        used_read_kwargs: dict[str, Any] = get_xarray_zarr_read_kwargs(
            filename_or_obj=filename_or_obj,
            **kwargs,
        )

        source = filename_or_obj

        if use_obstore:
            source = s3_zarr_to_obstore(
                filename_or_obj,
                storage_options=used_read_kwargs.get("storage_options"),
                read_only=True,
            )
            if source is not filename_or_obj:
                used_read_kwargs = dict(used_read_kwargs)
                used_read_kwargs.pop("storage_options", None)

        logger.info("used_read_kwargs")
        logger.info("%s", obfuscate_passwords(repr(used_read_kwargs)))

        dtree = xr.open_datatree(filename_or_obj=source, **used_read_kwargs)
        dtree.name = name
        return dtree
