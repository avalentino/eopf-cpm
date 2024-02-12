import pathlib
from typing import TYPE_CHECKING, Any, Iterator, MutableMapping, Optional

import dask
import zarr
from dask import array as da
from dask.delayed import Delayed
from numcodecs import Blosc
from zarr.hierarchy import Group
from zarr.storage import FSStore, contains_array, contains_group

from eopf.accessor.abstract import EOAccessor
from eopf.common import file_utils
from eopf.common.constants import OpeningMode
from eopf.exceptions import AccessorNotOpenError
from eopf.product.utils import convert_to_native

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.eo_object import EOObject


class EOZarrAccessor(EOAccessor):
    """Store representation to access to a Zarr file on the given URL.

    Url can be used to access to S3 and/or zip files.

    .. warning::
        zip file on S3 is not available in writing mode.

    Parameters
    ----------
    url: str
        path url or the target store

    Attributes
    ----------
    url: str
        url to the target store

    Examples
    --------
    >>> zarr_store = EOZarrAccessor("zip::s3://eopf_storage/S3A_OL_1_EFR___LN1_O_NT_002.zarr")

    Notes
    -----
    URL can be one of the following format:

        * <path_to_my_file>
        * s3://<path_to_my_file>
            ``zarr.open(mode=mode, storage_options=storage_options)``
        * zip::s3://<path_to_my_file>
            ``zarr.open(mode=mode, storage_options=storage_options)``

    Storage options is used to identify s3 storage:
        >>> storage_options = dict(
        ...     key="access_key",
        ...     secret="secret_key",
        ...     client_kwargs={
        ...         "endpoint_url": "my_endpoint",
        ...         "region_name": "region_name"
        ...     }
        ... )

    See Also
    -------
    zarr.storage
    """

    sep = "/"
    default_alg = "zstd"
    default_comp = 3
    default_shuffle = Blosc.BITSHUFFLE
    DEFAULT_COMPRESSOR = Blosc(cname=default_alg, clevel=default_comp, shuffle=default_shuffle)

    # docstr-coverage: inherited
    def __init__(self, url: str) -> None:
        super().__init__(url)
        self._root: Optional[Group] = None
        self._fs: Optional[FSStore] = None
        self._delayed_writing: bool = True
        self._delayed_list: list[Delayed] = []
        self._zarr_kwargs: dict[str, Any] = dict()
        self._dask_kwargs: dict[str, Any] = dict()
        self._waiting_attrs: dict[str, Any] = dict()
        # docstr-coverage: inherited

    def open(
        self,
        mode: OpeningMode = OpeningMode.OPEN,
        consolidated: bool = True,
        delayed_writing: bool = True,
        zarr_kwargs: Optional[dict[str, Any]] = None,
        dask_kwargs: Optional[dict[str, Any]] = None,
        scale_apply: bool = True,
        mask_apply: bool = True,
        **kwargs: Any,
    ) -> "EOAccessor":
        """Open the file in the given mode

        library specifics parameters :
            - compressor : numcodecs compressor. ex : Blosc(cname="zstd", clevel=3, shuffle=Blosc.BITSHUFFLE)

        Parameters
        ----------
        mode: str, optional
            mode to open the store
        consolidated: bool
            in reading mode, indicate if consolidate metadata file should be use or not
        delayed_writing: bool
            writing should be made when closing or when setting an item
        zarr_kwargs: dict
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
        super().open(mode)
        # dask can take specific kwargs (and probably zarr too).

        if zarr_kwargs is None:
            zarr_kwargs = {}

        if dask_kwargs is None:
            dask_kwargs = {}

        dask_kwargs.setdefault("storage_options", dict())
        if mode not in [OpeningMode.OPEN, OpeningMode.UPDATE]:
            dask_kwargs.setdefault("compressor", self.DEFAULT_COMPRESSOR)
            dask_kwargs.setdefault("compute", False)
            dask_kwargs.setdefault("overwrite", True)
            if all(key in kwargs.keys() for key in ["dask_compression", "dask_comp_level", "dask_shuffle"]):
                compressor_alg = kwargs.pop("dask_compression", self.default_alg)
                compressor_level = kwargs.pop("dask_comp_level", self.default_comp)
                compressor_shuffle = kwargs.pop("dask_shuffle", self.default_shuffle)
                custom_compressor = Blosc(cname=compressor_alg, clevel=compressor_level, shuffle=compressor_shuffle)
                dask_kwargs["compressor"] = custom_compressor
        self._delayed_writing = delayed_writing
        self._zarr_kwargs = zarr_kwargs
        self._dask_kwargs = dask_kwargs
        self._zarr_kwargs.update(**kwargs)
        self._dask_kwargs.update(**kwargs)
        self._mask_apply = mask_apply
        self._scale_appy = scale_apply

        # test if file exists, reference is a special case with kerchunk
        if mode == OpeningMode.OPEN and not self.url == "reference://":
            if "storage_options" in self._zarr_kwargs:
                if not file_utils.exists(self.url, **self._zarr_kwargs["storage_options"]):
                    raise FileNotFoundError(f"File {self.url} not Found")
            else:
                if not file_utils.exists(self.url, **dict()):
                    raise FileNotFoundError(f"File {self.url} not Found")

        if mode == OpeningMode.OPEN and consolidated:
            if "zip::s3" in self.url and "s3" not in zarr_kwargs["storage_options"]:
                self._zarr_kwargs["storage_options"] = dict(s3=zarr_kwargs["storage_options"])
                self._dask_kwargs["storage_options"] = dict(self._zarr_kwargs["storage_options"])
            self._root = zarr.open_consolidated(store=self.url, mode=mode.value.file_opening_mode, **self._zarr_kwargs)
        else:
            self._root = zarr.open(store=self.url, mode=mode.value.file_opening_mode, **self._zarr_kwargs)
        self._fs = self._root.store

        return self

    def _compute(self) -> None:
        if len(self._delayed_list) > 0:
            dask.compute(self._delayed_list)
        if self._root is None and len(self._waiting_attrs) > 0:
            raise AccessorNotOpenError("Store must be open before access to it")
        for group_path, attrs in self._waiting_attrs.items():
            self._root[group_path].attrs.update(convert_to_native(attrs))  # type: ignore[index]
        self._delayed_list = []
        self._waiting_attrs = {}

    # docstr-coverage: inherited
    def close(self) -> None:
        if not isinstance(self._root, Group):
            raise AccessorNotOpenError("Store must be open before close it")
        self._compute()
        super().close()

        # only if we write
        if self._mode in [OpeningMode.CREATE, OpeningMode.CREATE_OVERWRITE, OpeningMode.UPDATE]:
            zarr.consolidate_metadata(self._root.store)

        self._root = None
        self._fs = None

    # docstr-coverage: inherited
    def is_group(self, path: str) -> bool:
        if self._fs is None:
            raise AccessorNotOpenError("Store must be open before access to it")
        return contains_group(self._fs, path=path)

    # docstr-coverage: inherited
    def is_variable(self, path: str) -> bool:
        if self._fs is None:
            raise AccessorNotOpenError("Store must be open before access to it")
        return contains_array(self._fs, path=path)

    # docstr-coverage: inherited
    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        if self._root is None:
            raise AccessorNotOpenError("Store must be open before access to it")
        self._waiting_attrs[group_path] = attrs

    def write(self) -> None:
        """
        Finalise the writing for asynchronous vars/groups ( delayed)
        Returns
        -------

        """
        if not isinstance(self._root, Group):
            raise AccessorNotOpenError("Store must be open before writing it")
        self._compute()

        # only if we write
        if self._mode in [OpeningMode.CREATE, OpeningMode.CREATE_OVERWRITE, OpeningMode.UPDATE]:
            zarr.consolidate_metadata(self._root.store)

    # docstr-coverage: inherited
    def iter(self, path: str) -> Iterator[str]:
        if self._root is None:
            raise AccessorNotOpenError("Store must be open before access to it")
        return iter(self._root.get(path, []))

    def __getitem__(self, key: str) -> "EOObject":
        from ..product import EOGroup, EOVariable

        if self._root is None:
            raise AccessorNotOpenError("Store must be open before access to it")
        obj = self._root[key]
        if self.is_group(key):
            return EOGroup(attrs=obj.attrs)
        # Use dask instead of zarr to read the object data to :
        # - avoid memory leak/let dask manage lazily close the data file
        # - read in parallel
        var_data = da.from_zarr(self.url, component=key, storage_options=self._dask_kwargs["storage_options"])
        raw_variable = EOVariable(data=var_data, attrs=obj.attrs)
        return raw_variable

    def __setitem__(self, key: str, value: "EOObject") -> None:
        from ..product import EOGroup, EOVariable

        if self._root is None:
            raise AccessorNotOpenError("Store must be open before access to it")
        if isinstance(value, EOGroup):
            self._root.create_group(key, overwrite=True)
            self.write_attrs(key, value.attrs)
        elif isinstance(value, EOVariable):
            # apply scale and offset, convert masked into filled array
            value.unscale(scale_apply=self._scale_appy, remove_scale_attrs=False)
            dask_array = da.asarray(value.data, dtype=value.dtype)  # .data is generally already a dask array.
            if "fill_value" in value.attrs:
                fill_value = value.attrs["fill_value"]
            else:
                fill_value = None
            if dask_array.size > 0:
                # We must use to_zarr for writing on a distributed cluster,
                # but to_zarr fail to write array with a 0 dim (divide by zero Exception)
                if dask_array.name.startswith("concatenate") or dask_array.name.startswith("reshape"):
                    out = value.data.compute()
                    zarr_path = self.url + key
                    zarr_data = zarr.array(
                        out,
                        chunks=dask_array.chunksize,
                        shape=dask_array.shape,
                        fill_value=fill_value,
                    )
                    zarr_data.attrs.put(convert_to_native(value.attrs))
                    zarr.save(zarr_path, zarr_data)
                else:
                    self.write_attrs(key, value.attrs)
                    delayed_val = dask_array.to_zarr(
                        self.url,
                        component=key,
                        fill_value=fill_value,
                        **self._dask_kwargs,
                    )
                    if delayed_val is not None:
                        self._delayed_list.append(delayed_val)
            else:
                self._root.create(key, shape=dask_array.shape)
                self.write_attrs(key, value.attrs)
        else:
            raise TypeError("Only EOGroup and EOVariable can be register_requested_parameter")
        if not self._delayed_writing:
            self._compute()

    def __delitem__(self, key: str) -> None:
        if self._root is None:
            raise AccessorNotOpenError("Store must be open before access to it")
        del self._root[key]

    def __len__(self) -> int:
        if self._root is None:
            raise AccessorNotOpenError("Store must be open before access to it")
        return len(self._root)

    def __iter__(self) -> Iterator[str]:
        if self._root is None:
            raise AccessorNotOpenError("Store must be open before access to it")
        return iter(self._root)

    # docstr-coverage: inherited
    @staticmethod
    def guess_can_read(file_path: str) -> bool:
        return pathlib.Path(file_path).suffix in [".zarr", ".zip", ""]
