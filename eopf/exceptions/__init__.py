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
"""Provide generic Exceptions and Warnings for eopf modules"""

# PEP 328 explicit relative imports are intentional here for package re-exports.
from .errors import (
    DaskProfilerError,
    EOContainerSetitemError,
    EOGroupExistError,
    EOObjectMultipleParentError,
    EOQCConfigMalformed,
    EOQCConfigMissing,
    EOQCInspectionMalformed,
    EOQCInspectionMissing,
    InvalidProductError,
    JSONParsingError,
    LoggingConfigurationDirDoesNotExist,
    LoggingConfigurationFileIsNotValid,
    LoggingConfigurationFileTypeNotSupported,
    LoggingConfigurationNotRegistered,
    LoggingDictConfigurationInvalid,
    MissingArgumentError,
    MissingConfigurationParameterError,
    ProductNotLoaded,
    ProgressConfigurationError,
    ProgressStepProgress,
    SingleThreadProfilerError,
    StoreMissingAttr,
    StoreNotDefinedError,
    StoreNotOpenError,
    TriggeringConfigurationError,
    XmlManifestNetCDFError,
    XmlParsingError,
)

__all__ = [
    "DaskProfilerError",
    "EOContainerSetitemError",
    "EOGroupExistError",
    "EOObjectMultipleParentError",
    "EOQCConfigMalformed",
    "EOQCConfigMissing",
    "EOQCInspectionMalformed",
    "EOQCInspectionMissing",
    "FormattingError",
    "InvalidProductError",
    "JSONParsingError",
    "LoggingConfigurationDirDoesNotExist",
    "LoggingConfigurationFileIsNotValid",
    "LoggingConfigurationFileTypeNotSupported",
    "LoggingConfigurationNotRegistered",
    "LoggingDictConfigurationInvalid",
    "MissingConfigurationParameterError",
    "ProductNotLoaded",
    "ProgressConfigurationError",
    "ProgressStepProgress",
    "SingleThreadProfilerError",
    "StoreMissingAttr",
    "StoreNotDefinedError",
    "StoreNotOpenError",
    "TriggeringConfigurationError",
    "XmlManifestNetCDFError",
    "XmlParsingError",
    "MissingArgumentError",
]
