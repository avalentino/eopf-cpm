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

zarr.py

Zarr accessor

mostly used in kerchunk for netcdf parsing

"""

import pathlib
from typing import TYPE_CHECKING, Any, Optional

import netCDF4 as nc
import zarr
from dask import array as da
from distributed import Future
from xarray import DataArray

from eopf.accessor.abstract import EOReadOnlyAccessor
from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.common.functions_utils import not_none
from eopf.common.type_utils import zarr_v3
from eopf.common.types import Chunk
from eopf.dask_utils.dask_helpers import ImmediateFuture
from eopf.logging.log import EOLogging

ZARR_FORMAT = 2

if TYPE_CHECKING:
    from eopf.common.types import ZarrStoreLike


class EOZarrAccessor(EOReadOnlyAccessor):
    """
    Accessor representation to access to a Zarr file on the given URL.

    Url can be used to access to S3 and/or zip files.
    ReadOnly, if you want to write zarr use direclty xarray or write_datatree

    .. warning::
        zip file on S3 is not available in writing mode.

    Parameters
    ----------
    url: str | anypath
        path url to the zarr

    Attributes
    ----------
    url: str
        url to the zarr

    Examples
    --------
    >>> storage_options = {}
    >>> zarr_store = EOZarrAccessor(AnyPath("zip::s3://eopf_store/S3A_OL_1_EFR___LN1_O_NT_002.zarr",**storage_options))

    Notes
    -----
    Non local URL should be passed as an AnyPath ( see eopf.common.path_utils)

    See Also
    -------
    zarr.storage
    """

    sep = "/"
    default_alg = "zstd"
    default_comp = 3
    default_shuffle = 2

    # docstr-coverage: inherited
    def __init__(self, url: "str | AnyPath | ZarrStoreLike", *args: Any, **kwargs: Any) -> None:
        # recover the original url to be used with netCDF store if needed
        self._original_url = url
        self._scale_apply = True
        self._mask_apply = True
        self._root: Optional[Any] = None
        self._zstore: Optional["ZarrStoreLike"] = None
        self._logger = EOLogging().get_logger("eopf.accessor.zarr")
        self._delayed_writing: bool = True
        self._futures_list: list[Future[Any] | ImmediateFuture] = []
        self._open_kwargs: dict[str, Any] = {}

        if isinstance(url, (str, AnyPath)):
            super().__init__(url, *args, **kwargs)
            self._zstore = self.url.to_zarr_store()
        else:
            self._zstore = url
            super().__init__("", *args, **kwargs)

    def open(
        self,
        mode: OpeningMode = "r",
        chunk_sizes: Optional[Chunk] = None,
        *,
        consolidated: bool = True,
        delayed_writing: bool = True,
        open_kwargs: Optional[dict[str, Any]] = None,
        dask_kwargs: Optional[dict[str, Any]] = None,
        scale_apply: bool = True,
        mask_apply: bool = True,
        **kwargs: Any,
    ) -> "EOZarrAccessor":
        """Open the file in the given mode

        library specifics parameters :
            - compressor : numcodecs compressor. ex : Blosc(cname="zstd", clevel=3, shuffle=Blosc.BITSHUFFLE)

        Parameters
        ----------
        mask_apply
            Apply or not the mask
        chunk_sizes
        mode: OpeningMode
            mode to open the store
        consolidated: bool
            in reading mode, indicate if consolidate metadata file should be use or not
        delayed_writing: bool
            writing should be made when closing or when setting an item
        open_kwargs: dict
            kwargs for zarr library
        dask_kwargs: dict
            kwargs for dask
        mask apply: bool
           toggle masking of read data.
        scale_apply: bool
           toggle scaling of read data.
        **kwargs: Any
            extra kwargs of open on library used.
        """
        super().open(mode, chunk_sizes)
        # dask can take specific kwargs (and probably zarr too).

        # set zarr kwargs
        if open_kwargs is None:
            self._open_kwargs = {}
        else:
            self._open_kwargs = dict(open_kwargs)

        is_kerchunk = getattr(self._zstore, "protocol", None) == "reference"
        # get default zarr format
        if zarr_v3():
            if not is_kerchunk:
                self._open_kwargs.setdefault("zarr_format", ZARR_FORMAT)
            else:
                self._open_kwargs["zarr_format"] = 2

        self._mask_apply = mask_apply
        self._scale_apply = scale_apply
        self._chunk_sizes = chunk_sizes

        # test if file exists, reference is a special case with kerchunk
        if self._mode == "r" and not self.url.protocol == "reference":
            if not self.url.exists():
                raise FileNotFoundError(f"File {self.url} not found")

        # ---------------------------
        # Open root
        # ---------------------------
        if is_kerchunk:
            # Kerchunk only supports Zarr v2
            self._root = zarr.open_consolidated(store=self._zstore, mode="r", **self._open_kwargs)
        elif self._mode == "r" and consolidated:
            self._root = zarr.open_consolidated(store=self._zstore, mode=self._mode)
        else:
            self._root = zarr.open(store=self._zstore, mode=self._mode, **self._open_kwargs)

        return self

    # docstr-coverage: inherited
    def close(self) -> None:
        self.check_is_opened()

        super().close()
        self._root = None

    def get_data(self, key: str, **kwargs: Any) -> "DataArray":
        """
        Get the zarr data at key
        Parameters
        ----------
        key

        Returns
        -------
        Group or variable depending on the zarr

        """

        self.check_is_opened()
        root = not_none(self._root)

        try:
            obj = root[key]
        except KeyError as err:
            # Some variables can be empty/non-readable by zarr in some products.
            ds = nc.Dataset(self._original_url.parent.path, "r")  # type: ignore
            try:
                if key in ds.variables:
                    return DataArray(data=ds[key][:])
            finally:
                ds.close()
            raise err

        if isinstance(obj, zarr.Group):
            return DataArray(attrs=obj.attrs)

        # Use dask to read lazily / in parallel (kerchunk-friendly)
        var_data = da.from_zarr(obj)
        return DataArray(data=var_data, attrs=obj.attrs)

    # docstr-coverage: inherited
    @staticmethod
    def guess_can_read(file_path: str) -> bool:
        return pathlib.Path(file_path).suffix in [".zarr", ".zip", ""]
