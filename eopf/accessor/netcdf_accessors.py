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
netcdf_accessors.py

NetCDF EOAccessor implementation

"""

from typing import Any, Dict, Optional, Union

import numpy as np
import xarray as xr
from xarray import DataArray, Dataset

from eopf.accessor import EOAccessor, EOAccessorRegistry
from eopf.accessor.abstract import AccessorStatus, EOReadOnlyAccessor
from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.common.types import ChunkType
from eopf.common.xarray_utils import decode_dataset_attrs, scalarize_dataarray_value, split_key_to_group_var
from eopf.exceptions import AccessorNotOpenError
from eopf.exceptions.errors import (
    AccessorError,
    AccessorInvalidRequestError,
    MissingArgumentError,
)
from eopf.formatting import EOFormatterFactory
from eopf.logging.log import EOLogging


def _open_netcdf_dataset(
    path: str,
    *,
    engine: str | None,
    group: str | None = None,
    chunks: ChunkType | None = None,
    decode_cf: bool = False,
    mask_and_scale: bool = False,
    decode_times: bool = False,
) -> Dataset:
    kwargs: dict[str, Any] = {
        "group": group,
        "chunks": chunks,
        "decode_cf": decode_cf,
        "mask_and_scale": mask_and_scale,
        "decode_times": decode_times,
    }
    if engine is not None:
        kwargs["engine"] = engine

    return xr.open_dataset(path, **kwargs)


@EOAccessorRegistry.register_accessor("netcdf")
class EONetCDFAccessor(EOReadOnlyAccessor):
    """
    Read-only accessor to access NetCDF files with xarray.
    """

    def __init__(self, url: str | AnyPath, **kwargs: Any) -> None:
        super().__init__(url, **kwargs)
        self._logger = EOLogging().get_logger(name="eopf.accessor.netcdf_accessors")
        self._chunk_sizes: Optional[ChunkType] = None
        self._engine: str | None = kwargs.get("engine")
        self._decode_cf: bool = kwargs.get("decode_cf", False)
        self._mask_and_scale: bool = kwargs.get("mask_and_scale", False)
        self._decode_times: bool = kwargs.get("decode_times", False)

    def open(
        self,
        mode: OpeningMode = "r",
        chunk_sizes: Optional[ChunkType] = None,
        **kwargs: Any,
    ) -> "EOAccessor":
        if mode != "r":
            raise AccessorInvalidRequestError("EONetCDFAccessor is read-only")

        if not self.url.exists():
            raise FileNotFoundError(f"File {self.url} not found")

        super().open(mode=mode, chunk_sizes=chunk_sizes, **kwargs)
        self._chunk_sizes = chunk_sizes
        return self

    def get_data(self, key: str, **kwargs: Any) -> Union[DataArray, Dataset]:
        if self.status != AccessorStatus.OPEN:
            raise AccessorNotOpenError("Accessor must be open before calls")

        group_path, var_name = split_key_to_group_var(key)
        local_path = self.url.get()

        try:
            ds = _open_netcdf_dataset(
                local_path.path,
                engine=self._engine,
                group=group_path,
                chunks=self._chunk_sizes,
                decode_cf=self._decode_cf,
                mask_and_scale=self._mask_and_scale,
                decode_times=self._decode_times,
            )
        except Exception as err:
            raise AccessorError(f"Cannot open group {group_path!r} in {self.url}: {err}") from err

        ds = decode_dataset_attrs(ds)

        if var_name == "":
            return ds

        if var_name in ds.data_vars:
            return ds[var_name]

        if var_name in ds.coords:
            return ds.coords[var_name]

        ds.close()
        raise KeyError(f"{key} not found in {self.url.path}")

    def close(self) -> None:
        if self.status != AccessorStatus.OPEN:
            raise AccessorNotOpenError("Accessor must be open before calls")
        super().close()

    @staticmethod
    def guess_can_read(file_path: str | AnyPath) -> bool:
        return AnyPath.cast(file_path).suffix == ".nc"


@EOAccessorRegistry.register_accessor("netcdf-dimension")
class EONetCDFDimensionAccessor(EOReadOnlyAccessor):
    """
    Read-only accessor to extract NetCDF dimension information.
    """

    def __init__(self, url: str | AnyPath, **kwargs: Any) -> None:
        super().__init__(url, **kwargs)
        self._engine: str | None = kwargs.get("engine")
        self._decode_cf: bool = kwargs.get("decode_cf", False)
        self._mask_and_scale: bool = kwargs.get("mask_and_scale", False)
        self._decode_times: bool = kwargs.get("decode_times", False)
        self._ds: Optional[Dataset] = None

    def open(
        self,
        mode: OpeningMode = "r",
        chunk_sizes: Optional[ChunkType] = None,
        **kwargs: Any,
    ) -> "EOAccessor":
        if mode != "r":
            raise AccessorInvalidRequestError("EONetCDFDimensionAccessor is read-only")

        super().open(mode, chunk_sizes, **kwargs)

        local_path = self.url.get()
        self._ds = _open_netcdf_dataset(
            local_path.path,
            engine=self._engine,
            chunks=self._chunk_sizes,
            decode_cf=self._decode_cf,
            mask_and_scale=self._mask_and_scale,
            decode_times=self._decode_times,
        )
        return self

    def get_data(self, key: str, **kwargs: Any) -> DataArray:
        if self._ds is None:
            raise AccessorNotOpenError("Accessor must be open before calls")

        if key not in self._ds.sizes:
            raise KeyError(f"{key} not found in {self.url.path}")

        return DataArray(
            name=key,
            data=np.arange(self._ds.sizes[key]),
            dims=(key,),
            **self._kwargs,
        )

    def close(self) -> None:
        if self.status != AccessorStatus.OPEN:
            raise AccessorNotOpenError("Accessor must be open before calls")

        if self._ds is not None:
            self._ds.close()
            self._ds = None

        super().close()

    # docstr-coverage: inherited
    @staticmethod
    def guess_can_read(file_path: str | AnyPath) -> bool:
        """Determines if a given file path can be read with the current store

        Parameters
        ----------
        file_path: str | AnyPath
            Path to netCDF4 file
        Return
        ------
        Boolean
        """
        return False  # We don't want this store to be our default netcdf store.


@EOAccessorRegistry.register_accessor("NcToAttr")
class EONetCDFDAttrAccessor(EOReadOnlyAccessor):
    """
    Accessor representation to access NetCDF format of the given URL to extract attributes.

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
    NETCDF_PATH_IDENTIFIER = ".nc:"

    # docstr-coverage: inherited
    def __init__(self, url: str | AnyPath, **kwargs: Any) -> None:
        super().__init__(url, **kwargs)
        self._engine: str | None = kwargs.get("engine")
        self._decode_cf: bool = kwargs.get("decode_cf", False)
        self._mask_and_scale: bool = kwargs.get("mask_and_scale", False)
        self._decode_times: bool = kwargs.get("decode_times", False)
        # the outpute dict should only contain the keys retrieved
        # by the current accessor
        self._attrs_mapping: Optional[Dict[str, Any]] = None
        self.nc_attrs: Dict[str, Any] = {}
        self.LOGGER = EOLogging().get_logger(name="eopf.accessor.netcdf_accessors")

    def get_data(self, key: str, **kwargs: Any) -> Union["DataArray", "Dataset"]:
        if not self.status == AccessorStatus.OPEN:
            raise AccessorNotOpenError("Accessor must be open before access ")
        if self._attrs_mapping is not None:
            self.nc_attrs = self._parse_attr_dict(self._attrs_mapping)
        else:
            self.nc_attrs = {}
        eog: DataArray = DataArray(name="product_metadata", attrs=self.nc_attrs)
        return eog

    # docstr-coverage: inherited
    def close(self) -> None:
        if not self.status == AccessorStatus.OPEN:
            raise AccessorNotOpenError("Accessor must be open before access ")
        super().close()

    # docstr-coverage: inherited
    def open(
        self,
        mode: OpeningMode = "r",
        chunk_sizes: Optional[ChunkType] = None,
        **kwargs: Any,
    ) -> "EOAccessor":
        if mode != "r":
            raise AccessorInvalidRequestError("EONetCDFDAttrAccessor is read-only")

        # the mapping kwarg identifies the dictionary of attrs to be parsed
        if "mapping" in kwargs:
            self._attrs_mapping = kwargs["mapping"]
        else:
            raise MissingArgumentError("Missing attribute mapping")
        super().open(chunk_sizes=chunk_sizes, mode=mode, **kwargs)
        return self

    # docstr-coverage: inherited
    @staticmethod
    def guess_can_read(file_path: str | AnyPath) -> bool:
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

    def _parse_attr_dict(self, attrs_mapping: Dict[str, Any]) -> dict[str, Any]:
        """
        Parse the netcdf attr dict to construct the output attribute dict

        Parameters
        ----------
        attrs_mapping : mapping between netcdf attr and variable attribute

        Returns
        -------

        """
        nc_retrieved_attrs: dict[str, Any] = {}
        # loop over the attrs defined in the mapping

        for key, attrs_expr in attrs_mapping.items():
            # identify just the paths that should be reconverd from netcdf files
            if isinstance(attrs_expr, str) and self.NETCDF_PATH_IDENTIFIER in attrs_expr:
                attr_value = self._parse_attr(attrs_expr)
                if attr_value is not None:
                    nc_retrieved_attrs[key] = attr_value
                continue
            if isinstance(attrs_expr, dict):
                nc_attrs = self._parse_attr_dict(attrs_expr)
                if len(nc_attrs) > 0:
                    nc_retrieved_attrs[key] = nc_attrs

        return nc_retrieved_attrs

    def _parse_attr(self, attr_expr: str) -> Any:
        """

        Parameters
        ----------
        attr_expr : contains the path to the netcdf file, the attribute name and possible formatters to the result
        of the netcdf request

        Returns
        -------
        formatted attribute or None if not founc
        """
        # check if any formatter is applied
        formatter_name, formatter, mapping_path = EOFormatterFactory().get_formatter(attr_expr)
        # retrieve the data
        file_name, var_name = mapping_path.split(":")
        file_path = self.url / file_name
        local_path = file_path.get()
        ds = None
        try:
            with _open_netcdf_dataset(
                local_path.path,
                engine=self._engine,
                decode_cf=self._decode_cf,
                mask_and_scale=self._mask_and_scale,
                decode_times=self._decode_times,
            ) as ds:
                ds = decode_dataset_attrs(ds)

                if var_name not in ds.variables:
                    self.LOGGER.debug(f"Cannot find {var_name} in {file_path}")
                    return None

                value = scalarize_dataarray_value(ds[var_name])

                if formatter_name is not None and formatter is not None:
                    return formatter.format(value)

                return value
        except Exception as err:
            raise AccessorError(f"Can not retrieve {attr_expr} due to: {err}") from err
        finally:
            if ds is not None:
                ds.close()


@EOAccessorRegistry.register_accessor("NcMetadata")
class EONetCDFMetadataAccessor(EOReadOnlyAccessor):
    """
    Accessor representation to access NetCDF format of the given URL to extract attributes.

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
    NETCDF_PATH_IDENTIFIER = ".nc:"

    # docstr-coverage: inherited
    def __init__(self, url: str | AnyPath, **kwargs: Any) -> None:
        super().__init__(url, **kwargs)

        self._engine: str | None = kwargs.get("engine")
        self._decode_cf: bool = kwargs.get("decode_cf", False)
        self._mask_and_scale: bool = kwargs.get("mask_and_scale", False)
        self._decode_times: bool = kwargs.get("decode_times", False)
        # the outpute dict should only contain the keys retrieved
        # by the current accessor
        self._attrs_mapping: Optional[Dict[str, Any]] = None
        self.nc_attrs: Dict[str, Any] = {}

        self.LOGGER = EOLogging().get_logger(name="eopf.accessor.netcdf_accessors")

    def get_data(self, key: str, **kwargs: Any) -> Union[DataArray, Dataset]:
        if self.status != AccessorStatus.OPEN:
            raise AccessorNotOpenError("Accessor must be open before access")

        if self._attrs_mapping is not None:
            self._parse_attr_dict(self._attrs_mapping)
        else:
            self.nc_attrs = {}

        return DataArray(name="product_metadata", attrs=self.nc_attrs)

    def close(self) -> None:
        if not self.status == AccessorStatus.OPEN:
            raise AccessorNotOpenError("Accessor must be open before access ")
        super().close()

    # docstr-coverage: inherited
    def open(
        self,
        mode: OpeningMode = "r",
        chunk_sizes: Optional[ChunkType] = None,
        **kwargs: Any,
    ) -> "EOAccessor":
        # the mapping kwarg identifies the dictionary of attrs to be parsed
        if "mapping" in kwargs:
            self._attrs_mapping = kwargs["mapping"]
        else:
            raise MissingArgumentError("Missing attribute mapping")

        super().open(mode, chunk_sizes)
        return self

    # docstr-coverage: inherited
    @staticmethod
    def guess_can_read(file_path: str | AnyPath) -> bool:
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

    def _parse_attr_dict(self, attrs_mapping: Dict[str, Any]) -> None:
        self.nc_attrs = {}
        local_path = self.url.get()

        with _open_netcdf_dataset(
            local_path.path,
            engine=self._engine,
            decode_cf=self._decode_cf,
            mask_and_scale=self._mask_and_scale,
            decode_times=self._decode_times,
        ) as ds:
            ds = decode_dataset_attrs(ds)

            for key, attr_expr in attrs_mapping.items():
                # identify just the paths that should be reconvert from netcdf files
                if not isinstance(attr_expr, str):
                    continue

                new_attr = self._parse_attr(attr_expr, ds, local_path)
                if new_attr is not None:
                    self.nc_attrs[key] = new_attr

    def _parse_attr(self, attr_expr: str, ds: Dataset, local_path: AnyPath) -> Any:
        formatter_name, formatter, var = EOFormatterFactory().get_formatter(attr_expr)
        do_format = formatter_name is not None and formatter is not None

        try:
            if var in ds.variables:
                value = scalarize_dataarray_value(ds[var])
                return formatter.format(value) if do_format else value  # type: ignore[union-attr]

            if var in ds.attrs:
                raw = ds.attrs[var]

                if isinstance(raw, str):
                    value = raw
                elif hasattr(raw, "tolist"):
                    # specific case formatter need a list
                    value = raw.tolist()
                else:
                    value = raw
                return formatter.format(value) if do_format else value  # type: ignore[union-attr]

            if do_format:
                return formatter.format(var)  # type: ignore[union-attr]

            self.LOGGER.debug(f"Cannot find {var} in {local_path}")
            return None
        except Exception as err:
            raise AccessorError(f"Cannot retrieve {attr_expr} due to: {err}") from err
