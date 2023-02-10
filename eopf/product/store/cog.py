import os
import pathlib
import warnings
from collections.abc import MutableMapping
from json import loads
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterator, Optional, Union, cast

import boto3
import fsspec
import rasterio
import rio_cogeo
import rioxarray
import xarray
from rasterio.session import AWSSession

from eopf.exceptions import StoreNotOpenError
from eopf.product.store import StorageStatus
from eopf.product.store.abstract import EOProductStore
from eopf.product.store.netcdf import EONetCDFStore
from eopf.product.utils import decode_all_attrs

if TYPE_CHECKING:  # pragma: no cover
    from distributed import Lock

    from eopf.product.core import EOVariable
    from eopf.product.core.eo_object import EOObject

# since the cog store is non product specific, many variable do not have a geo-reference
# hence we filter out NotGeoreferencedWarning warnings
warnings.filterwarnings("ignore", category=rasterio.errors.NotGeoreferencedWarning)


class EOCogStore(EOProductStore):
    # Wrapper class
    attributes_file_name = "attrs.json"
    sep = "/"

    def __init__(self, url: str) -> None:
        super().__init__(url)
        self.url: fsspec.core.OpenFile = url
        self._ds = None
        self._sub_store: Any = None
        self._is_zip = False
        self.mapper: fsspec.mapping.FSMap = None

    def open(self, mode: str = "r", **kwargs: Any) -> None:
        self._mode: str = mode
        # Use wrapper-class if target path is an S3, otherwise, use normal CogStore
        if self.url.startswith("s3:") or self.url.startswith("zip::s3:"):
            self._open_cloud(mode, **kwargs)
        else:
            self._sub_store = self._open_local(mode, **kwargs)
        super().open(mode)

    def _open_local(self, mode: str = "r", **kwargs: Any) -> "EOCogStoreLOCAL":
        sub_store = EOCogStoreLOCAL(self.url)
        sub_store.open(mode, **kwargs)
        return sub_store

    def _open_cloud(self, mode: str = "r", **kwargs: Any) -> None:
        self.storage_options = kwargs.pop("storage_options", dict())
        # To be fixed, bypass to eop.load() error when endpoint does not contain https
        new_endpoint = self.storage_options["client_kwargs"]["endpoint_url"].replace("https://", "")
        local_cfg = dict(
            key=self.storage_options["key"],
            secret=self.storage_options["secret"],
            client_kwargs=dict(
                endpoint_url=new_endpoint,
                region_name=self.storage_options["client_kwargs"]["region_name"],
            ),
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
        # Load URL, according to target, Standard or ZIP
        if self.url.startswith("zip"):
            # for ZIP, opened with a dict(s3=credentials)
            self._url_name = self.url.replace("zip::", "")
            self.url = fsspec.open(self.url, mode, s3=self.storage_options)
            self._is_zip = True
        else:
            # For standard storage, opened with a hasable dict.
            self.url = fsspec.open(self.url, mode, **self.storage_options)
        # Get mapper
        self.mapper = self.url.fs.get_mapper(self.url.path)

    def is_group(self, path: str) -> bool:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._sub_store is not None:
            return self._sub_store.is_group(path)

        if self._is_zip:
            # Check if path is a directory inside ZIP
            return self.mapper.fs.isdir(path)
        # Compose ful path and check if it is a directory
        group_path = self.url.path + self.sep + path
        return self.url.fs.isdir(group_path)

    def is_variable(self, path: str) -> bool:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._sub_store is not None:
            return self._sub_store.is_variable(path)

        if self._is_zip:
            # Check if (non composed) key is found inside ZIP file
            # tbd? return path in self.mapper.keys()
            for extension in [".cog", ".nc", ".tif"]:
                if self.mapper.fs.isfile(self.add_extension(path, extension)):
                    return True
            return False
        # For standard S3, compose full path, and check if it's a file
        file_path = self.url.path + self.sep + path
        return self.url.fs.isfile(file_path)

    def __len__(self) -> int:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._sub_store is not None:
            return len(self._sub_store)
        else:
            return sum(1 for _ in self.iter(""))

    def iter(self, path: str) -> Iterator[str]:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        # Return sub_store iter if it's set
        if self._sub_store is not None:
            yield from self._sub_store.iter(path)
            return
        # Compose key for top level group (should work for zip also)
        if self._is_zip:
            if path in ["", "/"]:
                path = "*"
            else:
                path = f"{path}/*"
        else:
            if path in ["", "/"]:
                path = f"{self.mapper.root}/*"
            else:
                path = f"{self.mapper.root}{path}/*"

        for item in self.mapper.fs.glob(path):
            if self.mapper.fs.isdir(item) or self._guess_can_read_files(item):
                item = item.removesuffix(self.sep)
                # Remove file extension
                for extension in [".cog", ".nc", ".tif"]:
                    item = item.removesuffix(extension)
                yield item.split(self.sep)[-1]

    def write_attrs(self, group_path: str, attrs: Any = ...) -> None:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        return self._sub_store.write_attrs(group_path, attrs)

    def __getitem__(self, key: str) -> "EOObject":
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._sub_store is not None:
            return self._sub_store[key]

        if not self._is_zip:
            return self._standard_getitem(key)
        else:
            return self._zip_getitem(key)

    def _standard_getitem(self, key: str) -> "EOObject":
        # Standard S3 Storage, directory hierarchy
        from eopf.product.core import EOGroup, EOVariable

        if key in ["", "/"]:
            return EOGroup(attrs=self._read_attrs(key))
        # Remove // if needed and compose full path (mapper.root + key)
        key = key.removeprefix("//")
        key_path = f"{self.mapper.root}/{key}"
        # Return attributes if key is path to directory (group)
        if self.is_group(key):
            return EOGroup(attrs=self._read_attrs(key))
        # If key is path to .nc or .cog file, build data and return EOV
        # guess_can_read() is needed since key can be <<group/variable>> or <<group/variable.cog>>
        if self._guess_can_read_files(key_path):
            if self.is_variable(key):
                var_name, var_data = self._read_eov(key)
                return EOVariable(var_name, data=var_data)
        else:
            # If cannot be read, try to append a accepted extension, and check if file exist
            for suffix in [".nc", ".cog", ".tif"]:
                if self.is_variable(key + suffix):
                    # If composed variable path is found, build data and return EOV
                    var_name, var_data = self._read_eov(key + suffix)
                    return EOVariable(var_name, data=var_data)
        raise KeyError(f"{key_path} not found!")

    def _zip_getitem(self, key: str) -> "EOObject":
        from eopf.product.core import EOGroup, EOVariable

        # ZIPed target
        # For top level or directories, return attributes
        if key in ["", "/"] or self.mapper.fs.isdir(key):
            return EOGroup(attrs=self._read_attrs(key))
        # if key is in mapper, build data and return EOV
        for suffix in [".nc", ".cog", ".tif"]:
            if key + suffix in self.mapper.keys():
                var_name, var_data = self._read_eov(key + suffix)
                return EOVariable(var_name, data=var_data)
        raise KeyError(f"{key} not found!")

    def __setitem__(self, key: str, value: "EOObject") -> None:
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if key.startswith("/"):
            key = key[1:]
        if self._sub_store is not None:
            if not self._sub_store._reconversion_attrs and self._reconversion_attrs:
                self._sub_store._reconversion_attrs = self._reconversion_attrs
            self._sub_store[key] = value

    # docstr-coverage: inherited
    @staticmethod
    def guess_can_read(file_path: str) -> bool:
        # To be added .ZIP
        return pathlib.Path(file_path).suffix in [".cogs"]

    @staticmethod
    def _guess_can_read_files(file_path: str) -> bool:
        return pathlib.Path(file_path).suffix in [".nc", ".cog", ".tif"]

    def _read_attrs(self, path: str) -> dict[str, Any]:
        if self._sub_store is not None:
            return self._sub_store._read_attrs(path)

        import json

        # if path/attrs.json is file, read and return it as a dict, else return an empty dict
        if self.mapper.fs.isfile(os.path.join(path, self.attributes_file_name)):
            return json.loads(self.mapper[self.attributes_file_name])
        else:
            return {}

    def _read_eov(self, path: str) -> tuple[str, Any]:
        # Create variable name by removing extension if exists

        variable_name: Optional[str] = None
        if self._guess_can_read_files(path):
            variable_name = self.remove_extension(path.split("/")[-1])
        else:
            # Check if file is cog or netcdf, raise valueError otherwise
            for extension in [".cog", ".nc", ".tif"]:
                if self.mapper.fs.isfile(self.add_extension(path, extension)):
                    variable_name = path.split("/")[-1]
                    path = self.add_extension(path, extension)

        if not variable_name:
            raise ValueError(f"{path=} is not a valid one")

        # Compose fullpath scheme
        if not self._is_zip:
            full_file_path = f"s3://{self.mapper.root}/{path}"
        else:
            full_file_path = f"zip+{self._url_name}!{path}"

        with self._raster_env:
            try:
                xarray_data = xarray.open_dataset(full_file_path, engine="rasterio", chunks="auto")
                return variable_name, xarray_data["band"]
            except (ValueError, rasterio.errors.RasterioIOError):
                # Use netcdf for files that cannot be read with xarray
                if not self._is_zip:
                    variable_data: EOObject
                    data = EONetCDFStore(full_file_path)
                    data.open(storage_options=self.storage_options)
                    variable_data = data[variable_name]
                    return variable_name, variable_data
                else:
                    # To be added for zips
                    raise NotImplementedError()

    @staticmethod
    def remove_extension(path: str) -> str:
        for suffix in [".cog", ".nc", ".tif"]:
            path = path.removesuffix(suffix)
        return path

    @staticmethod
    def add_extension(path: str, extension: str) -> str:
        return path + extension


class EOCogStoreLOCAL(EOProductStore):
    """
    Accessor representation to access Raster like jpg2000 or tif.

    Parameters
    ----------
    url: str
        path or url to access
    """

    sep = "/"
    attributes_file_name = "attrs.json"

    def __init__(self, url: str, **kwargs: Any) -> None:
        super().__init__(url)
        self._mode: Optional[str] = None
        self._lock: Optional[Lock] = None
        self._opened: bool = False
        self._driver: str = "COG"
        self._predictor: str = "YES"
        self._compress: str = "DEFLATE"
        self._num_threads: str = "ALL_CPUS"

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
        from eopf.product.core import EOVariable
        from eopf.product.core.eo_object import _DIMENSIONS_NAME

        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._mode != "r":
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
                eov = self._read_eov(key_path.with_suffix(suffix), eov_name)
                existing_dims = eov.attrs.pop(_DIMENSIONS_NAME, tuple())
                return EOVariable(eov_name, eov, dims=existing_dims)
        # Read directory and return EOGroup
        if key_path.is_dir():
            return self._read_dir(key_path)

        # KeyError if key is not EOV or EOG
        raise KeyError(f"Given {key_path} was not found!")

    def __iter__(self) -> Iterator[str]:
        """Has no functionality within this store"""
        return self.iter("")

    def __len__(self) -> int:
        """Has no functionality within this store"""
        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._mode != "r":
            raise NotImplementedError("Only available in reading mode")
        return sum(1 for _ in self.iter(""))

    def __setitem__(self, key: str, value: "EOObject") -> None:
        """
        This metod is used to write an EOObject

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

        from eopf.product.core import EOGroup, EOVariable

        init_path = Path(self.url)

        if self.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open before access to it")
        if self._mode != "w":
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
        self._mode = None
        self._lock = None
        self._opened = False

    # docstr-coverage: inherited
    @property
    def is_erasable(self) -> bool:
        return False

    # docstr-coverage: inherited
    def is_group(self, path: str) -> bool:
        if self.status != StorageStatus.OPEN:
            raise StoreNotOpenError()
        if self._mode == "w":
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
        if self._mode == "w":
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
    def open(self, mode: str = "r", **kwargs: Any) -> None:
        super().open(mode=mode)
        self._mode = mode
        if self._mode == "w":
            self._lock = kwargs.pop("cog_lock", False)
            self._driver = kwargs.pop("cog_driver", self._driver)
            self._predictor = kwargs.pop("cog_predictor", self._predictor)
            self._compress = kwargs.pop("cog_compression", self._compress)
            self._num_threads = kwargs.pop("cog_num_threads", self._num_threads)
        self._ncdf_kwargs = kwargs
        if mode in ["r", "w"]:
            self._opened = True
        else:
            raise ValueError("Unsuported mode, only (r)ead or (w)rite")
        # Make sure that URL is path to a dir
        if os.path.isfile(self.url):
            raise ValueError(f"{self.url} should be path to a directory")
        # Create output folder hierarchy if it doesn't exist (Only on write mode)
        if mode == "w" and not os.path.isdir(self.url):
            os.makedirs(self.url, exist_ok=True)

    # docstr-coverage: inherited
    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        from json import dump

        if self.status != StorageStatus.OPEN:
            raise StoreNotOpenError()
        if self._mode == "r":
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

    def _write_cog(self, value: "EOVariable", file_path: pathlib.Path) -> None:
        """
        This method is used to write rasters to COG files

        Parameters
        ----------
        value: Any
            rasterIO dataset
        file_path: pathlib.Path
            Path to COG file
        """

        from eopf.product import EOVariable

        # dtype conversions to COG supported dtypes
        value = EOVariable(data=self._dtype_convert(value))

        if len(value.dims) == 2:
            first_dim = [None]
            second_dim = [None]
        elif len(value.dims) == 3:
            first_dim = [x for x in range(value.shape[0])]
            second_dim = [None]
        else:
            # len(value.dims == 4)
            first_dim = [x for x in range(value.shape[0])]
            second_dim = [x for x in range(value.shape[1])]

        for fd in first_dim:
            for sd in second_dim:
                if fd is None and sd is None:
                    raster = value._data
                    file_name = file_path.name
                if fd is not None and sd is None:
                    raster = value._data[fd]
                    fd_name = value.dims[0]
                    if fd_name in self._reconversion_attrs:
                        fd_meaning = self._reconversion_attrs[fd_name]["meanings"][fd]
                        file_name = file_path.name + f"_{fd_meaning}"
                    else:
                        if fd_name == "band":
                            # sentinel 2 rasters have 3 dimensions, first dimension band has value 1
                            # in not to add band-0 to the name and preserve the structure of the 
                            # EOCog product we make this exception
                            pass
                        else:
                            file_name = file_path.name + f"_{fd_name}-{fd}"
                if fd is not None and sd is not None:
                    raster = value._data[fd][sd]
                    fd_name = value.dims[0]
                    if fd_name in self._reconversion_attrs:
                        fd_meaning = self._reconversion_attrs[fd_name]["meanings"][fd]
                        file_name = file_path.name + f"_{fd_meaning}"
                    else:
                        file_name = file_path.name + f"_{fd_name}-{fd}"
                    sd_name = value.dims[1]
                    if sd_name in self._reconversion_attrs:
                        sd_meaning = self._reconversion_attrs[sd_name]["meanings"][sd]
                        file_name += f"_{sd_meaning}"
                    else:
                        file_name += f"_{sd_name}-{sd}"

                # concatenate the folder with the new file_name add tif suffix and make sure the path is absolute
                new_file_path = file_path.parent.joinpath(file_name).with_suffix(".tif").resolve()

                # set spatial coordinates of the subtracted raster
                raster.rio.set_spatial_dims(x_dim=value.dims[-1], y_dim=value.dims[-2], inplace=True)

                # for complex data types gdal only supports resampling with NEAREST, AVERAGE, AVERAGE_MAGPHASE and RMS
                self._predictor = "NO"

                # value.attrs.update(encode_all_attrs(value.attrs, value.dtype)) break eovariable internals like dims.
                # write the COG file
                raster.rio.to_raster(
                    new_file_path,
                    lock=self._lock,
                    driver=self._driver,
                    dtype=value._data.dtype,
                    PREDICTOR=self._predictor,
                    COMPRESS=self._compress,
                    NUM_THREADS=self._num_threads,
                    QUALITY="75",
                    OVERVIEWS="NONE"
                )
                raster.close()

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
        # set suffix .nc and transfrom to absolute path (path-like string)
        nc_path = file_path.with_suffix(".nc")
        abs_nc_path = str(nc_path.resolve())

        # write the netCDF4 file
        nc = EONetCDFStore(abs_nc_path)
        nc.open(mode="w", **self._ncdf_kwargs)
        nc[var_name] = value
        nc.close()

    def _is_raster(self, value: Any) -> bool:
        """
        This metod is used if dataset dimensions match with a standard format.

        Parameters
        ----------
        value: Any
            rasterIO dataset
        """

        is_raster: bool = False
        if len(value.dims) == 2:
            is_raster = True
        elif len(value.dims) == 3:
            # a first band called band is enconutered with S2 rasters
            if value.dims[0] == "band":
                is_raster = True
            # a first band sub_images is encountered with S1 L1 rasters
            if value.dims[0] == "sub_image":
                is_raster = True
            # a first band polarisation is encountered with S1 L1 rasters
            if value.dims[0] == "polarisation":
                is_raster = True
            # a first band burst_ is encountered with S1 L1 rasters
            if value.dims[0].startswith("burst_"):
                is_raster = True
        elif len(value.dims) == 4:
            if value.dims[0] == "polarisation" and value.dims[1].startswith("burst_"):
                is_raster = True

        # hotfix due to https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/117
        # related to issue https://github.com/corteva/rioxarray/issues/402
        if is_raster:
            for shp in value.shape[-2:]:
                if shp < 8:
                    is_raster = False
                    break

        return is_raster

    def _write_eov(self, value: "EOVariable", output_dir: pathlib.Path, var_name: str) -> None:
        """
        This metod is used to write an EOVariable to cog or netcdf format.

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

        # determine if variable is a raster, i.e. can be written as cog
        if self._is_raster(value):
            self._write_cog(value, file_path)
        else:
            self._write_netCDF4(value, file_path, os.path.basename(var_name))

    def _read_eov(self, file: Path, eov_name: str) -> Union[xarray.DataArray, "EOVariable"]:
        """
        This metod is used to read a file and return it as rasterio dataset.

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
            from eopf.product.core.eo_object import _DIMENSIONS_NAME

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
            if len(data.attrs[_DIMENSIONS_NAME]) == 2 and len(data.shape) == 3 and data.shape[0] == 1:
                data = data[0, :, :]
            return data
        elif str(file).endswith(".nc"):
            from eopf.product import EOVariable

            reader = EONetCDFStore(str(file))
            reader.open()
            tmp_eov = reader[eov_name]
            reader.close()
            return cast(EOVariable, tmp_eov)
        else:
            raise IOError(f"Can NOT read: {file}")

    def _read_attrs(self, dir_path: Path) -> dict[str, Any]:
        """
        This metod is used to read json attributes of an EOGroup.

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
        This metod is used to create and EOGroup at a given path.

        Parameters
        ----------
        dir_path: pathlib.Path
            Path to directory to be converted

        Return
        ------
        EOObject
        """
        from eopf.product.core import EOGroup

        return EOGroup(attrs=self._read_attrs(dir_path))

    # docstr-coverage: inherited
    @staticmethod
    def guess_can_read(file_path: str) -> bool:
        return pathlib.Path(file_path).suffix in [".cogs"]

    @staticmethod
    def _guess_can_read_subfile(file_path: str) -> bool:
        return pathlib.Path(file_path).suffix in [".cog", ".nc", ".tif"]
