import enum
from dataclasses import dataclass
from typing import Any, Optional, Type, Union

from eopf import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.store import EOProductStore


class PathType(enum.Enum):
    Filename = "filename"
    Folder = "folder"
    Regex = "regex"


@dataclass
class EOBreakPointParserResult:
    ids: list[str]
    all: bool
    folder: str
    store_params: dict[str, Any]


@dataclass
class EOExternalModuleImportParserResult:
    name: str
    alias: str
    nested: bool


@dataclass
class EOOutputProductParserResult:
    id: str
    store_class: Type[EOProductStore]
    path: AnyPath
    type: PathType
    opening_mode: OpeningMode
    store_type: str
    store_params: dict[str, Any]
    apply_eoqc: bool


@dataclass
class EOInputProductParserResult:
    id: str
    store_class: Type[EOProductStore]
    path: AnyPath
    type: PathType
    store_type: str
    store_params: dict[str, Any]


@dataclass
class EOADFStoreParserResult:
    id: str
    path: AnyPath
    store_params: dict[str, Any]


@dataclass
class EOIOParserResult:
    output_products: list[EOOutputProductParserResult]
    input_products: list[EOInputProductParserResult]
    adfs: list[EOADFStoreParserResult]


@dataclass
class EOQCTriggeringConf:
    config_folder: str | None
    parameters: dict[str, Any] | None
    update_attrs: bool | None
    report_path: str | None
    config_path: str | None
    additional_config_folders: Optional[list[Union[AnyPath, str]]]
