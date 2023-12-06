import os
import pathlib
from typing import TYPE_CHECKING, Any, Iterator, MutableMapping, Optional

import zarr

from eopf.accessor.abstract import EOAccessor
from eopf.accessor.zarr import EOZarrAccessor
from eopf.common import file_utils
from eopf.common.constants import OpeningMode
from eopf.exceptions import StoreNotOpenError
from eopf.exceptions.errors import (
    EOStoreInvalidPathError,
    EOStoreProductAlreadyExistsError,
)
from eopf.store.abstract import EOProductStore, StorageStatus
from eopf.store.store_factory import EOStoreFactory

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.eo_object import EOObject


@EOStoreFactory.register_store("zarr")
class EOZarrStore(EOProductStore):
    """Store representation to access to a Zarr EOProduct on the given URL.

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
    >>> zarr_store = EOZarrStore("zip::s3://eopf_storage/S3A_OL_1_EFR___LN1_O_NT_002.zarr")
    >>> product = EOProduct("OLCI Product", storage=zarr_store)
    >>> with open_store(product, storage_options=storage_options):
    ...    measurements = product["/measurements"]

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

    URL_VALIDITY_DESCRIPTION = "Filename with .zarr or .zarr.zip"
    PRODUCT_VALIDITY_DESCRIPTION = "Folder with .zarr extension or zip file with .zarr.zip extension"

    # docstr-coverage: inherited
    def __init__(self, url: str, *args: Any, **kwargs: Any) -> None:
        super().__init__(url, *args, **kwargs)
        self._sub_accessor: Optional[EOZarrAccessor] = None
        # docstr-coverage: inherited

    def open(
        self,
        mode: OpeningMode = OpeningMode.OPEN,
        consolidated: bool = True,
        delayed_writing: bool = True,
        zarr_kwargs: Optional[dict[str, Any]] = None,
        dask_kwargs: Optional[dict[str, Any]] = None,
        mask_and_scale: bool = True,
        **kwargs: Any,
    ) -> "EOProductStore":
        """Open the store in the given mode

        library specifics parameters :
            - compressor : numcodecs compressor. ex : Blosc(cname="zstd", clevel=3, shuffle=Blosc.BITSHUFFLE)

        Parameters
        ----------
        mode: OpeningMode, optional
            mode to open the store
        consolidated: bool
            in reading mode, indicate if consolidate metadata file should be use or not
        delayed_writing: bool
            writing should be made when closing or when setting an item
        zarr_kwargs: dict
            kwargs for zarr library
        dask_kwargs: dict
            kwargs for dask
        mask_and_scale: bool
           toggle scaling and masking of read data.
        **kwargs: Any
            extra kwargs of open on library used.
        """
        dict_storage = dict()
        if zarr_kwargs:
            dict_storage = zarr_kwargs
        if (
            mode == OpeningMode.CREATE
            and self.guess_can_read(self.url, **dict_storage)
            and not isinstance(self.url, zarr.storage.Store)
        ):
            raise EOStoreProductAlreadyExistsError(
                f"Product {self.url} already exists and open mode doesn't allow overwriting"
            )
        if (
            mode == OpeningMode.OPEN
            and not self.guess_can_read(self.url, **dict_storage)
            and not isinstance(self.url, zarr.storage.Store)
        ):
            raise EOStoreInvalidPathError(f"Product {self.url} is not a valid product for {type(self)}")

        self._sub_accessor = EOZarrAccessor(self.url)
        self._sub_accessor.open(mode, consolidated, delayed_writing, zarr_kwargs, dask_kwargs, mask_and_scale, **kwargs)
        super().open()
        return self

    # docstr-coverage: inherited
    def close(self) -> None:
        if self.status is StorageStatus.OPEN:
            self.sub_accessor.close()
            self._sub_accessor = None
        super().close()

    # docstr-coverage: inherited
    def is_group(self, path: str) -> bool:
        return self.sub_accessor.is_group(path)

    # docstr-coverage: inherited
    def is_variable(self, path: str) -> bool:
        return self.sub_accessor.is_variable(path)

    # docstr-coverage: inherited
    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        self.sub_accessor.write_attrs(group_path, attrs)

    def write(self) -> None:
        self.sub_accessor.write()

    # docstr-coverage: inherited
    def iter(self, path: str) -> Iterator[str]:
        return self.sub_accessor.iter(path)

    def __getitem__(self, key: str) -> "EOObject":
        return self.sub_accessor.__getitem__(key)

    def __setitem__(self, key: str, value: "EOObject") -> None:
        self.sub_accessor.__setitem__(key, value)

    def __delitem__(self, key: str) -> None:
        self.sub_accessor.__delitem__(key)

    def __len__(self) -> int:
        return len(self.sub_accessor)

    def __iter__(self) -> Iterator[str]:
        return self.sub_accessor.__iter__()

    @property
    def sub_accessor(self) -> EOAccessor:
        if self.status is StorageStatus.CLOSE or self._sub_accessor is None:
            raise StoreNotOpenError("Store must be open before access to it")
        return self._sub_accessor

    def set_scale_and_mask(self, new_val: bool) -> None:
        self.sub_accessor.scale_and_mask = new_val

    # docstr-coverage: inherited
    @staticmethod
    def guess_can_read(file_path: str, storage_options: Optional[dict[str, Any]] = None) -> bool:
        # special case when reading with kerchunk ( netcdfAccessor )
        if file_path == "reference://":
            return True
        # Special case when directly providing a ZarrStore
        if isinstance(file_path, zarr.storage.Store):
            return True
        tmp_path: pathlib.Path = pathlib.Path(file_path)
        if tmp_path.suffixes is not None and ".zarr" in tmp_path.suffixes and tmp_path.suffix in [".zarr", ".zip"]:
            dict_storage = dict()
            if storage_options:
                dict_storage = storage_options
            if not file_utils.exists(file_path, **dict_storage):
                return False
            if tmp_path.suffix == ".zip":
                if not file_utils.is_file(file_path, **dict_storage):
                    return False
            else:
                if not file_utils.is_dir(file_path, **dict_storage) or not file_utils.exists(
                    os.path.join(file_path, ".zattrs"), **dict_storage
                ):
                    return False
            # No reason found not to be able to read it
            return True
        else:
            return False

    @staticmethod
    def is_valid_url(file_path: str) -> bool:
        # special case when reading with kerchunk ( netcdfAccessor )
        if file_path == "reference://":
            return True
        try:
            tmp_path: pathlib.Path = pathlib.Path(file_path)
            return (
                tmp_path.suffixes is not None and ".zarr" in tmp_path.suffixes and tmp_path.suffix in [".zarr", ".zip"]
            )
        except TypeError:
            # path can be a memory
            # TODO : change type of str to allow other stuff ?
            return isinstance(file_path, zarr.storage.Store)
