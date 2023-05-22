import os
import pathlib
from collections.abc import MutableMapping
from typing import TYPE_CHECKING, Any, Dict, Iterator, Optional

import fsspec
from netCDF4 import Dataset

from eopf.accessor import EOAccessor, EOAccessorFactory
from eopf.formatting import formatable_method
from eopf.formatting.factory import reverse_formatable_method, unformatable_method
from eopf.logging import EOLogFactory
from eopf.product.utils import decode_all_attrs
from eopf.store.netcdf import EONetCDFStore

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.eo_object import EOObject


@EOAccessorFactory.register_accessor("netcdf")
class EONetCDFAccessor(EOAccessor):
    """
    Store representation to access NetCDF format of the given URL.

    Parameters
    ----------
    url: str
        path url or the target store

    Attributes
    ----------
    url: str
        path url or the target store
    compression: integer
        Select compression algorithm
    complevel: int [1-9]
        level of the compression
    shuffle: bool
        enable/disable hdf5 shuffle
    """

    # docstr-coverage: inherited
    def __init__(self, url: str) -> None:
        super().__init__(url)
        self._sub_store: Optional[EONetCDFStore] = EONetCDFStore(url=url)

    # docstr-coverage: inherited
    @unformatable_method()
    def __delitem__(self, key: str) -> None:
        if self._sub_store is not None:
            del self._sub_store

    # docstr-coverage: inherited
    @formatable_method()
    def __getitem__(self, key: str) -> "EOObject":
        item = self._sub_store[key]
        item.attrs.update(decode_all_attrs(item.attrs))
        return item

    # docstr-coverage: inherited
    @reverse_formatable_method()
    def __setitem__(self, key: str, value: "EOObject") -> None:
        self._sub_store[key] = value

    # docstr-coverage: inherited
    def __len__(self) -> int:
        return len(self._sub_store)

    # docstr-coverage: inherited
    def close(self) -> None:
        self._sub_store.close()
        self._sub_store = None
        super().close()

    # docstr-coverage: inherited
    def open(self, mode: str = "r", **kwargs: Any) -> None:
        self._sub_store.open(mode, **kwargs)
        super().open(mode)

    # docstr-coverage: inherited
    @unformatable_method()
    def is_group(self, path: str) -> bool:
        return self._sub_store.is_group(path)

    # docstr-coverage: inherited
    @unformatable_method()
    def is_variable(self, path: str) -> bool:
        return self._sub_store.is_variable(path)

    # docstr-coverage: inherited
    @unformatable_method()
    def iter(self, path: str) -> Iterator[str]:
        return self._sub_store.iter(path)

    # docstr-coverage: inherited
    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        return self._sub_store.write_attrs(group_path, attrs)

    # docstr-coverage: inherited
    @staticmethod
    def guess_can_read(file_path: str) -> bool:
        return pathlib.Path(file_path).suffix in [".nc"]


@EOAccessorFactory.register_accessor("netcdf-dimension")
class EONetCDFDimensionAccessor(EOAccessor):
    """
    Store representation to access NetCDF format of the given URL.

    Parameters
    ----------
    url: str
        path url or the target store

    Attributes
    ----------
    url: str
        path url or the target store
    """

    # docstr-coverage: inherited
    def __init__(self, url: str) -> None:
        super().__init__(url)
        self._ds: Dataset

    # docstr-coverage: inherited
    @formatable_method()
    def __getitem__(self, key: str) -> "EOObject":
        from eopf.product import EOVariable

        if key in self._ds.dimensions:
            dim = self._ds.dimensions[key]
            eov_dim = EOVariable(name=dim.name, data=[x for x in range(dim.size)])
            return eov_dim
        else:
            raise KeyError(key)

    # docstr-coverage: inherited
    def __len__(self) -> int:
        return len(self._ds.dimensions)

    # docstr-coverage: inherited
    def close(self) -> None:
        super().close()
        self._ds.close()
        self._ds = None

    # docstr-coverage: inherited
    def open(self, mode: str = "r", **kwargs: Any) -> None:
        if mode != "r":
            return
            # raise NotImplementedError

        super().open(mode)

        # Get a local url to a read only local cache of the s3 file.
        if self.url.startswith("s3:"):
            storage_options = kwargs.pop("storage_options", dict())
            self.url = fsspec.open_local(
                "filecache::" + self.url,
                mode=mode,
                s3=storage_options,
                filecache={"cache_storage": "TMP"},
            )

        # open the netCDF dataset contained in the file
        self._ds = Dataset(self.url, mode="r")

    # docstr-coverage: inherited
    @unformatable_method()
    def is_group(self, path: str) -> bool:
        return False

    # docstr-coverage: inherited
    @unformatable_method()
    def is_variable(self, path: str) -> bool:
        return True

    # docstr-coverage: inherited
    @unformatable_method()
    def iter(self, path: str) -> Iterator[str]:
        return iter(self._ds.dimensions)

    # docstr-coverage: inherited
    @staticmethod
    def guess_can_read(file_path: str) -> bool:
        """Determines if a given file path can be read with the current store

        Parameters
        ----------
        file_path: str
            Path to netCDF4 file
        Return
        ------
        Boolean
        """
        return False  # We don't want this store to be our default netcdf store.

    # docstr-coverage: inherited
    @reverse_formatable_method()
    def __setitem__(self, key: str, value: "EOObject") -> None:
        # FIXME this should be removed and safe store should not check write mode for writing
        return

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        raise NotImplementedError()


@EOAccessorFactory.register_accessor("NcToAttr")
class EONetCDFDAttrAccessor(EOAccessor):
    """
    Store representation to access NetCDF format of the given URL.

    Parameters
    ----------
    url: str
        path url or the target store

    Attributes
    ----------
    url: str
        path url or the target store
    """

    # if present then path in the attrs dict should be
    # parsed with this accessor
    NETCDF_PATH_INDETIFIER = ".nc:"

    # docstr-coverage: inherited
    def __init__(self, url: str) -> None:
        super().__init__(url)
        # the outpute dict should only contain the keys retrieved
        # by the current accessor
        self.nc_attrs: Dict[str, Any] = dict()
        self._LOGGER = EOLogFactory().get_log()

    def _parse_attr_dict(self, attrs_mapping: Dict[str, Any]) -> None:
        from eopf.formatting import EOFormatterFactory

        # loop over the attrs defined in the mapping
        for k in attrs_mapping:
            # identify just the paths that should be reconverd from netcdf files
            if isinstance(attrs_mapping[k], str) and self.NETCDF_PATH_INDETIFIER in attrs_mapping[k]:
                # check if any formatter is applied
                formatter_name, formatter, mapping_path = EOFormatterFactory().get_formatter(attrs_mapping[k])
                # retrieve the data
                file, var = mapping_path.split(":")
                file_path = os.path.join(self.url, file)
                ds = Dataset(file_path, mode="r")
                if var in ds.variables:
                    if isinstance(ds[var][0], str):
                        data = ds[var][0]
                    else:
                        data = ds[var][0].tolist()
                    ds.close()
                    # apply formatter if needed
                    if formatter_name is not None and formatter is not None:
                        self.nc_attrs[k] = formatter.format(data)
                    else:
                        self.nc_attrs[k] = data
                else:
                    self._LOGGER.debug(f"Can not find {var} in {file_path}")

    # docstr-coverage: inherited
    @unformatable_method()
    def __getitem__(self, key: str) -> "EOObject":
        from eopf.product import EOGroup

        self._parse_attr_dict(self._attrs_mapping)
        eog: EOGroup = EOGroup("product_metadata", attrs=self.nc_attrs)
        return eog

    # docstr-coverage: inherited
    def __len__(self) -> int:
        return len(self.nc_attrs)

    # docstr-coverage: inherited
    def close(self) -> None:
        super().close()

    # docstr-coverage: inherited
    def open(self, mode: str = "r", **kwargs: Any) -> None:
        if mode != "r":
            return
            # raise NotImplementedError

        # the mapping kwarg identifies the dictionary of attrs to be parsed
        if "mapping" in kwargs:
            self._attrs_mapping = kwargs["mapping"]
        else:
            raise KeyError("Missing attribute mapping")

        # Get a local url to a read only local cache of the s3 file.
        if self.url.startswith("s3:"):
            storage_options = kwargs.pop("storage_options", dict())
            self.url = fsspec.open_local(
                "filecache::" + self.url,
                mode=mode,
                s3=storage_options,
                filecache={"cache_storage": "TMP"},
            )

        super().open(mode)

    # docstr-coverage: inherited
    @unformatable_method()
    def is_group(self, path: str) -> bool:
        return True

    # docstr-coverage: inherited
    @unformatable_method()
    def is_variable(self, path: str) -> bool:
        return False

    # docstr-coverage: inherited
    @unformatable_method()
    def iter(self, path: str) -> Iterator[str]:
        return iter([])

    # docstr-coverage: inherited
    @staticmethod
    def guess_can_read(file_path: str) -> bool:
        """Determines if a given file path can be read with the current store

        Parameters
        ----------
        file_path: str
            Path to netCDF4 file
        Return
        ------
        Boolean
        """
        return False  # We don't want this store to be our default netcdf store.

    # docstr-coverage: inherited
    @reverse_formatable_method()
    def __setitem__(self, key: str, value: "EOObject") -> None:
        # FIXME this should be removed and safe store should not check write mode for writing
        return

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        # FIXME this should be removed and safe store should not check write mode for writing
        return
