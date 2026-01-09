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
from typing import Any, Iterator, MutableMapping, Optional, TYPE_CHECKING

import netCDF4 as nc
import zarr
from dask import array as da
from distributed import Future
from xarray import DataArray

from eopf import EOLogging
from eopf.accessor.abstract import EOAccessor
from eopf.common.constants import OpeningMode
from eopf.common.dtree_utils import is_attrs_only
from eopf.common.file_utils import AnyPath
from eopf.common.functions_utils import not_none
from eopf.common.type_utils import convert_to_native_python_type, get_blosc_codec, zarr_v3
from eopf.common.types import Chunk, ZarrFormat
from eopf.dask_utils import dask_helpers
from eopf.dask_utils.dask_helpers import FutureLike
from eopf.exceptions import AccessorNotOpenError

ZARR_FORMAT = 2

if TYPE_CHECKING:
    from eopf.common.types import ZarrStoreLike


class EOZarrAccessor(EOAccessor):
    """
    Accessor representation to access to a Zarr file on the given URL.

    Url can be used to access to S3 and/or zip files.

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
        self._futures_list: list[Future[Any] | FutureLike] = []
        self._open_kwargs: dict[str, Any] = {}
        self._xarray_kwargs: dict[str, Any] = {}
        self._waiting_attrs: dict[str, Any] = {}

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

        # set dask kwargs
        self._xarray_kwargs = self._set_xarray_kwargs(**kwargs)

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

        self._delayed_writing = delayed_writing
        # ~ self._zarr_kwargs.update(**kwargs)
        # ~ self._dask_kwargs.update(**kwargs)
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

    def _set_xarray_kwargs(
        self,
        xarray_kwargs: Optional[dict[str, Any]] = None,
        zarr_format: ZarrFormat = 2,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Set dask kwargs based on given dask kwargs and other kwargs

        library specifics parameters :
            - compressor : numcodecs compressor. ex : Blosc(cname="zstd", clevel=3, shuffle=Blosc.BITSHUFFLE)

        Parameters
        ----------
        xarray_kwargs: dict
            kwargs for dask
        **kwargs: Any
            extra kwargs of open on library used.

        Returns
        ----------
        dict[str, Any]
        """
        if xarray_kwargs is None:
            xarray_kwargs = {}

        if self._mode not in ["r", "r+"]:
            xarray_kwargs.setdefault(
                "compressor",
                get_blosc_codec(
                    zarr_format=zarr_format,
                    cname=EOZarrAccessor.default_alg,
                    clevel=EOZarrAccessor.default_comp,
                    shuffle=EOZarrAccessor.default_shuffle,
                ),
            )
            xarray_kwargs.setdefault("compute", False)
            xarray_kwargs.setdefault("overwrite", True)
            if {"dask_compression", "dask_comp_level", "dask_shuffle"} <= kwargs.keys():
                compressor_alg = kwargs.pop("dask_compression", self.default_alg)
                compressor_level = kwargs.pop("dask_comp_level", self.default_comp)
                compressor_shuffle = kwargs.pop("dask_shuffle", self.default_shuffle)
                custom_compressor = get_blosc_codec(
                    zarr_format=zarr_format,
                    cname=compressor_alg,
                    clevel=compressor_level,
                    shuffle=compressor_shuffle,
                )
                xarray_kwargs["compressor"] = custom_compressor

        return xarray_kwargs

    def _compute(self) -> None:
        if len(self._futures_list) > 0:
            self._logger.debug("Starting Dask delayed computation")
            dask_helpers.wait_and_get_results(self._futures_list)
            self._logger.debug("Dask delayed computation finished")
        if self._root is None and len(self._waiting_attrs) > 0:
            raise AccessorNotOpenError("Store must be open before access to it")
        for group_path, attrs in self._waiting_attrs.items():
            self._root[group_path].attrs.update(convert_to_native_python_type(attrs))  # type: ignore
        self._futures_list = []
        self._waiting_attrs = {}

    # docstr-coverage: inherited
    def close(self) -> None:
        self.check_is_opened()

        root = not_none(self._root)
        self._compute()

        if self._mode in ("w", "r+"):
            zarr.consolidate_metadata(root.store)

        super().close()
        self._root = None

    # ---------------------------------------------------------------------
    # group / variable checks
    # ---------------------------------------------------------------------

    # docstr-coverage: inherited
    def is_group(self, path: str) -> bool:
        self.check_is_opened()
        if self._root is not None and isinstance(self._root[path], zarr.Group):
            return True
        return False

    # docstr-coverage: inherited
    def is_variable(self, path: str) -> bool:
        self.check_is_opened()
        if self._root is not None and isinstance(self._root[path], zarr.Array):
            return True
        return False

    # docstr-coverage: inherited
    def write_attrs(self, group_path: str, attrs: Optional[MutableMapping[str, Any]] = None) -> None:
        self.check_is_opened()
        self._waiting_attrs[group_path] = attrs if attrs is not None else {}

    def write(self) -> None:
        """
        Finalise the writing for asynchronous vars/groups ( delayed)
        Returns
        -------

        """
        self.check_is_opened()
        root = not_none(self._root)
        self._logger.debug("Starting write")
        self._compute()

        # only if we write
        if self._mode in ["w", "r+"]:
            zarr.consolidate_metadata(root.store)

    # docstr-coverage: inherited
    def iter(self, path: str) -> Iterator[str]:
        self.check_is_opened()
        root = not_none(self._root)
        return iter(root.get(path, []))

    def __getitem__(self, key: str) -> "DataArray":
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

    def __setitem__(self, key: str, value: "DataArray") -> None:
        """
        Wrtie the value to the zarr
        Parameters
        ----------
        key : path to set to the zarr
        value : variable or group to set

        Returns
        -------

        """

        self.check_is_opened()
        if not isinstance(value, DataArray):
            raise TypeError("Only DataArray accepted")
        root: Any = not_none(self._root)
        if is_attrs_only(value):
            root.create_group(key, overwrite=True)
            self.write_attrs(key, value.attrs)
            if not self._delayed_writing:
                self._compute()
            return

        dask_array = da.asarray(value.data, dtype=value.dtype)
        fill_value = value.attrs.get("fill_value")

        if dask_array.size > 0:
            # Keep your existing special-case path for graphs that break to_zarr (0-dim/divide-by-zero etc.)
            if dask_array.name.startswith("concatenate") or dask_array.name.startswith("reshape"):
                out = value.data.compute()
                # Use create_array for v3 (also works in v2)
                root.create_array(
                    name=key,
                    shape=out.shape,
                    chunks=out.shape,
                    dtype=out.dtype,
                    fill_value=fill_value,
                    overwrite=True,
                )
                root[key].attrs.update(convert_to_native_python_type(value.attrs))
            else:
                self.write_attrs(key, value.attrs)
                delayed_val = dask_array.to_zarr(
                    self.url.to_zarr_store(),
                    component=key,
                    fill_value=fill_value,
                    zarr_format=ZARR_FORMAT,  # 🔒 force format 2
                    **self._xarray_kwargs,
                )
                if delayed_val is not None:
                    self._futures_list.extend(dask_helpers.compute(delayed_val))
        else:
            root.create(key, shape=dask_array.shape)
            self.write_attrs(key, value.attrs)

        if not self._delayed_writing:
            self._compute()

    def __delitem__(self, key: str) -> None:
        self.check_is_opened()
        del not_none(self._root)[key]

    def __len__(self) -> int:
        self.check_is_opened()
        return len(not_none(self._root))

    def __iter__(self) -> Iterator[str]:
        self.check_is_opened()
        return iter(not_none(self._root))

    # docstr-coverage: inherited
    @staticmethod
    def guess_can_read(file_path: str) -> bool:
        return pathlib.Path(file_path).suffix in [".zarr", ".zip", ""]
