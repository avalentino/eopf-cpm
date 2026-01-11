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
from collections.abc import Hashable
from copy import copy
from typing import Any, Dict, Iterator, MutableMapping, Optional, Self, Sequence, Union

import numcodecs.blosc
import xarray as xr
import yaml
from dask.delayed import Delayed
from distributed import Future
from numcodecs import Blosc
from xarray import DataArray, DataTree
from zarr.errors import ContainsGroupError

from eopf import EOConfiguration
from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.common.type_utils import get_blosc_codec, zarr_v3
from eopf.common.types import ZarrFormat
from eopf.dask_utils import dask_helpers
from eopf.dask_utils.dask_helpers import FutureLike
from eopf.exceptions.errors import EOStoreInvalidPathError, EOStoreProductAlreadyExistsError, StoreLoadFailure
from eopf.logging import EOLogging
from eopf.store.abstract import EOAbstractDataTreeStore, StorageStatus
from eopf.store.store_factory import EOStoreFactory

EOConfiguration().register_requested_parameter(
    "zarr__format",
    default_value=3,
    description="Set the zarr version to use",
)

ZARR_PRODUCT_FORMAT = "zarr"

DEFAULT_COMPRESSION_ALGORITHM = "zstd"
DEFAULT_COMPRESSION_LEVEL = 3
DEFAULT_SHUFFLE = Blosc.BITSHUFFLE


def compressor_cstr(loader: Any, node: Any) -> Blosc:
    # extract YAML mapping into Python dict
    data = loader.construct_mapping(node, deep=True)

    # now construct a Blosc from the YAML data
    return get_blosc_codec(
        zarr_format=data.get("zarr_format", int(EOConfiguration().zarr__format)),
        cname=data.get("cname", DEFAULT_COMPRESSION_ALGORITHM),
        clevel=data.get("clevel", DEFAULT_COMPRESSION_LEVEL),
        shuffle=data.get("shuffle", DEFAULT_SHUFFLE),
    )


def compressor_repr(dumper: Any, obj: Any) -> Any:
    # convert back to YAML as a mapping
    mapping: dict[str, Any] = {}

    # Zarr v2 attributes
    for attr in ("cname", "clevel", "shuffle", "blocksize"):
        if hasattr(obj, attr):
            mapping[attr] = getattr(obj, attr)

    # Zarr v3 attributes
    if hasattr(obj, "codec_name"):
        mapping["codec_name"] = obj.codec_name
    if hasattr(obj, "codec_config"):
        mapping.update(obj.codec_config)

    return dumper.represent_mapping("!ZarrCompressor", mapping)


yaml.SafeLoader.add_constructor("!ZarrCompressor", compressor_cstr)
yaml.SafeDumper.add_representer(numcodecs.blosc.Blosc, compressor_repr)
if zarr_v3():
    from zarr.codecs import Blosc as BloscV3

    yaml.SafeDumper.add_representer(BloscV3, compressor_repr)


# Warning : do not remove this is the factory registry mecanism
@EOStoreFactory.register_store("zarr")
class EODataTreeStore(EOAbstractDataTreeStore):
    """
    EOZarrStore class
    """

    EXTENSION = ".zarr"

    def __init__(
        self,
        url: str | AnyPath,
        *args: Any,
        **kwargs: dict[str, Any],
    ) -> None:
        """
        Initializes the XarrayStore

        Parameters
        ----------
        url: str|AnyPath
            file system path to a product
        args:
            None
        kwargs:
            storage_options: dict[Any, Any] parameters for AnyPath

        Raises
        -------

        Returns
        -------
        """
        if not EODataTreeStore.is_valid_url(url):
            raise EOStoreInvalidPathError(f"The url: {url} does not exist.")

        super().__init__(url, *args, **kwargs)
        self._futures_list: list[Future[Any] | FutureLike] = []
        self._xarray_read_kwargs: dict[str, Any] = self._get_default_xarray_read_kwargs()
        self._xarray_write_kwargs: dict[str, Any] = self._get_default_xarray_write_kwargs()
        self.LOGGER = EOLogging().get_logger("eopf.store.datatree")

    @classmethod
    def _get_default_xarray_read_kwargs(cls) -> dict[str, Any]:
        return {
            "engine": "zarr",
            # Lazy reading (xarray default anyway)
            "chunks": "auto",  # preserve store chunking
            "consolidated": None,  # auto-detect (v2 or v3)
            # CF decoding ON (xarray default)
            "decode_cf": True,
            "mask_and_scale": True,
            "decode_coords": True,
            "decode_times": True,
        }

    @classmethod
    def _get_default_xarray_write_kwargs(cls) -> dict[str, Any]:
        return {
            # Let xarray handle all CF encoding
            "compute": False,  # lazy write unless user decides otherwise
            "consolidated": True,  # standard for production Zarr
            "mode": "w",  # overwrite root safely
            "zarr_format": int(EOConfiguration().zarr__format),
        }

    @classmethod
    def _get_default_xarray_encoding_kwargs(
        cls,
        dtree: Union[DataTree, DataArray],
        zarr_format: ZarrFormat,
    ) -> dict[Hashable, Any]:
        """
        Returns an encoding dict suitable for xarray.to_zarr().

        - For DataArray: returns { da.name: {encoding} }
        - For DataTree: returns { var_path: {varname: {encoding}} } for each variable

        Notes
        -----
        DataArray.to_zarr() requires:
            encoding = { da.name: {...} }

        DataTree.to_zarr() requires:
            encoding = { "path/to/group": {"varname": {...}, ...}, ... }
        """
        default_compressor = get_blosc_codec(
            zarr_format=zarr_format,
            cname=DEFAULT_COMPRESSION_ALGORITHM,
            clevel=DEFAULT_COMPRESSION_LEVEL,
            shuffle=DEFAULT_SHUFFLE,
        )
        # ---------------------------------------------------------------
        # CASE 1 — DataArray encoding
        # ---------------------------------------------------------------
        if isinstance(dtree, DataArray):
            if dtree.name is None:
                raise ValueError("DataArray must have a .name to build encoding.")
            return {
                dtree.name: {
                    "compressor": default_compressor,
                    # optionally: "dtype": str(dtree.dtype), "chunks": ...
                },
            }
        # ---------------------------------------------------------------
        # CASE 2 — DataTree encoding
        # ---------------------------------------------------------------
        if isinstance(dtree, DataTree):
            encoding: dict[Hashable, Any] = {}
            # root-level variables (dtree.data_vars)
            if dtree.data_vars:
                encoding[dtree.path] = {var_name: {"compressor": default_compressor} for var_name in dtree.data_vars}
            # children groups
            for child_name, child in dtree.children.items():
                child_enc = cls._get_default_xarray_encoding_kwargs(child, zarr_format=zarr_format)
                encoding.update(child_enc)
            return encoding

        # ---------------------------------------------------------------
        # Invalid input
        # ---------------------------------------------------------------
        raise TypeError(f"_get_default_xarray_encoding_kwargs() requires DataTree or DataArray, not {type(dtree)}")

    @classmethod
    def allowed_mode(cls) -> Sequence[OpeningMode]:
        """
        Get the list of allowed mode for opening
        Returns
        -------
        Sequence[OpeningMode]
        """
        return [
            "r",
            "w",
            "w-",
            "r+",
            "a",
        ]

    def open(
        self,
        mode: OpeningMode = "r",
        **kwargs: Any,
    ) -> Self:
        """
        Opens the store

        Parameters
        ----------
        mode: OpeningMode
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
            self._xarray_write_kwargs["mode"] = self._mode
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
            self._xarray_read_kwargs = self._get_default_xarray_read_kwargs()
            self._xarray_write_kwargs = self._get_default_xarray_write_kwargs()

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
            name of the datatree loaded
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
        DataTree
        """
        try:
            # if store not opened, open it
            if not self.is_open():
                self.open(mode="r", **kwargs)

            if self._mode != "r":
                raise NotImplementedError(
                    f"Functionality available only in mode: {'r'} not it current mode: {self._mode}",
                )

            # if no name is given use the basename of the url
            if name is None:
                name = self.url.basename
            zarr_store = self.url.to_zarr_store()
            # ignore type : xarray doesn't know about zarr storage type
            data_tree = xr.open_datatree(zarr_store, **self._xarray_read_kwargs)  # type: ignore[arg-type]
            data_tree.name = name
            return data_tree

        except Exception as err:
            raise StoreLoadFailure(f"{self.url} can not be loaded due to: {err}") from err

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

    def write(self, key: str, value: DataTree, **kwargs: Dict[str, Any]) -> None:
        """
        Writes a Datatree to disk

        Parameters
        ----------
        zarr_group
        key: str
            group path inside the product
        value: DataTree
            DataTree to be written

        Raises
        -------

        """
        self.check_is_opened()
        if key == "":
            product_name = value.cpm.product_id
        else:
            product_name = key.removesuffix(self.EXTENSION)

        product_name_with_extension = product_name + self.EXTENSION
        group_fspath: AnyPath = self.url / product_name_with_extension

        used_write_kwargs = copy(self._xarray_write_kwargs)
        try:
            zarr_store = group_fspath.to_zarr_store()
            used_write_kwargs.setdefault(
                "encoding",
                self._get_default_xarray_encoding_kwargs(value, zarr_format=used_write_kwargs["zarr_format"]),
            )
            self._logger.info("used_write_kwargs")
            self._logger.info(used_write_kwargs)

            wrt_res = value.to_zarr(store=zarr_store, **used_write_kwargs)
            if isinstance(wrt_res, Delayed) or not used_write_kwargs["compute"]:
                self._futures_list.extend(dask_helpers.compute(wrt_res, priority=len(self._futures_list) * 10 + 10))
        except ContainsGroupError as e:
            raise EOStoreProductAlreadyExistsError(f"Product already exists in {group_fspath}") from e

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
        return url.path.endswith((EODataTreeStore.EXTENSION, EODataTreeStore.EXTENSION + ".zip"))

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
