#
# Copyright 2026 CS - SOPRA STERIA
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
attribute_to_flag_var.py

Accessor to transform attributes to eovariables

"""

import importlib
import numbers
from typing import Any, Optional

from xarray import DataArray

from eopf.accessor import EOAccessor, EOAccessorRegistry
from eopf.accessor.abstract import AccessorStatus, EOReadOnlyAccessor
from eopf.common.opening import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.common.functions_utils import not_none
from eopf.common.types import ChunkType
from eopf.exceptions import AccessorNotOpenError
from eopf.store.abstract import EOReader


@EOAccessorRegistry.register_accessor("attribute_element_to_float_variable")
class FromAttributesToVariableAccessor(EOReadOnlyAccessor):
    """
    Accessor that wrap a data format accessor to extract
    attribute and map it to an EOVariable.

    Example: accessor("test.zarr").open(store="eopf.store.EODataTreeStore",attr_name="")

    Parameters
    ----------
    url: str | Anypath
        url path to open the data format accessor

    Attributes
    ----------
    attr_name: str
        attribute name to extract
    reader: EOReader
        store to use to open the url and extract the data
    index: any, optional
        index to extract on the attribute sequence
    """

    # docstr-coverage: inherited
    def __init__(self, url: str | AnyPath, *args: Any, **kwargs: Any):
        super().__init__(url, *args, **kwargs)
        self.index: Optional[Any] = None
        self.reader: Optional[EOReader] = None
        self.attr_name: Optional[str] = None

    @property
    def status(self) -> AccessorStatus:
        return AccessorStatus.OPEN if self.reader is not None else AccessorStatus.CLOSE

    def open(
        self,
        mode: OpeningMode = "r",
        chunk_sizes: Optional[ChunkType] = None,
        *,
        reader_cls: str = "",
        attr_name: str = "",
        index: Optional[Any] = None,
        **kwargs: Any,
    ) -> "EOAccessor":
        """
        Open the store in the given mode

        Parameters
        ----------
        chunk_sizes: Optional[Chunk]
            Set the chunking of the output data
        mode: OpeningMode , optional
            mode to open the store; default to open
        reader_cls: str
            full python path to the store class (ex: eopf.store.EODataTreeStore) to use to open the url
        attr_name: str
            name of the attribute to convert
        index: any, optional
            index to extract on the attribute sequence
        **kwargs: Any
            extra kwargs of open for wrapped store
        """
        module, _, klass = reader_cls.rpartition(".")
        self.reader = getattr(importlib.import_module(module), klass)()
        self.attr_name = attr_name
        self.index = index
        super().open(mode, chunk_sizes, **kwargs)

        return self

    # docstr-coverage: inherited
    def close(self) -> None:
        if self.reader is None:
            raise AccessorNotOpenError("Accessor is not opened, can't close it")
        self.reader = None
        super().close()

    def get_data(self, key: str, **kwargs: Any) -> "DataArray":
        """

        Parameters
        ----------
        key : extract the attributes from the store[key] data

        Returns
        -------
        An EOVariable with data filled with attribute value array
        """
        self.check_is_opened()
        data = self._extract_data(key)
        return DataArray(data=data)

    def _extract_data(self, key: str) -> list[Any]:
        """Retrieve data from the attribute of the element at the given key.

        Parameters
        ----------
        key: str
            element path where the attribute will be extracted

        Returns
        -------
        list of data
        """
        filename_or_obj, fs_kwargs = self.url.get_url_and_params()
        item = not_none(self.reader).open_datatree(filename_or_obj=filename_or_obj, storage_options=fs_kwargs)
        if self.attr_name is not None:
            data = item.attrs[self.attr_name]
        if self.index is not None:
            data = data[self.index]
        if isinstance(data, (numbers.Number, str)):
            data = [data]
        return data


@EOAccessorRegistry.register_accessor("attribute_element_to_flag_variable")
class FromAttributesToFlagValueAccessor(FromAttributesToVariableAccessor):
    """
    Accessor that wrap a data format accessor to extract
    attribute and map it to an EOVariable from corresponding flag values and meanings

    Parameters
    ----------
    url: str
        url path to open the data format accessor

    Attributes
    ----------
    reader: EOStore
        accessor to extract base element
    attr_name: str
        attribute name to extract
    index: any, optional
        index to extract on the attribute sequence
    flag_meanings: str
        space separated list of flag name use to convert data
    flag_values: list[int]
        list of value corresponding to flag meaning
    """

    def __init__(self, url: str | AnyPath, *args: Any, **kwargs: Any):
        super().__init__(url, args, kwargs)
        self.flag_values: Optional[list[int]] = None
        self.flag_meanings: Optional[list[str]] = None

    def open(
        self,
        mode: OpeningMode = "r",
        chunk_sizes: Optional[ChunkType] = None,
        *,
        reader_cls: str = "",
        attr_name: str = "",
        index: Optional[Any] = None,
        flag_meanings: Optional[list[Any]] = None,
        flag_values: Optional[list[int]] = None,
        **kwargs: Any,
    ) -> "EOAccessor":
        """Open the store in the given mode

        Parameters
        ----------
        mode: OpeningMode , optional
            mode to open the store, default to OPEN
        chunk_sizes: optional[Chunk]
            chunking to apply
        reader_cls: str
            full python path to the store class (ex: eopf.product.store.datatree_store.EODataTreeStore)
        attr_name: str
            name of the attribute to convert
        index: any, optional
            index to extract on the attribute sequence
        flag_meanings: list[Any] | None
            space separated list of flag name use to convert data
        flag_values: list[int]| None
            list of value corresponding to flag meaning
        **kwargs: Any
            extra kwargs of open for wrapped store
        """
        super().open(
            mode,
            chunk_sizes,
            reader_cls=reader_cls,
            attr_name=attr_name,
            index=index,
            **kwargs,
        )
        self.flag_meanings = flag_meanings
        if flag_values is None:
            self.flag_values = []
        else:
            self.flag_values = flag_values
        return self

    def get_data(self, key: str, **kwargs: Any) -> "DataArray":
        """

        Parameters
        ----------
        key : extract the attributes from the store[key] data and apply the flags

        Returns
        -------
        An EOVariable with data filled with attribute values mapped to flags
        """
        data = self._apply_flags(self._extract_data(key))
        return DataArray(data=data)

    def _apply_flags(self, data: list[Any]) -> list[str | int]:
        """Map the given data values to flag values

        Parameters
        ----------
        data: list
            list of data to map

        Returns
        -------
        mapped list
        """
        """Convert flag meanings to stored flag values."""
        if self.flag_values is None or self.flag_meanings is None:
            raise ValueError("flag_values and flag_meanings must be defined")

        return [self.flag_values[self.flag_meanings.index(value)] for value in data]
