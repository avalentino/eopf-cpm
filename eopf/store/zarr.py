from collections.abc import MutableMapping
from pathlib import PurePosixPath
from typing import Any, Dict, Iterator, Optional
from warnings import warn

from dask import delayed
from dask.delayed import Delayed
from numcodecs import Blosc
from xarray import Dataset, open_zarr

from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.daskconfig.dask_utils import compute
from eopf.exceptions.errors import (
    EOGroupReadError,
    EOStoreProductAlreadyExistsError,
    EOVariableReadError,
    StoreInvalidMode,
    StoreLoadFailure,
    StoreReadFailure,
    StoreWriteFailure,
)
from eopf.exceptions.warnings import AlreadyClose, EOZarrStoreWarning
from eopf.product import EOGroup, EOProduct, EOVariable
from eopf.product.utils.eoobj_utils import NONE_EOObj
from eopf.store.abstract import EOProductStore, StorageStatus
from eopf.store.mapping_manager import EOPFAbstractMappingManager, EOPFMappingManager
from eopf.store.store_factory import EOStoreFactory

from ..product.eo_object import EOObject
from .mapping_factory import EOPFMappingFactory

ZARR_PRODUCT_FORMAT = "zarr"


# Warning : do not remove this is the factory registry mecanism
@EOStoreFactory.register_store(ZARR_PRODUCT_FORMAT)
class EOZarrStore(EOProductStore):

    DEFAULT_COMPRESSION_ALGORITHM = "zstd"
    DEFAULT_COMPRESSION_LEVEL = 3
    DEFAULT_SHUFFLE = Blosc.BITSHUFFLE
    DEFAULT_COMPRESSOR = Blosc(
        cname=DEFAULT_COMPRESSION_ALGORITHM,
        clevel=DEFAULT_COMPRESSION_LEVEL,
        shuffle=DEFAULT_SHUFFLE,
    )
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

        super().__init__(url, *args, **kwargs)
        self._is_loaded: bool = False
        self._delayed_list: list[Delayed] = list()
        self._eop: Optional[EOProduct] = None
        self._mapping: Dict[str, Any] = {}
        self._delayed_writing: bool = True
        self._compressor: Any = None
        self._read_zarr_kwargs: dict[str, Any] = dict()
        self._write_zarr_kwargs: dict[str, Any] = dict()
        self._eov_kwargs: dict[str, Any] = dict()
        self._short_names_map: dict[str, str] = dict()
        self._mapping_manager: EOPFAbstractMappingManager = EOPFMappingManager()

    def __getitem__(self, key: str) -> "EOObject":
        """
        Retrieves an EOVariable

        Parameters
        ----------
        key: str
            a EOProduct path as str

        Raises
        -------
        StoreNotOpenError
        EOGroupReadError
        EOVariableReadError

        Returns
        -------
        EOObject
        """
        self.check_is_opened()

        if self._mode != OpeningMode.OPEN:
            warn(
                f"Functionality available only in mode: {OpeningMode.OPEN} not it current mode: {self._mode}",
                EOZarrStoreWarning,
            )
            return NONE_EOObj

        # use short names
        if key in self._short_names_map:
            key = self._short_names_map[key]

        var_zarray_fspath = self.url / key / ".zarray"
        var_eopath = PurePosixPath(key)
        var_name = var_eopath.name
        group_eopath = var_eopath.parent
        group_fspath: AnyPath = self.url / str(group_eopath)

        if not group_fspath.exists():
            raise EOGroupReadError(f"EOGroup {group_fspath.path} does not exist")

        if not var_zarray_fspath.exists():
            warn(
                "Only EOVariables can be retrieved",
                EOZarrStoreWarning,
            )
            return NONE_EOObj

        try:
            ds = open_zarr(group_fspath.to_zarr_store(), consolidated=False, **self._read_zarr_kwargs)
            eo_obj: EOObject = EOVariable(
                name=var_name,
                data=ds[var_name],
                attrs=ds[var_name].attrs,
                **self._eov_kwargs,
            )
            ds.close()
        except Exception as err:
            raise EOVariableReadError(f"{var_name} retrieve error: {err}")

        return eo_obj

    def open(
        self,
        mode: OpeningMode = OpeningMode.OPEN,
        mapping_manager: Optional[type[EOPFAbstractMappingManager]] = None,
        delayed_writing: bool = True,
        chunking: Optional[dict[str, Any]] = None,
        compressor: Any = DEFAULT_COMPRESSOR,
        **kwargs: Any,
    ) -> "EOProductStore":
        """
        Opens the store

        Parameters
        ----------
        mode: OpeningMode
            default OPEN
        mapping_manager: EOPFAbstractMappingManager
            mapping manager used to retrieve short names
        delayed_writing: bool
            default True
        chunking: Optional[dict]
            chunking to be used upon reading
        compressor: ANY
            default DEFAULT_COMPRESSOR
        kwargs:
            read_zarr_kwargs: Xarray open_zarr kwargs
            write_zarr_kwargs: Xarray Dataset to_zarr kwargs
            eov_kwargs: EOVariable init kwargs

        Raises
        -------
        StoreInvalidMode

        Returns
        -------
        EOProductStore
        """
        super().open(mode=mode, **kwargs)

        if mode == OpeningMode.OPEN:

            if not self.guess_can_read(self.url):
                raise StoreReadFailure(f"EOZarrStore can not read product at: {self.url}")

            # in order to use the short names we have to retrieve the mapping
            if mapping_manager is not None:
                self._mapping_manager = mapping_manager()
            _, self._short_names_map = self._mapping_manager.parse_mapping(self.url)

            self._chunking = chunking

            # get xarray open_zarr kwargs
            if "open_zarr_kwargs" in kwargs:
                self._read_zarr_kwargs = kwargs.pop("open_zarr_kwargs")

            # get EOVariable kwargs
            if "eov_kwargs" in kwargs:
                self._eov_kwargs = kwargs.pop("eov_kwargs")

        elif mode in [OpeningMode.CREATE, OpeningMode.CREATE_OVERWRITE]:

            self._delayed_writing = delayed_writing
            self._compressor = compressor

            # get xarray to_zarr kwargs
            if "to_zarr_kwargs" in kwargs:
                self._write_zarr_kwargs = kwargs.pop("to_zarr_kwargs")

        else:
            raise StoreInvalidMode(f"EOZarrStore does not support mode: {mode}")

        return self

    def close(self) -> None:
        """
        Closes the store
        """
        if self._status == StorageStatus.CLOSE:
            warn("Store already closed", AlreadyClose)

        self._compressor = None
        self._delayed_writing = True
        self._is_loaded = False
        self._delayed_list = []
        self._mapping = {}
        self._chunking = {}
        self._read_zarr_kwargs = {}
        self._write_zarr_kwargs = {}
        self._eov_kwargs = {}

        self._status = StorageStatus.CLOSE

    def load(self, name: str = "", **kwargs: Any) -> EOProduct:
        """
        Creates and returns an EOProduct

        Parameters
        ----------
        name: str
            Name of the EOProduct
        kwargs:
            eop_kwargs: EOProduct init kwargs
            open_kwargs: kwargs for the open function, if open is not called previously

        Raises
        -------
        StoreLoadFailure

        Returns
        -------
        EOProduct
        """
        if not self.is_open():
            open_kwargs = kwargs.get("open_kwargs", {})
            self.open(mode=OpeningMode.OPEN, **open_kwargs)

        if self._mode != OpeningMode.OPEN:
            raise NotImplementedError(
                f"Functionality available only in mode: {OpeningMode.OPEN} not it current mode: {self._mode}",
            )

        if self._is_loaded is True and self._eop is not None:
            return self._eop

        # get EOProduct kwargs
        if "eop_kwargs" in kwargs:
            eop_kwargs = kwargs.pop("eop_kwargs")
            if "mapping_factory" in eop_kwargs:
                eop_mapping_factory = eop_kwargs["mapping_factory"]
        else:
            eop_mapping_factory = EOPFMappingFactory()
            eop_kwargs = dict()

        try:
            # read EOProduct attrs
            ds = open_zarr(self.url.to_zarr_store(), consolidated=False, **self._read_zarr_kwargs)
            eop_attrs = ds.attrs
            ds.close()

            # create EOProduct
            if len(self._mapping) > 0:
                type = self._mapping["recognition"]["product_type"]
            else:
                type = ""

            # create EOProduct
            self._eop = EOProduct(
                name=name,
                attrs=eop_attrs,
                type=type,
                mapping_factory=eop_mapping_factory,
                **eop_kwargs,
            )

            # iterate over each group and add groups/eovariable
            for group_fspath in self._iter_subgroups():
                ds = open_zarr(group_fspath.to_zarr_store(), consolidated=False, **self._read_zarr_kwargs)
                group_eopath = PurePosixPath(group_fspath.relpath(self.url))
                self._eop.add_group(name=str(group_eopath), attrs=ds.attrs)
                # iterate over all variables in dataset, including the coordinates
                for var_name in ds:
                    var_eopath = group_eopath / var_name
                    self._eop.add_variable(var_eopath, ds[var_name], **self._eov_kwargs)
                ds.close()

        except Exception as err:
            raise StoreLoadFailure(f"{err}")
        finally:
            self._is_loaded = True

        return self._eop

    def _iter_subgroups(self) -> list[AnyPath]:
        """
        Returns paths to all subgroups in a zarr

        Returns
        -------
        list[str]
        """
        self.check_is_opened()

        zgroups_fspath: list[AnyPath] = self.url.find(".*zgroup")
        groups_fspath: list[AnyPath] = []
        for zg in zgroups_fspath:
            groups_fspath.append(zg.dirname())

        # the first path is the path of the product
        return groups_fspath[1:]

    def _write_eog(self, group_fspath: AnyPath, eo_obj: EOGroup | EOProduct) -> None:
        """
        Creates and returns an EOProduct

        Parameters
        ----------
        group_fspath: Path
            group path inside the product
        eo_obj: EOObject
            EOObject to be written

        Raises
        -------
        StoreWriteFailure
        """
        data_vars: dict[str, Any] = dict()
        coords_vars: dict[str, Any] = dict()

        try:
            # building data and coordinates dict
            for var_name, var in eo_obj.variables:
                data_vars[var_name] = var._data
                for coord_name in var._data.coords:
                    if coord_name not in coords_vars:
                        coords_vars[str(coord_name)] = var._data.coords[str(coord_name)]

            # create xarray dataset with data and coords
            ds = Dataset(data_vars=data_vars, coords=coords_vars, attrs=eo_obj.attrs)

            # create writing or delayed objects
            encoding = {var_name: {"compressor": self._compressor} for var_name in ds.variables}
            if self._delayed_writing:
                delayed_zarr = delayed(
                    ds.to_zarr(
                        store=group_fspath.to_zarr_store(),
                        group=eo_obj.name,
                        encoding=encoding,
                        **self._write_zarr_kwargs,
                    ),
                )
                self._delayed_list.append(delayed_zarr)
            else:
                ds.to_zarr(
                    store=group_fspath.to_zarr_store(),
                    group=eo_obj.name,
                    encoding=encoding,
                    **self._write_zarr_kwargs,
                )
            ds.close()
        except Exception as err:
            raise StoreWriteFailure(f"{err}")

        # recursiverly write sub_groups
        for _, sub_group in eo_obj.groups:
            sub_group_path = group_fspath / eo_obj.name
            self._write_eog(sub_group_path, sub_group)

    def __setitem__(self, __key: str, __value: EOObject) -> None:
        """
        Writes and EOProduct/EOGroup to disk

        Parameters
        ----------
        __key: str
            group path inside the product
        __value: EOObject
            EOObject to be written

        Raises
        -------
        StoreWriteFailure
        """
        self.check_is_opened()

        if self._mode not in [OpeningMode.CREATE, OpeningMode.CREATE_OVERWRITE]:
            warn(
                f"Functionality available only in mode: {OpeningMode.CREATE} not it current mode: {self._mode}",
                EOZarrStoreWarning,
            )
            return

        self._delayed_list = []
        if isinstance(__value, EOProduct):
            if __key == "":
                product_name = __value.get_default_file_name_no_extension()
                product_name_with_extension = product_name + self.EXTENSION
                group_fspath: AnyPath = self.url / product_name_with_extension

                if self._mode == OpeningMode.CREATE:
                    if self.guess_can_read(group_fspath) or group_fspath.basename == "zarr.storage.Store":
                        raise EOStoreProductAlreadyExistsError(
                            f"Product {group_fspath} already exists and {self._mode} mode doesn't allow overwriting",
                        )
                if group_fspath.exists():
                    group_fspath.rm(recursive=True)
                group_fspath.mkdir()
            else:
                product_name_with_extension = __key + self.EXTENSION
                group_fspath = self.url / product_name_with_extension
                if self._mode == OpeningMode.CREATE:
                    if self.guess_can_read(group_fspath) or group_fspath.basename == "zarr.storage.Store":
                        raise EOStoreProductAlreadyExistsError(
                            f"Product {group_fspath} already exists and {self._mode} mode doesn't allow overwriting",
                        )
                if group_fspath.exists():
                    group_fspath.rm(recursive=True)
                group_fspath.mkdir()
            self._write_eog(group_fspath, __value)
        elif isinstance(__value, EOGroup):
            if __key != "":
                group_fspath = self.url / __key
            else:
                group_fspath = self.url
            self._write_eog(group_fspath, __value)
        else:
            warn("Only EOProducts and EOGroups can be written", EOZarrStoreWarning)

        if self._delayed_writing:
            compute(self._delayed_list)
            self._delayed_list = []

    def _zgroup_exists(self, path: str) -> bool:
        """
        Check if the path has a file .zgroup

        Parameters
        ----------
        path: Path
            path inside the product

        Returns
        -------
        bool
        """
        zgroup_fspath: AnyPath = self.url / path / ".zgroup"
        if zgroup_fspath.exists():
            return True
        else:
            return False

    def is_group(self, path: str) -> bool:
        """
        Check if the path coresponds to an EOGroup

        Parameters
        ----------
        path: Path
            path inside the product

        Returns
        -------
        bool
        """
        self.check_is_opened()

        if self._mode != OpeningMode.OPEN:
            warn(
                f"Functionality available only in mode: {OpeningMode.OPEN} not it current mode: {self._mode}",
                EOZarrStoreWarning,
            )
            return False

        if self._zgroup_exists(path):
            return True
        else:
            return False

    def is_variable(self, path: str) -> bool:
        """
        Check if the path coresponds to an EOVariable

        Parameters
        ----------
        path: Path
            path inside the product

        Returns
        -------
        bool
        """
        self.check_is_opened()

        if self._mode != OpeningMode.OPEN:
            warn(
                f"Functionality available only in mode: {OpeningMode.OPEN} not it current mode: {self._mode}",
                EOZarrStoreWarning,
            )
            return False

        if not self._zgroup_exists(path):
            return True
        else:
            return False

    # docstr-coverage: inherited
    def iter(self, path: str = "") -> Iterator[str]:
        self.check_is_opened()
        """No functionality"""
        yield ""

    # docstr-coverage: inherited
    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any]) -> None:
        """No functionality"""
        return super().write_attrs(group_path, attrs)

    # docstr-coverage: inherited
    def __len__(self) -> int:
        self.check_is_opened()
        """No functionality"""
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
        if url.path.endswith((".zarr", ".zarr.zip")):
            return True

        return False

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

        if path_obj.exists() is True:
            return True
        else:
            return False
