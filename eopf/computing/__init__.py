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
eopf.computing module provide to re-engineered processor developers a
homogeneous API implementing advanced parallelism features whatever the execution context: HPC, Cloud or local.

"""

# PEP 328 explicit relative imports are intentional here for package re-exports.
from .abstract import (
    EOProcessingStep,
    EOProcessingUnit,
)
from .types import (
    ADF,
    AuxiliaryDataFile,
    DataType,
    DataTypeValue,
    MappingAuxiliary,
    MappingDataType,
    MutableMappingDataType,
)

__all__ = [
    "ADF",
    "AuxiliaryDataFile",
    "DataType",
    "DataTypeValue",
    "EOProcessingStep",
    "EOProcessingUnit",
    "MappingAuxiliary",
    "MappingDataType",
    "MutableMappingDataType",
]
