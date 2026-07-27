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
types.py

Types for computing modules

"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from xarray import DataTree


@dataclass(slots=True)
class AuxiliaryDataFile:
    """
    AuxiliaryDataFile

    dataclass holding an ADF definition

    """

    name: str
    path: str
    adf_params: dict[str, Any] | None = None
    # Data pointer to store opened data or whatever you wants
    data_ptr: Any = None

    def __post_init__(self) -> None:
        if not isinstance(self.path, str):
            raise ValueError("Path must be a string")

    def __repr__(self) -> str:
        """
        string repr
        Returns
        -------

        """
        return f"ADF {self.name} : {self.path} : {self.data_ptr}"


type ADF = AuxiliaryDataFile
type MappingAuxiliary = Mapping[str, AuxiliaryDataFile]
type DataType = DataTree
type DataTypeValue = DataType | Iterable[DataType]
type MappingDataType = Mapping[str, DataTypeValue]
type MutableMappingDataType = dict[str, DataTypeValue]


def is_iterable(value: Any) -> bool:
    return isinstance(value, Iterable) and not isinstance(value, (DataTree, str, bytes, Mapping))
