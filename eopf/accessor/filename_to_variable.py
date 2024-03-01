import datetime
import re
from glob import glob
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterator, MutableMapping, NamedTuple, Optional

import fsspec

from eopf.accessor import EOAccessor, EOAccessorFactory
from eopf.common.constants import OpeningMode
from eopf.exceptions import AccessorNotOpenError
from eopf.exceptions.errors import AccessorInvalidRequestError
from eopf.product.eo_variable import EOVariable

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.eo_object import EOObject


class FilePart(NamedTuple):
    """Data class to aggregate file information for :obj:`FilenameToVariableAccessor`"""

    value: int
    start_time: datetime.datetime
    end_time: datetime.datetime

    @classmethod
    def from_string(cls, string: str) -> "FilePart":
        """Create instance of FilePart from the filename as a string"""
        time_format = "%Y%m%dt%H%M%S"
        times = re.findall(
            r"[\d]+t[\d]+",
            string,
        )
        file_type_str = string.split("-")[1]
        value = int(file_type_str[-1]) if len(file_type_str) == 3 else 0
        if len(times) != 2:
            raise ValueError(f"{times} from {string} does not contain two times")
        return cls(
            value,
            datetime.datetime.strptime(times[0], time_format),
            datetime.datetime.strptime(times[1], time_format),
        )


# MB: filenames of a wave mode product have several files in the measurements directory.
# (I though that we have that with image mode already, but it seems this is not true.)
# The information on the sub-swath is the second element of the file name.
# Some are wv1, others are wv2. For an imaging mode the file name contains either iw or ew in this position.
# The filename_to_subswath accessor shall translate the file name into a variable with a
# dimension that is the number of files and with values 0, 1 or 2 depending on the file name of the respective file.
# The accessor shall sort the files by time.


@EOAccessorFactory.register_accessor("filename_to_subswath")
class FilenameToVariableAccessor(EOAccessor):
    """Convert Filename in measurement of legacy product to a specific variable"""

    _fsmap: Optional[fsspec.FSMap] = None

    def open(
        self,
        mode: OpeningMode = OpeningMode.OPEN,
        storage_options: dict[str, Any] = {},
        **kwargs: Any,
    ) -> "EOAccessor":
        super().open(mode, **kwargs)
        self._fsmap = fsspec.get_mapper(self.url, **storage_options)
        return self

    def close(self) -> None:
        super().close()
        self._fsmap = None

    def __getitem__(self, key: str) -> "EOObject":
        self.check_node(key)

        files = (f.rpartition("/")[-1] for f in self._fsmap.keys())  # type: ignore[union-attr]
        files_infos = map(FilePart.from_string, files)
        data = [d.value for d in sorted(files_infos, key=lambda x: x.start_time)]
        dim = len(data)
        return EOVariable(data=data, dims=(str(dim),))

    def __len__(self) -> int:
        return 0

    def __delitem__(self, key: str) -> None:
        raise NotImplementedError()

    def __setitem__(self, key: str, value: "EOObject") -> None:
        raise NotImplementedError()

    def iter(self, path: str) -> Iterator[str]:
        self.check_node(path)
        return iter([])

    def is_group(self, path: str) -> bool:
        self.check_node(path)
        return False

    def is_variable(self, path: str) -> bool:
        self.check_node(path)
        return True

    def check_node(self, path: str) -> None:
        if self._fsmap is None:
            raise AccessorNotOpenError()
        if path not in ["", self._fsmap.fs.sep]:
            raise AccessorInvalidRequestError(f"No {path} available in {self.url}")

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        raise NotImplementedError()


@EOAccessorFactory.register_accessor("path_to_attr")
class PathToAttrAccessor(EOAccessor):
    """Return granule name of S2 L0 products"""

    _fsmap: Optional[fsspec.FSMap] = None

    def __init__(self, url: str, **kwargs: Any):
        super().__init__(url, **kwargs)

    def open(
        self,
        mode: OpeningMode = OpeningMode.OPEN,
        storage_options: dict[str, Any] = {},
        **kwargs: Any,
    ) -> "EOAccessor":
        super().open(mode, **kwargs)
        self._fsmap = fsspec.get_mapper(self.url, **storage_options)
        return self

    def close(self) -> None:
        super().close()
        self._fsmap = None

    def __getitem__(self, key: str) -> "EOObject":
        from eopf.product import EOGroup

        self._check_node(key)

        if "GRANULE" in self.url:
            # sentinel 2 granule folder
            group_name = "granule"
        elif "DATASTRIP" in self.url:
            # sentinel 2 datastrip folder
            group_name = "datastrip"
        elif "measurement" in self.url:
            # sentinel 1 level 2 measurement dataset
            group_name = "dataset"
        else:
            raise KeyError(f"No group found for {self.url}")

        if len(glob(self.url)) == 0:
            raise FileNotFoundError(f"No files found in {self.url}")
        path_name = str(Path(sorted(glob(self.url))[0]).name)
        return EOGroup(group_name, attrs={group_name: path_name})

    def __delitem__(self, key: str) -> None:
        raise NotImplementedError()

    def __setitem__(self, key: str, value: "EOObject") -> None:
        raise NotImplementedError()

    def __len__(self) -> int:
        return 0

    def iter(self, path: str) -> Iterator[str]:
        self._check_node(path)
        return iter([])

    def is_group(self, path: str) -> bool:
        self._check_node(path)
        return False

    def is_variable(self, path: str) -> bool:
        self._check_node(path)
        return True

    def _check_node(self, path: str) -> None:
        if self._fsmap is None:
            raise AccessorNotOpenError()
        if path not in ["", self._fsmap.fs.sep]:
            raise AccessorInvalidRequestError(f"No {path} available in {self.url}")

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        # this a read-only accessor
        pass
