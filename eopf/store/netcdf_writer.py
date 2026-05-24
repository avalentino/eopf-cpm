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
        **kwargs: Any,
    ) -> Any:
        """

        Parameters
        ----------
        dtree
        filename_or_obj

        kwargs

        Returns
        -------

        """

        logger = logging.getLogger("eopf.store.netcdf_writer")

        logger.info(f"Writing {filename_or_obj} with params : {kwargs}")

        res = sanitize_datatree_attrs_for_netcdf(dtree).to_netcdf(filename_or_obj, **kwargs)
        return res
