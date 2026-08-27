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
datatree_store.py

EODataTreeStore implementation

"""

import logging
from pathlib import Path
from typing import Any

from xarray import DataTree

from eopf.common.xarray_utils import sanitize_datatree_attrs_for_netcdf
from eopf.store.abstract import EOWriter
from eopf.store.constants import NETCDF_EXTENSIONS
from eopf.store.writer_registry import EOWriterRegistry


@EOWriterRegistry.register("cpm_netcdf")
class EODataTreeNetCdfWriter(EOWriter):
    """
    Xarray datatree to_netcdf wrapper to provide default parameters value and format datatree
    """

    SUPPORTS_ASYNC_WRITE = True
    EXTENSIONS = NETCDF_EXTENSIONS
    DEFAULT_EXTENSION = ".nc"
    ALLOWED_MODE = (
        "w",
        "w-",
        "r+",
        "a",
    )

    def write(
        self,
        dtree: DataTree,
        filename_or_obj: str | Path | Any,
        *,
        backend_engine: str | None = None,
        **kwargs: Any,
    ) -> Any:
        """

        Parameters
        ----------
        dtree
        filename_or_obj
        backend_engine
            Optional xarray NetCDF backend engine forwarded as
            ``DataTree.to_netcdf(engine=...)``.

        kwargs

        Returns
        -------
        Any
            Result returned by xarray ``DataTree.to_netcdf``. For normal
            path-based synchronous writes this is backend-specific and should
            not be treated as the output path. With ``compute=False``, xarray
            may return a Dask delayed write object.
        """

        logger = logging.getLogger("eopf.store.netcdf_writer")
        if backend_engine is not None:
            kwargs["engine"] = backend_engine

        logger.info(f"Writing {filename_or_obj} with params : {kwargs}")

        res = sanitize_datatree_attrs_for_netcdf(dtree).to_netcdf(filename_or_obj, **kwargs)
        return res
