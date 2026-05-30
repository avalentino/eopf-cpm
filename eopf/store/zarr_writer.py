#
# Copyright (C) 2026 CS Group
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
datatree_store.py

EODataTreeStore implementation

"""

import logging
from collections.abc import Hashable, Mapping
from pathlib import Path
from typing import Any

from xarray import DataTree
from zarr.errors import ContainsGroupError

from eopf.common.type_utils import installed_zarr_format
from eopf.common.types import ZarrFormat, ensure_zarr_format
from eopf.common.xarray_utils import (
    ZARR_XARRAY_ALLOWED_MODES,
    get_xarray_zarr_write_kwargs,
)
from eopf.common.yaml_codecs import BloscSpec, replace_blosc_codec
from eopf.config.config import EOConfiguration
from eopf.exceptions.errors import EOStoreProductAlreadyExistsError
from eopf.store.abstract import EOWriter
from eopf.store.constants import ZARR_EXTENSIONS
from eopf.store.writer_registry import EOWriterRegistry


@EOWriterRegistry.register("cpm_zarr")
class EODataTreeZarrWriter(EOWriter):
    """
    Xarray datatree to_zarr wrapper to provide default parameters value
    """

    EXTENSIONS = ZARR_EXTENSIONS
    DEFAULT_EXTENSION = ".zarr"
    ALLOWED_MODE = ZARR_XARRAY_ALLOWED_MODES

    def write(
        self,
        dtree: DataTree,
        filename_or_obj: str | Path | Any,
        zarr_format: ZarrFormat | None = None,
        encoding: Mapping[Hashable, Any] | None = None,
        default_codec: BloscSpec | Any = None,
        **kwargs: Any,
    ) -> Any:
        """

        Parameters
        ----------
        dtree
        filename_or_obj
        zarr_format
        encoding
        default_codec
        kwargs

        Returns
        -------
        Any
            Result returned by xarray ``DataTree.to_zarr``. For synchronous
            writes this is backend-specific. With ``compute=False``, xarray may
            return a Dask delayed write object.
        """

        logger = logging.getLogger("eopf.store.xarray_zarr_writer")
        zarr_format_raw = (
            (
                int(EOConfiguration().zarr__format)
                if EOConfiguration().has_value("zarr__format")
                else installed_zarr_format()
            )
            if zarr_format is None
            else zarr_format
        )

        zarr_format = ensure_zarr_format(zarr_format_raw)
        # Replace any BloscDesc with actual blosc codec
        encoding = replace_blosc_codec(encoding, zarr_format=zarr_format) if encoding is not None else encoding
        default_codec = (
            replace_blosc_codec(default_codec, zarr_format=zarr_format) if default_codec is not None else default_codec
        )
        # Set default
        used_write_kwargs = get_xarray_zarr_write_kwargs(
            filename_or_obj=filename_or_obj,
            value=dtree,
            zarr_format=zarr_format,
            encoding=encoding,
            default_codec=default_codec,
            **kwargs,
        )
        logger.debug(f"Writing {filename_or_obj} with params : {used_write_kwargs}")

        try:
            res = dtree.to_zarr(store=filename_or_obj, **used_write_kwargs)
            return res

        except ContainsGroupError as e:
            raise EOStoreProductAlreadyExistsError(f"Product already exists in {filename_or_obj}") from e
