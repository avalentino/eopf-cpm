import os
import pathlib
from typing import (
    TYPE_CHECKING,
    Any,
    Iterable,
    Iterator,
    KeysView,
    MutableMapping,
    Optional,
    cast,
)

import xarray as xr

from eopf.accessor import EOAccessorFactory
from eopf.accessor.abstract import EOReadOnlyAccessor
from eopf.common.constants import OpeningMode
from eopf.exceptions import AccessorNotOpenError
from eopf.product import EOVariable
from eopf.product.eo_group import EOGroup
from eopf.product.utils import downsplit_eo_path

if TYPE_CHECKING:  # pragma: no cover
    from eopf.accessor.abstract import EOAccessor
    from eopf.product.eo_object import EOObject


@EOAccessorFactory.register_accessor("grib")
class EOGribAccessor(EOReadOnlyAccessor):
    _DATA_KEY = "values"
    _COORDINATE_0_KEY = "distinctLatitudes"
    _COORDINATE_1_KEY = "distinctLongitudes"

    def __init__(self, url: str, **kwargs: Any) -> None:
        url = os.path.expanduser(url)
        super().__init__(url, **kwargs)
        # open is the file reader class.
        self._ds: Optional[xr.Dataset] = None

    def open(self, mode: OpeningMode = OpeningMode.OPEN, **kwargs: Any) -> "EOAccessor":
        super().open(mode, **kwargs)
        # open is a class (constructor).
        if "mask_apply" in kwargs:
            kwargs.pop("mask_apply")
        if "scale_apply" in kwargs:
            kwargs.pop("scale_apply")
        self._ds = xr.open_dataset(self.url, engine="cfgrib", **kwargs)
        return self

    def close(self) -> None:
        if self._ds is None:
            raise AccessorNotOpenError("Store must be open before access to it")
        super().close()
        self._ds.close()
        self._ds = None

    def is_group(self, path: str) -> bool:
        if self._ds is None:
            raise AccessorNotOpenError("Store must be open before access to it")
        return path in ["", "/", "coordinates", "/coordinates", "coordinates/", "/coordinates/"]

    def is_variable(self, path: str) -> bool:
        if self._ds is None:
            raise AccessorNotOpenError("Store must be open before access to it")
        group, sub_path = downsplit_eo_path(path)
        if group == "coordinates":
            return sub_path in self._ds.coords
        return path in self._ds

    def iter(self, path: str) -> Iterator[str]:
        if self._ds is None:
            raise AccessorNotOpenError("Store must be open before access to it")
        keys: Iterable[str]
        if path in ["", "/"]:
            keys = ["coordinates", *cast(KeysView[str], self._ds.keys())]
        elif path in ["coordinates", "/coordinates", "coordinates/", "/coordinates/"]:
            keys = cast(KeysView[str], self._ds.coords.keys())
        else:
            raise KeyError(f"key {path} not exist")
        return iter(keys)

    def __getitem__(self, key: str) -> "EOObject":
        if self._ds is None:
            raise AccessorNotOpenError("Store must be open before access to it")

        if self.is_group(key):
            return EOGroup()
        if not self.is_variable(key):
            raise KeyError(f"{key} not found in {self.url}")
        group, sub_path = downsplit_eo_path(key)
        if group == "coordinates":
            data = self._ds.coords[sub_path]
        else:
            data = self._ds[key]
        return EOVariable(data=data)

    def __setitem__(self, key: str, value: "EOObject") -> None:
        raise NotImplementedError()

    def __len__(self) -> int:
        if self._ds is None:
            raise AccessorNotOpenError("Store must be open before access to it")
        # We have one group (coordinates).
        return 1 + len(self._ds)

    @staticmethod
    def guess_can_read(file_path: str) -> bool:
        return pathlib.Path(file_path).suffix in [".grib"]

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        raise NotImplementedError()
