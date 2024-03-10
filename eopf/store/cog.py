import os
import pathlib
import warnings
from collections.abc import MutableMapping
from json import loads
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Any,
    Dict,
    Iterator,
    List,
    Optional,
    Tuple,
    Union,
    cast,
)

import boto3
import fsspec
import rasterio
import rio_cogeo
import rioxarray
import xarray
from rasterio.session import AWSSession

from eopf.common import file_utils, path_utils
from eopf.common.constants import OpeningMode
from eopf.exceptions import StoreNotOpenError
from eopf.exceptions.errors import EOCogStoreInvalidPathError, EOStoreException
from eopf.product.utils import decode_all_attrs, encode_all_attrs
from eopf.store import EOProductStore, StorageStatus
from eopf.store.netcdf import EONetCDFStore
from eopf.store.store_factory import EOStoreFactory

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product import EOVariable
    from eopf.product.eo_object import EOObject

# since the cog store is non product specific, many variable do not have a geo-reference
# hence we filter out NotGeoreferencedWarning warnings
warnings.filterwarnings("ignore", category=rasterio.errors.NotGeoreferencedWarning)


@EOStoreFactory.register_store("cogs")
class EOCogStore(EOProductStore):
    URL_VALIDITY_DESCRIPTION = "Folder with .cog or .cog.zip extension"
    PRODUCT_VALIDITY_DESCRIPTION = "Folder with .cog extension of file with .cog.zip extension"
    EXTENSION = ".cog"

    # Wrapper class
    ATTRIBUTES_FILE_NAME = "attrs.json"

    def __init__(self, url: str, *args: Any, **kwargs: Any) -> None:
        super().__init__(url, *args, **kwargs)
        self._sub_store: Optional[Union["EOCogStoreLOCAL", "EOCogStoreCloud"]] = None

    def open(self, mode: OpeningMode = OpeningMode.OPEN, **kwargs: Any) -> "EOProductStore":
        # Use wrapper-class if target path is an S3, otherwise, use normal CogStore
        if self.url.startswith("s3:") or self.url.startswith("zip::s3:"):
            self._sub_store = self._open_cloud(mode, **kwargs)
        else:
            self._sub_store = self._open_local(mode, **kwargs)
        super().open(mode)
        return self

    def close(self) -> None:
        """Close the store"""
        if self._status != StorageStatus.CLOSE and self._sub_store is not None:
            self._sub_store.close()
        super().close()

    def _open_local(self, mode: OpeningMode = OpeningMode.OPEN, **kwargs: Any) -> "EOCogStoreLOCAL":
        sub_store = EOCogStoreLOCAL(self.url)
        sub_store.open(mode, **kwargs)
        return sub_store

    def _open_cloud(self, mode: OpeningMode = OpeningMode.OPEN, **kwargs: Any) -> "EOCogStoreCloud":
        sub_store = EOCogStoreCloud(self.url)
        sub_store.open(mode, **kwargs)
        return sub_store

    def is_group(self, path: str) -> bool:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._sub_store is not None:
            return self._sub_store.is_group(path)
        else:
            raise EOStoreException("Error on store : sub store is None")

    def is_variable(self, path: str) -> bool:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._sub_store is not None:
            return self._sub_store.is_variable(path)
        else:
            raise EOStoreException("Error on store : sub store is None")

    def __len__(self) -> int:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._sub_store is not None:
            return len(self._sub_store)
        else:
            raise EOStoreException("Error on store : sub store is None")

    def iter(self, path: str) -> Iterator[str]:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        # Return sub_accessor iter if it's register_requested_parameter
        if self._sub_store is not None:
            yield from self._sub_store.iter(path)
            return
        else:
            raise EOStoreException("Error on store : sub store is None")

    def write_attrs(self, group_path: str, attrs: Any = ...) -> None:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._sub_store is not None:
            return self._sub_store.write_attrs(group_path, attrs)
        else:
            raise EOStoreException("Error on store : sub store is None")

    def __getitem__(self, key: str) -> "EOObject":
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._sub_store is not None:
            return self._sub_store[key]
        else:
            raise EOStoreException("Error on store : sub store is None")

    def __setitem__(self, key: str, value: "EOObject") -> None:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if key.startswith("/"):
            key = key[1:]
        if self._sub_store is not None:
            if not self._sub_store._reconversion_attrs and self._reconversion_attrs:
                self._sub_store._reconversion_attrs = self._reconversion_attrs
            self._sub_store[key] = value

    def __delitem__(self, key: str) -> None:
        pass

    # docstr-coverage: inherited
    @staticmethod
    def guess_can_read(file_path: str, storage_options: Optional[dict[str, Any]] = None) -> bool:
        tmp_path: Path = pathlib.Path(file_path)
        if EOCogStore.is_valid_url(file_path):
            dict_storage = dict()
            if storage_options:
                dict_storage = storage_options
            if not file_utils.exists(file_path, **dict_storage):
                return False
            if tmp_path.suffix == ".zip":
                if not file_utils.is_file(file_path, **dict_storage):
                    return False
            else:
                if not file_utils.is_dir(file_path, **dict_storage):
                    return False
        else:
            return False
        # No reason found not to be able to read it
        return True

    @staticmethod
    def is_valid_url(file_path: str) -> bool:
        tmp_path: Path = pathlib.Path(file_path)
        return tmp_path.suffixes is not None and ".cog" in tmp_path.suffixes and tmp_path.suffix in [".cog", ".zip"]

    @staticmethod
    def _guess_can_read_files(file_path: str) -> bool:
        return pathlib.Path(file_path).suffix in [".nc", ".cog", ".tif"]

    def read_attrs(self, dir_path: Path) -> dict[str, Any]:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._sub_store is not None:
            return self._sub_store.read_attrs(dir_path)
        else:
            raise EOStoreException("Error on store : sub store is None")


class EOCogStoreCloud(EOProductStore):
    URL_VALIDITY_DESCRIPTION = "filename with .cog or .cog.zip extension"
    PRODUCT_VALIDITY_DESCRIPTION = "Folder with .cog extension of file with .cog.zip extension"
    EXTENSION = ".cog"
    # Wrapper class
    ATTRIBUTES_FILE_NAME = "attrs.json"

    def __init__(self, url: str) -> None:
        super().__init__(url)
        self._url_stripped: Optional[str] = None
        self._raster_env: Optional[rasterio.env.Env] = None
        self._session: Optional[boto3.session.Session] = None
        self._storage_options: Dict[str, Any] = {}
        self._fsspec_handle: Optional[fsspec.core.OpenFile] = None
        self._is_zip = False
        self._mapper: Optional[fsspec.mapping.FSMap] = None

    def open(self, mode: OpeningMode = OpeningMode.OPEN, **kwargs: Any) -> EOProductStore:
        # Use wrapper-class if target path is an S3, otherwise, use normal CogStore
        self._storage_options = kwargs.pop("storage_options", dict())
        # To be fixed, bypass to eop.load_file() error when endpoint does not contain https
        new_endpoint = self._storage_options["client_kwargs"]["endpoint_url"].replace("https://", "")
        local_cfg = dict(
            key=self._storage_options["key"],
            secret=self._storage_options["secret"],
            client_kwargs=dict(
                endpoint_url=new_endpoint,
                region_name=self._storage_options["client_kwargs"]["region_name"],
            ),
            use_ssl=False,
        )

        # Initialize s3 session
        self._session = boto3.Session(
            aws_access_key_id=local_cfg["key"],
            aws_secret_access_key=local_cfg["secret"],
            region_name=local_cfg["client_kwargs"]["region_name"],
        )
        self._raster_env = rasterio.Env(
            AWSSession(self._session, endpoint_url=local_cfg["client_kwargs"]["endpoint_url"]),
            AWS_VIRTUAL_HOSTING="False",
        )
        if mode == OpeningMode.OPEN:
            if not file_utils.exists(self.url, **self._storage_options):
                raise FileNotFoundError(f"File {self.url} not Found")

        # Load URL, according to target, Standard or ZIP
        if self.url.startswith("zip"):
            # for ZIP, opened with a dict(s3=credentials)
            self._url_stripped = self.url.replace("zip::", "")
            self._fsspec_handle = fsspec.open(
                self.url,
                mode.value.file_opening_mode,
                s3=self._storage_options,
                use_ssl=False,
            )
            self._is_zip = True
        else:
            # For standard storage, opened with a hasable dict.
            self._fsspec_handle = fsspec.open(
                self.url,
                mode.value.file_opening_mode,
                **self._storage_options,
                use_ssl=False,
            )
        # Get mapper
        self._mapper = self._fsspec_handle.fs.get_mapper(self._fsspec_handle.path)
        super().open(mode)
        return self

    def close(self) -> None:
        if self.status == StorageStatus.OPEN:
            if self._fsspec_handle is not None and self._mapper is not None:
                self._mapper.clear()
                self._mapper.fs = None
                self._mapper = None
                self._fsspec_handle.close()
                del self._fsspec_handle
                self._fsspec_handle = None
            self._mapper = None
            self._fsspec_handle = None
            self._raster_env = None
            self._session = None

        super().close()

    def is_group(self, path: str) -> bool:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")

        if self._is_zip and self._mapper is not None:
            # Check if path is a directory inside ZIP
            return self._mapper.fs.isdir(path)
        # Compose ful path and check if it is a directory
        if self._fsspec_handle is not None:
            group_path = self._fsspec_handle.path + self.sep + path
            return self._fsspec_handle.fs.isdir(group_path)
        else:
            raise EOStoreException("Error on store : fsspec handle is None")

    def is_variable(self, path: str) -> bool:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")

        if self._is_zip and self._mapper is not None:
            # Check if (non composed) key is found inside ZIP file
            # tbd? return path in self.mapper.keys()
            for extension in [".cog", ".nc", ".tif"]:
                if self._mapper.fs.isfile(path_utils.add_extension(path, extension)):
                    return True
            return False
        if self._fsspec_handle is not None:
            # For standard S3, compose full path, and check if it's a file
            file_path = self._fsspec_handle.path + self.sep + path
            return self._fsspec_handle.fs.isfile(file_path)
        else:
            raise EOStoreException("Error on store : fsspec handle is None")

    def __len__(self) -> int:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        return sum(1 for _ in self.iter(""))

    def iter(self, path: str) -> Iterator[str]:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._mapper is None:
            raise EOStoreException("Error on store : fsspec handle is None")
        # Compose key for top level group (should work for zip also)
        if self._is_zip:
            if path in ["", "/"]:
                path = "*"
            else:
                path = f"{path}/*"
        else:
            if path in ["", "/"]:
                path = f"{self._mapper.root}/*"
            else:
                path = f"{self._mapper.root}{path}/*"

        for item in self._mapper.fs.glob(path):
            if self._mapper.fs.isdir(item) or self._guess_can_read_files(item):
                item = item.removesuffix(self.sep)
                # Remove file extension
                for extension in [".cog", ".nc", ".tif"]:
                    item = item.removesuffix(extension)
                yield item.split(self.sep)[-1]

    def write_attrs(self, group_path: str, attrs: Any = ...) -> None:
        raise NotImplementedError("Not implemented on Cloud version")

    def __getitem__(self, key: str) -> "EOObject":
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if not self._is_zip:
            return self._standard_getitem(key)
        else:
            return self._zip_getitem(key)

    def _standard_getitem(self, key: str) -> "EOObject":
        # Standard S3 Storage, directory hierarchy
        from eopf.product import EOGroup, EOVariable

        if self._mapper is None:
            raise EOStoreException("Error on store : fsspec handle is None")

        if key in ["", "/"]:
            return EOGroup(attrs=self.read_attrs(Path(key)))
        # Remove // if needed and compose full path (mapper.root + key)
        key = key.removeprefix("//")
        key_path = f"{self._mapper.root}/{key}"
        # Return attributes if key is path to directory (group)
        if self.is_group(key):
            return EOGroup(attrs=self.read_attrs(Path(key)))
        # If key is path to .nc or .cog file, build data and return EOV
        # guess_can_read() is needed since key can be <<group/variable>> or <<group/variable.cog>>
        if self._guess_can_read_files(key_path):
            if self.is_variable(key):
                var_name, var_data = self.read_eov(key)
                return EOVariable(var_name, data=var_data)
        else:
            # If cannot be read, try to append a accepted extension, and check if file exist
            for suffix in [".nc", ".cog", ".tif"]:
                if self.is_variable(key + suffix):
                    # If composed variable path is found, build data and return EOV
                    var_name, var_data = self.read_eov(key + suffix)
                    return EOVariable(var_name, data=var_data)
        raise KeyError(f"{key_path} not found!")

    def _zip_getitem(self, key: str) -> "EOObject":
        from eopf.product import EOGroup, EOVariable

        if self._mapper is None:
            raise EOStoreException("Error on store : fsspec handle is None")

        # ZIPed target
        # For top level or directories, return attributes
        if key in ["", "/"] or self._mapper.fs.isdir(key):
            return EOGroup(attrs=self.read_attrs(Path(key)))
        # if key is in mapper, build data and return EOV
        for suffix in [".nc", ".cog", ".tif"]:
            if key + suffix in self._mapper.keys():
                var_name, var_data = self.read_eov(key + suffix)
                return EOVariable(var_name, data=var_data)
        raise KeyError(f"{key} not found!")

    def __setitem__(self, key: str, value: "EOObject") -> None:
        raise NotImplementedError

    def __delitem__(self, key: str) -> None:
        raise NotImplementedError

    # docstr-coverage: inherited
    @staticmethod
    def guess_can_read(file_path: str, storage_options: Optional[dict[str, Any]] = None) -> bool:
        tmp_path: Path = pathlib.Path(file_path)
        if EOCogStoreCloud.is_valid_url(file_path):
            dict_storage = dict()
            if storage_options:
                dict_storage = storage_options
            if not file_utils.exists(file_path, **dict_storage):
                return False
            if tmp_path.suffix == ".zip":
                if not file_utils.is_file(file_path, **dict_storage):
                    return False
            else:
                if not file_utils.is_dir(file_path, **dict_storage):
                    return False
        else:
            return False
        # No reason found not to be able to read it
        return True

    @staticmethod
    def is_valid_url(file_path: str) -> bool:
        tmp_path = pathlib.Path(file_path)
        return tmp_path.suffixes is not None and ".cog" in tmp_path.suffixes and tmp_path.suffix in [".cog", ".zip"]

    @staticmethod
    def _guess_can_read_files(file_path: str) -> bool:
        return pathlib.Path(file_path).suffix in [".nc", ".cog", ".tif"]

    def read_attrs(self, dir_path: Path) -> dict[str, Any]:
        if self._mapper is None:
            raise EOStoreException("Error on store : fsspec handle is None")
        import json

        # if path/attrs.json is file, read and return it as a dict, else return an empty dict
        if self._mapper.fs.isfile(os.path.join(dir_path, EOCogStore.ATTRIBUTES_FILE_NAME)):
            return json.loads(self._mapper[EOCogStore.ATTRIBUTES_FILE_NAME])
        else:
            return {}

    def read_eov(self, path: str) -> tuple[str, Any]:
        # Create variable name by removing extension if exists
        if self._mapper is None or self._raster_env is None:
            raise EOStoreException("Error on store : fsspec/rasterenv handle is None")
        variable_name: Optional[str] = None
        if self._guess_can_read_files(path):
            variable_name = path_utils.remove_specific_extensions(path.split("/")[-1], [".cog", ".nc", ".tif"])
        else:
            # Check if file is cog or netcdf, raise valueError otherwise
            for extension in [".cog", ".nc", ".tif"]:
                if self._mapper.fs.isfile(path_utils.add_extension(path, extension)):
                    variable_name = path.split("/")[-1]
                    path = path_utils.add_extension(path, extension)

        if not variable_name:
            raise EOCogStoreInvalidPathError(f"{path=} is not a valid variable name")

        # Compose fullpath scheme
        if not self._is_zip:
            full_file_path = f"s3://{self._mapper.root}/{path}"
        else:
            full_file_path = f"zip+{self._url_stripped}!{path}"

        with self._raster_env:
            try:
                xarray_data = xarray.open_dataset(full_file_path, engine="rasterio", chunks="auto")
                return variable_name, xarray_data["band"]
            except (ValueError, rasterio.errors.RasterioIOError):
                # Use netcdf for files that cannot be read with xarray
                if not self._is_zip:
                    variable_data: EOObject
                    data = EONetCDFStore(full_file_path)
                    data.open(storage_options=self._storage_options)
                    variable_data = data[variable_name]
                    return variable_name, variable_data
                else:
                    # To be added for zips
                    raise NotImplementedError()


class EOCogStoreLOCAL(EOProductStore):
    """
    Accessor representation to access Raster like jpg2000 or tif.

    Parameters
    ----------
    url: str
        path or url to access
    """

    URL_VALIDITY_DESCRIPTION = "Local filename with .cog or .cog.zip extension"
    PRODUCT_VALIDITY_DESCRIPTION = "Local folder with .cog extension of file with .cog.zip extension"
    EXTENSION = ".cog"
    sep = "/"
    attributes_file_name = "attrs.json"

    def __init__(self, url: str, **kwargs: Any) -> None:
        super().__init__(url)
        self._opened: bool = False
        self._driver: str = "COG"
        self._cog_kwargs: Dict[Any, Any] = {
            "COMPRESS": "DEFLATE",
            "NUM_THREADS": "ALL_CPUS",
            "PREDICTOR": "NO",
            "OVERVIEWS": "NONE",
        }
        self._netCDF4_kwargs: Dict[Any, Any] = {}

    def __getitem__(self, key: str) -> "EOObject":
        """
        This method is used to read EOVariable or EOGroup from Store

        Parameters
        ----------
        key: str
            path

        Raise
        ----------
        StoreNotOpenError, when store is not open
        NotImplementedError, when open mode is not r(ead)

        Return
        ----------
        EOVariable / EOGroup
        """
        from eopf.product import EOVariable
        from eopf.product.eo_object import DIMENSIONS_NAME

        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._mode != OpeningMode.OPEN:
            raise NotImplementedError("Only available in reading mode")

        if key in ["", "/"]:
            key_path = Path(self.url).resolve()
        else:
            # Temporary solution, to be updated / improved with fsspec
            # key_path = Path(self.url).resolve()  /  key.removeprefix(self.sep)
            key_path = Path(f"{self.url}/{key}").resolve()

        # check if key with extension (nc or cog) is file, and return EOV
        # Try EOV and all extensions
        for suffix in [".nc", ".cog", ".tif"]:
            if key_path.with_suffix(suffix).is_file():
                eov_name = key_path.stem
                eov = self.read_eov(key_path.with_suffix(suffix), eov_name)
                existing_dims = eov.attrs.pop(DIMENSIONS_NAME, tuple())
                return EOVariable(eov_name, eov, dims=existing_dims)
        # Read directory and return EOGroup
        if key_path.is_dir():
            return self._read_dir(key_path)

        # KeyError if key is not EOV or EOG
        raise KeyError(f"Given {key_path} was not found!")

    def __iter__(self) -> Iterator[str]:
        """Has no functionality within this store"""
        return self.iter("")

    def __delitem__(self, key: str) -> None:
        raise NotImplementedError

    def __len__(self) -> int:
        """Has no functionality within this store"""
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._mode != OpeningMode.OPEN:
            raise NotImplementedError("Only available in reading mode")
        return sum(1 for _ in self.iter(""))

    def __setitem__(self, key: str, value: "EOObject") -> None:
        """
        This method is used to write an EOObject

        Parameters
        ----------
        key: str
            Path of variable to be written
        value: EOObject
            EOObject data to be written

        Raise
        -----
        StoreNotOpenError, if store is not open
        NotImplementedError, if mode is not w(rite) / value is not EOGroup or EOVariable
        """
        from pathlib import Path

        from eopf.product import EOGroup, EOVariable

        init_path = Path(self.url)

        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._mode != OpeningMode.CREATE and self._mode != OpeningMode.CREATE_OVERWRITE:
            raise NotImplementedError("Only available in writing mode")
        if isinstance(value, EOVariable) or isinstance(value, xarray.DataArray):
            self._write_eov(value, init_path, key)
        elif isinstance(value, EOGroup):
            # if the key starts with / the join will not be carried
            key = key.removeprefix(self.sep)
            output_dir = init_path / key
            if not output_dir.is_dir():
                output_dir.mkdir(parents=True, exist_ok=True)
            # write the attrbutes of the group
            self.write_attrs(str(output_dir), value.attrs)
            # iterate trough all variables of the EOGroup
            # and write each in one file, cog or netCDF4
            for var_name, var_val in value.variables:
                self._write_eov(var_val, output_dir, var_name)
        else:
            raise NotImplementedError()

    # docstr-coverage: inherited
    def close(self) -> None:
        super().close()
        self._opened = False

    # docstr-coverage: inherited
    @property
    def is_erasable(self) -> bool:
        return False

    # docstr-coverage: inherited
    def is_group(self, path: str) -> bool:
        if self.status != StorageStatus.OPEN:
            raise StoreNotOpenError()
        if self._mode != OpeningMode.OPEN:
            raise NotImplementedError("Only available in reading mode")
        path = path.removeprefix(self.sep)
        url_path = Path(self.url).resolve()
        sub_path = url_path / path
        # check if sub_path is a directory
        return sub_path.is_dir()

    # docstr-coverage: inherited
    def is_variable(self, path: str) -> bool:
        if self.status != StorageStatus.OPEN:
            raise StoreNotOpenError()
        # check if it is a file or not
        if self._mode != OpeningMode.OPEN:
            raise NotImplementedError("Only available in reading mode")
        path = path.removeprefix(self.sep)
        url_path = Path(self.url).resolve()
        sub_path = url_path / path
        # check if sub_path is a directory
        return sub_path.is_file()

    # docstr-coverage: inherited
    def iter(self, path: str) -> Iterator[str]:
        if self.status != StorageStatus.OPEN:
            raise StoreNotOpenError()
        # Get the full path of requested iterator
        iter_path = Path(self.url).resolve() / path.removeprefix(self.sep)
        if not iter_path.exists():
            raise FileNotFoundError(f"Path {iter_path} not found in {self.url}")
        for item in os.listdir(iter_path):
            item_path = Path(iter_path / item)
            # check if item is directory or an accepted file (.cog, .nc)
            if item_path.is_dir() or self._guess_can_read_subfile(item):
                # remove suffix to match variable name
                yield item.removesuffix(item_path.suffix)

    # docstr-coverage: inherited
    def open(self, mode: OpeningMode = OpeningMode.OPEN, **kwargs: Any) -> "EOProductStore":
        super().open(mode=mode)

        if self._mode == OpeningMode.CREATE or self._mode == OpeningMode.CREATE_OVERWRITE:
            self._cog_kwargs = kwargs.pop("cog_kwargs", self._cog_kwargs)
            self._netCDF4_kwargs = kwargs.pop("_netCDF4_kwargs", self._netCDF4_kwargs)

        if mode in [OpeningMode.OPEN, OpeningMode.CREATE, OpeningMode.CREATE_OVERWRITE]:
            self._opened = True
        else:
            raise ValueError("Unsuported mode, only OPEN or CREATE")
        # Make sure that URL exists
        if mode == OpeningMode.OPEN and not file_utils.exists(self.url):
            raise FileNotFoundError(f"File {self.url} not found")

        # Create output folder hierarchy if it doesn't exist (Only on write mode)
        if (mode == OpeningMode.CREATE or mode == OpeningMode.CREATE_OVERWRITE) and not os.path.isdir(self.url):
            os.makedirs(self.url, exist_ok=True)

        return self

    # docstr-coverage: inherited
    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any]) -> None:
        from json import dump

        if self.status != StorageStatus.OPEN:
            raise StoreNotOpenError()
        if self._mode != OpeningMode.CREATE and self._mode != OpeningMode.CREATE_OVERWRITE:
            raise NotImplementedError("Only available in writing mode")

        # if there are group attributes write then as json file inside the group
        if attrs:
            init_path = pathlib.Path(self.url).resolve()
            # # the file should be written in the directory representing the group
            if group_path in ["", "/"]:
                attrs_file_path = init_path / self.attributes_file_name
            else:
                attrs_file_path = init_path / group_path.split(self.sep)[-1] / self.attributes_file_name
            # remove file if it already exists
            if attrs_file_path.is_file():
                attrs_file_path.unlink()
            # write the json file
            with open(attrs_file_path, "w") as fp:
                dump(attrs, fp)

    def _dtype_convert(self, value: "EOVariable") -> "EOVariable":
        """
        COG does not support many data types, thus conversions have to be carried to supported data types

        Parameters
        ----------
        value: EOVariable

        Returns
        ---------
        EOVariable
        """
        import numpy as np

        # convert bool and int8 to int16
        if value.dtype in [np.dtype("bool"), np.dtype("int8")]:
            return value.astype(np.int16)
        # convert datetime into unix time float32
        elif value.dtype == np.dtype("datetime64[us]"):
            return value.astype("datetime64[s]").astype(np.int32)
        else:
            return value

    def _write_raster(
        self,
        raster: xarray.core.dataarray.DataArray,
        file_path: pathlib.Path,
        x_dim: str,
        y_dim: str,
        dtype: Any,
    ) -> None:
        """
        This method writes rasters as COG

        Parameters
        ----------
        raster: xarray.core.dataarray.DataArray
            rasterIO dataset
        file_path: pathlib.Path
            Base Path for new COG files
        x_dim: str
            name of the x dimension
        y_dim: str
            name of the y dimension
        dtype: Any
            data type of the raster
        """
        # make sure the dimensions are consistent
        raster.attrs["_ARRAY_DIMENSIONS"] = raster.dims

        # add tif suffix and make sure the path is absolute
        abs_file_path = file_path.with_suffix(".tif").resolve()

        # register_requested_parameter spatial coordinates of the subtracted raster
        raster.rio.set_spatial_dims(x_dim=x_dim, y_dim=y_dim, inplace=True)

        # break eovariable internals like dims.
        raster.attrs.update(encode_all_attrs(raster.attrs, raster.dtype))

        # write the COG file
        raster.rio.to_raster(abs_file_path, lock=False, driver=self._driver, dtype=dtype, **self._cog_kwargs)
        raster.close()

    def _cartesian_product(self, cp: List[List[int]], set_b: List[int]) -> List[List[int]]:
        """
        Computes cartesian product of two sets of integers
        saved as lists

        Parameters
        ----------
        cp: List[List[int]]
            previous result of a cartesian product
        set_b: List[int]

        Returns
        ----------
        new_cp: List[List[int]]
        """

        new_cp: List[List[int]] = []
        if len(cp) == 1:
            for e in cp[0]:
                for b in set_b:
                    new_cp.append([e, b])
        else:
            for sub_set_a in cp:
                for b in set_b:
                    new_cp.append(sub_set_a + [b])

        return new_cp

    def _get_dims_cp(self, shape: Tuple[int, ...]) -> List[List[int]]:
        """
        Build and computes a cartesian product of the iterable dims
        from the shape of an EOVariable. The iterable dims are all
        with the exception of the last 2, which by convention are
        considered dims of the raster.

        Parameters
        ----------
        shape: tuple[int]
            shape of a multidimensional variable

        Returns
        ----------
        cp: List[List[int]]
            a list containing lists of cp sets
        """

        if len(shape) == 2:
            cp = []
        elif len(shape) == 3:
            cp = [[val] for val in range(shape[0])]
        else:
            # more than 3 dimensions as _is_cogable precedes
            # the call to current function

            # compute sets of dims vals
            sets: List[List[int]] = []
            dim_size: int
            for dim_size in shape[:-2]:
                sets.append([val for val in range(dim_size)])

            # compute cartesian product over multiple sets
            cp = [sets.pop(0)]
            while len(sets) > 0:
                cp = self._cartesian_product(cp, sets.pop(0))

        return cp

    def _write_cog(self, value: "EOVariable", file_path: pathlib.Path) -> None:
        """
        This method writes multi0dimensional data to COG files

        Parameters
        ----------
        value: EOVariable
            rasterIO dataset
        file_path: pathlib.Path
            Base Path for new COG files
        """
        from eopf.product import EOVariable

        # dtype conversions to COG supported dtypes
        value = EOVariable(data=self._dtype_convert(value))

        dims_cp = self._get_dims_cp(value.shape)
        if dims_cp == []:
            # 2 dimensional variable
            # by convention the last dims is y and -2 is y
            self._write_raster(
                raster=value._data,
                file_path=file_path,
                x_dim=value.dims[-1],
                y_dim=value.dims[-2],
                dtype=value._data.dtype,
            )
        else:
            # more than 2 dimensions
            # iterate over each cartesian prod sub-register_requested_parameter
            from ast import literal_eval

            for cur_combination in dims_cp:
                file_name: str = file_path.name
                data_slice: str = ""
                # build new file name and data slice
                for dim_id, dim_val in enumerate(cur_combination):
                    dim_name = value.dims[dim_id]
                    if value.shape[dim_id] == 1:
                        # in some cases, e.g. S2 MSIL1C, there are dimensions with value 1
                        # which do not bring any added value, thus no need to add the name
                        # of the dimension to the variable name
                        pass
                    elif (self._reconversion_attrs is not None) and (dim_name in self._reconversion_attrs):
                        # for S1 L1 products the values of the polarisation dim are passed along with the
                        # reconversion_attrs. Hence we can add the dim value meaning to the variable name
                        dim_val_meaning = self._reconversion_attrs[dim_name]["meanings"][dim_val]
                        file_name += f"__{dim_val_meaning}"
                    else:
                        # append dim_name/meaning to the variable name
                        # only when the dimension has multiple values
                        file_name += f"__{value.dims[dim_id]}-{dim_val}"
                    data_slice += f"{dim_val},"
                # remove trailing comma
                data_slice.rstrip(",")

                # concatenate the folder with the new file_name add tif suffix and make sure the path is absolute
                new_file_path = file_path.parent.joinpath(file_name)

                # by convention the last dims is y and -2 is y
                self._write_raster(
                    raster=value._data[literal_eval(data_slice)],
                    file_path=new_file_path,
                    x_dim=value.dims[-1],
                    y_dim=value.dims[-2],
                    dtype=value._data.dtype,
                )

    def _write_netCDF4(self, value: "EOObject", file_path: pathlib.Path, var_name: str) -> None:
        """
        This method is used to write rasters to .nc (netcdf) files

        Parameters
        ----------
        value: Any
            rasterIO dataset
        file_path: pathlib.Path
            Path to .nc file
        var_name: str
            Name of EOVariable
        """
        # register_requested_parameter suffix .nc and transfrom to absolute path (path-like string)
        nc_path = file_path.with_suffix(".nc")
        abs_nc_path = str(nc_path.resolve())

        # write the netCDF4 file
        nc = EONetCDFStore(abs_nc_path)
        if self.mode is None:
            raise StoreNotOpenError()
        nc.open(mode=self.mode, **self._netCDF4_kwargs)
        nc[var_name] = value
        nc.close()

    def _is_cogable(self, value: "EOVariable") -> bool:
        """
        Method used to determine if an EOVariable can be written
        as one or multiple cog files.

        Parameters
        ----------
        value: EOVariable
        """

        is_cogable: bool = False
        # is cogable when we have more than one dimensions
        # and the data type is not string
        if len(value.dims) > 1:
            is_cogable = True

        # hotfix due to https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/117
        # related to issue https://github.com/corteva/rioxarray/issues/402
        if is_cogable:
            for shp in value.shape[-2:]:
                if shp < 8:
                    is_cogable = False
                    break

        # S1 L2 variables containing strings should not be converted to cog
        # e.g. /conditions/rvl/zero_doppler_time
        if value.data.dtype.kind == "S":
            is_cogable = False

        return is_cogable

    def _write_eov(self, value: "EOVariable", output_dir: pathlib.Path, var_name: str) -> None:
        """
        This method is used to write an EOVariable to cog or netcdf format.

        Parameters
        ----------
        value: EOVariable
            Variable to be written
        outputdir: pathlib.Path
            Path to output folder
        var_name: str
            Name of EOVariable
        """
        var_name = var_name.removeprefix(self.sep)
        file_path: pathlib.Path = output_dir / var_name

        # unscale EOVar and keep the attrs, as they need to written to disk
        value.unscale(remove_scale_attrs=False)

        # determine if an EOVariable can be written as cog
        if self._is_cogable(value):
            self._write_cog(value, file_path)
        else:
            self._write_netCDF4(value, file_path, os.path.basename(var_name))

    def read_eov(self, file: Path, eov_name: str) -> Union[xarray.DataArray, "EOVariable"]:
        """
        This method is used to read a file and return it as rasterio dataset.

        Parameters
        ----------
        file: pathlib.Path
            Path to input COG or .nc file
        eov_name: str
            Name of EOVariable

        Raise
        -----
        TypeError, when input file cannot be read or converted by rasterrio

        Return
        ------
        xarray.DataArray
        """

        if str(file).endswith(".cog") or str(file).endswith(".tif"):
            from eopf.product.eo_object import DIMENSIONS_NAME

            # Return rasterio dataset for .cog and .nc files.
            rio_data = rioxarray.open_rasterio(
                file,
                lock=False,
                chunks="auto",  # type: ignore[arg-type]  # rioxarray chunks value is mistyped
            )
            if isinstance(rio_data, list):
                raise NotImplementedError("There no implementation for list of Dataset")
            data: xarray.DataArray
            if isinstance(rio_data, xarray.Dataset):
                data = rio_data.to_array()
            else:
                data = rio_data
            cogeo_raw_attrs = rio_cogeo.cog_info(file)
            cogeo_attrs = decode_all_attrs(cogeo_raw_attrs.Tags["Image Metadata"])
            data.attrs = cogeo_attrs
            data.attrs["scale_factor"] = cogeo_raw_attrs.Profile.Scales[0]
            if len(data.attrs[DIMENSIONS_NAME]) == 2 and len(data.shape) == 3 and data.shape[0] == 1:
                data = data[0, :, :]
            rio_data.close()
            return data
        elif str(file).endswith(".nc"):
            from eopf.product import EOVariable

            reader = EONetCDFStore(str(file))
            reader.open()
            tmp_eov = reader[eov_name]
            reader.close()
            return cast(EOVariable, tmp_eov)
        else:
            raise IOError(f"Cog store can NOT read: {file}")

    def read_attrs(self, dir_path: Path) -> dict[str, Any]:
        """
        This method is used to read json attributes of an EOGroup.

        Parameters
        ----------
        dir_path: pathlib.Path
            Path to input .json file

        Return
        ------
        dict[str, Any]
        """
        attrs_path = dir_path / self.attributes_file_name
        if attrs_path.is_file():
            with open(attrs_path, "r") as fp:
                return loads(fp.read())
        else:
            return {}

    def _read_dir(self, dir_path: Path) -> "EOObject":
        """
        This method is used to create and EOGroup at a given path.

        Parameters
        ----------
        dir_path: pathlib.Path
            Path to directory to be converted

        Return
        ------
        EOObject
        """
        from eopf.product import EOGroup

        return EOGroup(attrs=self.read_attrs(dir_path))

    # docstr-coverage: inherited
    @staticmethod
    def guess_can_read(file_path: str, storage_options: Optional[dict[str, Any]] = None) -> bool:
        tmp_path: Path = pathlib.Path(file_path)
        if EOCogStoreLOCAL.is_valid_url(file_path):
            dict_storage = dict()
            if storage_options:
                dict_storage = storage_options
            if not file_utils.exists(file_path, **dict_storage):
                return False
            if tmp_path.suffix == ".zip":
                if not file_utils.is_file(file_path, **dict_storage):
                    return False
            else:
                if not file_utils.is_dir(file_path, **dict_storage):
                    return False
        else:
            return False
        # No reason found not to be able to read it
        return True

    @staticmethod
    def is_valid_url(file_path: str) -> bool:
        tmp_path = pathlib.Path(file_path)
        return tmp_path.suffixes is not None and ".cog" in tmp_path.suffixes and tmp_path.suffix in [".cog", ".zip"]

    @staticmethod
    def _guess_can_read_subfile(file_path: str) -> bool:
        return pathlib.Path(file_path).suffix in [".cog", ".nc", ".tif"]
