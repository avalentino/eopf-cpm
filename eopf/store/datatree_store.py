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

import os
from typing import Any, Iterator, MutableMapping, Optional, Sequence, Self

import xarray as xr
import yaml
from dask.delayed import Delayed
from distributed import Future
from numcodecs import Blosc
from xarray import DataTree

from eopf.common.constants import (
    OpeningMode,
)
from eopf.common.file_utils import AnyPath
from eopf.config.config import EOConfiguration
from eopf.dask_utils import dask_helpers
from eopf.dask_utils.dask_helpers import FutureLike
from eopf.exceptions.errors import (
    EOStoreInvalidPathError,
    StoreLoadFailure,
)
from eopf.logging import EOLogging
from eopf.product import EOProduct
from eopf.product.eo_container import EOContainer
from eopf.store.abstract import EOAbstractDataTreeStore, EOProductStore, StorageStatus
from eopf.store.store_factory import EOStoreFactory

ZARR_PRODUCT_FORMAT = "zarr"


DEFAULT_COMPRESSION_ALGORITHM = "zstd"
DEFAULT_COMPRESSION_LEVEL = 3
DEFAULT_SHUFFLE = Blosc.BITSHUFFLE
DEFAULT_COMPRESSOR = Blosc(
    cname=DEFAULT_COMPRESSION_ALGORITHM,
    clevel=DEFAULT_COMPRESSION_LEVEL,
    shuffle=DEFAULT_SHUFFLE,
)


def compressor_cstr(loader: Any, node: Any) -> Blosc:
    # extract YAML mapping into Python dict
    data = loader.construct_mapping(node, deep=True)

    # now construct a Blosc from the YAML data
    return Blosc(
        cname=data.get("cname", DEFAULT_COMPRESSION_ALGORITHM),
        clevel=data.get("clevel", DEFAULT_COMPRESSION_LEVEL),
        shuffle=data.get("shuffle", DEFAULT_SHUFFLE),
    )


def compressor_repr(dumper: Any, obj: Any) -> Any:
    # convert back to YAML as a mapping
    return dumper.represent_mapping(
        "!ZarrCompressor",
        {
            "cname": obj.cname,
            "clevel": obj.clevel,
            "shuffle": obj.shuffle,
            "blocksize": obj.blocksize,
        },
    )


yaml.SafeLoader.add_constructor("!ZarrCompressor", compressor_cstr)
yaml.Dumper.add_representer(Blosc, compressor_repr)


# Warning : do not remove this is the factory registry mecanism
@EOStoreFactory.register_store("datatree")
class EODataTreeStore(EOAbstractDataTreeStore):
    """
    EOZarrStore class
    """

    EXTENSION = ".zarr"

    def __init__(
        self,
        url: str | AnyPath,
        *args: Any,
        mask_and_scale: Optional[bool] = None,
        **kwargs: dict[str, Any],
    ) -> None:
        """
        Initializes the XarrayStore

        Parameters
        ----------
        url: str|AnyPath
            file system path to a product
        mask_and_scale: Optional[bool] = None
            apply or not masking and scaling by overriding EOConfiguration
        args:
            None
        kwargs:
            storage_options: dict[Any, Any] parameters for AnyPath

        Raises
        -------

        Returns
        -------
        """
        if not EOProductStore.is_valid_url(url):
            raise EOStoreInvalidPathError(f"The url: {url} does not exist.")

        super().__init__(url, *args, **kwargs)
        self._futures_list: list[Future | FutureLike] = []
        self._xarray_read_kwargs: dict[str, Any] = (
            EODataTreeStore._get_default_xarray_read_kwargs()
        )
        self._xarray_write_kwargs: dict[str, Any] = (
            EODataTreeStore._get_default_xarray_write_kwargs()
        )
        self.LOGGER = EOLogging().get_logger("eopf.store.datatree")
        if mask_and_scale is None:
            eopf_config = EOConfiguration()
            self._mask_and_scale = eopf_config.get("product__mask_and_scale")
        else:
            self._mask_and_scale = mask_and_scale

    @classmethod
    def _get_default_xarray_read_kwargs(cls) -> dict[str, Any]:
        return {
            "engine": "zarr",
            # Lazy reading (xarray default anyway)
            "chunks": "auto",  # preserve store chunking
            "consolidated": None,  # auto-detect (v2 or v3)
            "compute": False,  # keep everything lazy
            # CF decoding ON (xarray default)
            "decode_cf": True,
            "mask_and_scale": True,
            "decode_coords": True,
            "decode_times": True,
            # Datatree-safe
            "use_python_api": True,
        }

    @classmethod
    def _get_default_xarray_write_kwargs(cls) -> dict[str, Any]:
        return {
            "engine": "zarr",
            "chunks": "auto",  # preserve store chunking
            # Let xarray handle all CF encoding
            "compute": False,  # lazy write unless user decides otherwise
            "consolidated": True,  # standard for production Zarr
            "mode": "w",  # overwrite root safely
            # Let xarray CF encoding run,
            # but apply your default compressor for every variable
            "encoding": {
                "*": {"compressor": DEFAULT_COMPRESSOR},
            },
        }

    @classmethod
    def allowed_mode(cls) -> Sequence[OpeningMode]:
        """
        Get the list of allowed mode for opening
        Returns
        -------
        Sequence[OpeningMode]
        """
        return [
            OpeningMode.OPEN,
            OpeningMode.CREATE,
            OpeningMode.CREATE_OVERWRITE,
            OpeningMode.CREATE_NO_OVERWRITE,
            OpeningMode.UPDATE,
            OpeningMode.APPEND,
        ]

    def open(
        self,
        mode: OpeningMode | str = OpeningMode.OPEN,
        **kwargs: Any,
    ) -> Self:
        """
        Opens the store

        Parameters
        ----------
        mode: OpeningMode | str
            default OPEN
        kwargs:
            xarray_read_kwargs: Xarray open_zarr kwargs
            xarray_write_kwargs: Xarray Dataset to_zarr kwargs
            eov_kwargs: EOVariable init kwargs

        Raises
        -------
        StoreInvalidMode

        Returns
        -------
        EOProductStore
        """
        # Already open
        if self.is_open():
            return self

        super().open(mode=mode, **kwargs)
        # get xarray open_zarr kwargs
        if "xarray_read_kwargs" in kwargs:
            self._xarray_read_kwargs.update(kwargs.pop("xarray_read_kwargs"))
        if "xarray_write_kwargs" in kwargs:
            self._xarray_write_kwargs.update(kwargs.pop("xarray_write_kwargs"))
        if self._mode is not None:
            self._xarray_write_kwargs["mode"] = self._mode.value.file_opening_mode
        self._xarray_read_kwargs["mask_and_scale"] = self._mask_and_scale
        return self

    def close(self, cancel_flush: bool = False) -> None:
        """
        Closes the store
        """
        if hasattr(self, "_status"):
            if cancel_flush:
                self.dask_cancel_flush()
            if self._status == StorageStatus.OPEN:
                self.dask_flush()
            self._xarray_read_kwargs = EODataTreeStore._get_default_xarray_read_kwargs()
            self._xarray_write_kwargs = (
                EODataTreeStore._get_default_xarray_write_kwargs()
            )

        super().close(cancel_flush=cancel_flush)

    def dask_flush(self) -> None:
        """
        Compute dask delayed and clear the list

        Returns
        -------
        None
        """
        if len(self._futures_list) != 0:
            dask_helpers.wait_and_get_results(self._futures_list)
            self._futures_list = []

    def dask_cancel_flush(self) -> None:
        """
        Cancel all remaining dask task,
        call this in case of exit
        Returns
        -------

        """
        if len(self._futures_list) != 0:
            dask_helpers.cancel_futures(self._futures_list)
            self._futures_list = []

    def load(self, name: Optional[str] = None, **kwargs: Any) -> DataTree:
        """
        Loads a datatree and returns it

        Parameters
        ----------
        name: Optional[str]
            name of the EOProduct or EOContainer loaded
            default None, the EOProduct name is determined from disk storage
        kwargs:


        Raises
        -------
        NotImplementedError
        StoreLoadFailure

        Note
        -------
        There is no need to call open function before load, load will do it automatically and pass the open_kwargs

        Returns
        -------
        EOProduct | EOContainer
        """
        try:

            # if store not opened, open it
            if not self.is_open():
                self.open(mode=OpeningMode.OPEN, **kwargs)

            if self._mode != OpeningMode.OPEN:
                raise NotImplementedError(
                    f"Functionality available only in mode: {OpeningMode.OPEN} not it current mode: {self._mode}",
                )

            # if no name is given use the basename of the url
            if name is None:
                name = self.url.basename
            zarr_store = self.url.filesystem.get_mapper(self.url.path)
            data_tree = xr.open_datatree(
                zarr_store, engine="zarr", **self._xarray_read_kwargs
            )
            data_tree.name = name
            return data_tree

        except Exception as err:
            raise StoreLoadFailure(
                f"{self.url} can not be loaded due to: {err}"
            ) from err

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any]) -> None:
        """
        No implementation in zarr, handled in zarr attrs

        Parameters
        ----------
        group_path
        attrs

        Returns
        -------

        """
        return super().write_attrs(group_path, attrs)

    def __setitem__(self, __key: str, __value: DataTree) -> None:
        """
        Writes a Datatree to disk

        Parameters
        ----------
        __key: str
            group path inside the product
        __value: DataTree
            DataTree to be written

        Raises
        -------

        """
        self.check_is_opened()
        if __key == "":
            product_name = __value.get_default_file_name_no_extension()
            product_name_with_extension = product_name + self.EXTENSION
            group_fspath: AnyPath = self.url / product_name_with_extension
        else:
            if not __key.endswith(self.EXTENSION):
                product_name_with_extension = __key + self.EXTENSION
            else:
                product_name_with_extension = __key
            group_fspath = self.url / product_name_with_extension

        zarr_store = group_fspath.to_zarr_store()
        wrt_res = __value.to_zarr(store=zarr_store, **self._xarray_write_kwargs)
        if (
            isinstance(wrt_res, Delayed)
            or self._xarray_write_kwargs["compute"] == False
        ):
            self._futures_list.extend(
                dask_helpers.compute(
                    wrt_res, priority=len(self._futures_list) * 10 + 10
                )
            )

    # docstr-coverage: inherited
    def iter(self, path: str = "") -> Iterator[str]:
        self.check_is_opened()
        for d in self.url.glob("*" + self.EXTENSION):
            yield os.path.splitext(d.basename)[0]

    # docstr-coverage: inherited
    def __len__(self) -> int:
        self.check_is_opened()
        return super().__len__()

    @staticmethod
    def guess_can_read(file_path: str | AnyPath, **kwargs: Any) -> bool:
        """The given file path is readable or not by this store

        Parameters
        ----------
        file_path: str
            File path to check
        kwargs:
            storage_options: dict arguments for AnyPath

        Returns
        -------
        bool
        """
        url: AnyPath = AnyPath.cast(file_path, **kwargs.get("storage_options", {}))
        return url.path.endswith(
            (EODataTreeStore.EXTENSION, EODataTreeStore.EXTENSION + ".zip")
        )

    @staticmethod
    def is_valid_url(file_path: str | AnyPath, **kwargs: Any) -> bool:
        """
        Test if the file_path exists

        Parameters
        ----------
        file_path : path to test

        Returns
        -------
        yes or not the path is a valid filename. Default all invalid

        """
        path_obj: AnyPath = AnyPath.cast(file_path, **kwargs.get("storage_options", {}))
        # Special case when directly providing a ZarrStore
        if path_obj.basename == "zarr.storage.Store":
            return True
        # special case when reading with kerchunk ( netcdfAccessor )
        if path_obj.protocol == "reference":
            return True

        return path_obj.exists()
