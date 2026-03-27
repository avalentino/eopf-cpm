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
parsers.py

parsers for all


"""

import importlib
from contextlib import nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional, Union

from dacite import Config, MissingValueError, WrongTypeError, from_dict

from eopf.common.functions_utils import AllowedMultiplicity
from eopf.dask_utils import DaskContext
from eopf.dask_utils.dask_cluster_type import get_enum_from_value
from eopf.exceptions import TriggeringConfigurationError
from eopf.exceptions.errors import TriggerInvalidWorkflow
from eopf.store.reader_dispatcher import assert_reader_available
from eopf.store.writer_registry import EOWriterRegistry
from eopf.triggering.general_utils import resolve_storage_options
from eopf.triggering.interfaces import (
    EOADFStoreParserResult,
    EOBreakPointParserResult,
    EOExternalModuleImportParserResult,
    EOInputProductParserResult,
    EOIOParserResult,
    EOOutputProductParserResult,
    EOQCTriggeringConf,
    PathType,
)
from eopf.triggering.workflow import EOProcessorWorkFlow, WorkFlowUnitDescription

# Abstracts


class YamlAdapter:
    KEY: str  # YAML key containing the section
    TARGET_CLASS: type  # final object type after hook

    @classmethod
    def hook(cls, raw: Any) -> Any:
        raise NotImplementedError


def build_dacite_config(section: type[YamlAdapter]) -> Config:
    return Config(strict=False, type_hooks={section.TARGET_CLASS: section.hook, Path: _load_path})


def _load_path(raw: str) -> Path:
    return Path(raw)


def load_section(data: Dict[str, Any], section: type[Any]) -> Any:
    if issubclass(section, YamlAdapter):
        cfg = build_dacite_config(section)
    else:
        cfg = Config(strict=False, type_hooks={Path: _load_path})
    try:
        return from_dict(
            data_class=section,
            data=data,
            config=cfg,
        )
    except (MissingValueError, WrongTypeError) as e:
        raise TriggeringConfigurationError(f"Error on payload {e}") from e


# Breakpoints


@dataclass
class BreakPointRaw:
    ids: list[str]
    all: bool = False
    store_params: dict[str, Any] = field(default_factory=dict)
    folder: Optional[str] = None


@dataclass
class BreakPointSection(YamlAdapter):
    breakpoints: Optional[EOBreakPointParserResult]

    KEY = "breakpoints"
    TARGET_CLASS = EOBreakPointParserResult

    @classmethod
    def hook(cls, raw: dict[str, Any]) -> EOBreakPointParserResult:
        raw_obj: BreakPointRaw = from_dict(BreakPointRaw, raw)
        store_params = resolve_storage_options(raw_obj.store_params)
        return EOBreakPointParserResult(
            ids=raw_obj.ids,
            all=raw_obj.all,
            folder=raw_obj.folder,
            storage_options=store_params,
        )


@dataclass
class ConfigFilesSection:
    config: list[Path] = field(default_factory=list)


@dataclass
class DaskRaw:
    cluster_type: str = "address"
    cluster_config: Optional[dict[str, Any]] = None
    client_config: Optional[dict[str, Any]] = None
    dask_config: Optional[dict[str, Any]] = None
    performance_report_file: Optional[Union[str, Path]] = None


@dataclass
class DaskContextSection(YamlAdapter):
    dask_context: DaskContext | nullcontext[None] = nullcontext()

    KEY = "dask_context"
    TARGET_CLASS = DaskContext

    @classmethod
    def hook(cls, raw: dict[str, Any]) -> DaskContext:
        raw_obj: DaskRaw = from_dict(DaskRaw, raw)

        return DaskContext(
            cluster_type=get_enum_from_value(raw_obj.cluster_type),
            cluster_config=raw_obj.cluster_config,
            client_config=raw_obj.client_config,
            dask_config=raw_obj.dask_config,
            performance_report_file=raw_obj.performance_report_file,
        )


@dataclass
class DotEnvSection:
    dotenv: list[Path] = field(default_factory=list)


@dataclass
class ExternalModulesSection:
    external_modules: Optional[list[EOExternalModuleImportParserResult]] = field(default_factory=list)


@dataclass
class GeneralConfigurationSection:
    general_configuration: dict[str, Any] = field(default_factory=dict)


# --- RAW dataclasses ---


@dataclass
class EOOutputRaw:
    id: str
    path: str
    engine: str | None = None
    writer_params: dict[str, Any] = field(default_factory=dict)
    reopen_params: dict[str, Any] | None = None
    type: str = "filename"
    apply_eoqc: bool = False


@dataclass
class EOInputRaw:
    id: str
    path: str
    engine: str | None = None
    reader_params: dict[str, Any] = field(default_factory=dict)
    type: str = "filename"
    regex: str | None = None
    multiplicity: AllowedMultiplicity | int | None = None


@dataclass
class EOADFRaw:
    id: str
    path: str
    adf_params: dict[str, Any] = field(default_factory=dict)


# --- Section classes ---
@dataclass
class EOOutputSection(YamlAdapter):
    KEY = "output_products"
    TARGET_CLASS = EOOutputProductParserResult

    @classmethod
    def hook(cls, raw: dict[str, Any]) -> EOOutputProductParserResult:
        raw_obj: EOOutputRaw = from_dict(EOOutputRaw, raw)

        writer_params = resolve_storage_options(raw_obj.writer_params)
        reopen_params = resolve_storage_options(raw_obj.reopen_params) if raw_obj.reopen_params is not None else None
        path_type = PathType(raw_obj.type)
        if raw_obj.engine is not None:
            writer_cls = EOWriterRegistry.get_by_name(raw_obj.engine)
            if path_type is PathType.Filename:
                if not writer_cls.guess_can_write(raw_obj.path):
                    raise TriggeringConfigurationError(f"Engine {raw_obj.engine} is not able to write {raw_obj.path}")
        elif path_type in (PathType.Regex, PathType.Folder):
            raise TriggeringConfigurationError("engine param is mandatory in output desc type is regex or folder")
        else:
            writer_cls = EOWriterRegistry.get_by_target(raw_obj.path)

        if "mode" in writer_params and writer_params["mode"] not in writer_cls.allowed_mode():
            raise TriggeringConfigurationError(f"{writer_params['mode']} not allowed by store {writer_cls.__name__}")

        return EOOutputProductParserResult(
            id=raw_obj.id,
            path=raw_obj.path,
            path_type=path_type,
            engine=raw_obj.engine,
            writer_params=writer_params,
            reopen_params=reopen_params,
            apply_eoqc=raw_obj.apply_eoqc,
        )


@dataclass
class EOInputSection(YamlAdapter):
    KEY = "input_products"
    TARGET_CLASS = EOInputProductParserResult

    @classmethod
    def hook(cls, raw: dict[str, Any]) -> EOInputProductParserResult:
        raw_obj: EOInputRaw = from_dict(EOInputRaw, raw)
        path_type = PathType(raw_obj.type)
        if path_type == PathType.Filename:
            assert_reader_available(raw_obj.path, raw_obj.engine)
        else:
            assert_reader_available(None, raw_obj.engine)
        reader_params = resolve_storage_options(raw_obj.reader_params)

        return EOInputProductParserResult(
            id=raw_obj.id,
            path=raw_obj.path,
            path_type=path_type,
            engine=raw_obj.engine,
            reader_params=reader_params,
            regex=raw_obj.regex,
            multiplicity=raw_obj.multiplicity,
        )


@dataclass
class EOADFSection(YamlAdapter):
    KEY = "adfs"
    TARGET_CLASS = EOADFStoreParserResult

    @classmethod
    def hook(cls, raw: dict[str, Any]) -> EOADFStoreParserResult:
        raw_obj: EOADFRaw = from_dict(EOADFRaw, raw)
        adf_params = resolve_storage_options(raw_obj.adf_params)
        return EOADFStoreParserResult(
            id=raw_obj.id,
            path=raw_obj.path,
            adf_params=adf_params,
        )


@dataclass
class EOIOSection(YamlAdapter):
    io: EOIOParserResult

    KEY = "io"
    TARGET_CLASS = EOIOParserResult

    @classmethod
    def hook(cls, raw: dict[str, Any]) -> EOIOParserResult:
        return EOIOParserResult(
            output_products=[EOOutputSection.hook(item) for item in raw["output_products"]],
            input_products=(
                [EOInputSection.hook(item) for item in raw.get("input_products", [])]
                if raw.get("input_products")
                else []
            ),
            adfs=[EOADFSection.hook(item) for item in raw.get("adfs", [])] if raw.get("adfs") else [],
        )


@dataclass
class LoggingFilesSection:
    logging: list[Path] = field(default_factory=list)


@dataclass
class QualityControlSection:
    eoqc: Optional[EOQCTriggeringConf] = None


@dataclass
class SecretSection:
    secret: list[Path] = field(default_factory=list)


@dataclass
class WorkflowRaw:
    name: str
    module: str
    processing_unit: str

    parameters: Dict[str, Any] = field(default_factory=dict)
    inputs: Dict[str, Any] = field(default_factory=dict)
    outputs: Dict[str, Any] = field(default_factory=dict)
    adfs: Dict[str, Any] = field(default_factory=dict)

    step: int = 0
    active: bool = True
    validate: bool = True
    mode: Optional[str] = None


@dataclass
class WorkflowSection(YamlAdapter):
    workflow: EOProcessorWorkFlow

    KEY = "workflow"
    TARGET_CLASS = EOProcessorWorkFlow

    @classmethod
    def hook(cls, raw: list[dict[str, Any]]) -> EOProcessorWorkFlow:
        units = [cls._convert_raw_to_unit(from_dict(WorkflowRaw, subraw)) for subraw in raw]

        return EOProcessorWorkFlow(
            workflow_units=[u for u in units if u is not None],
        )

    @classmethod
    def _convert_raw_to_unit(cls, raw_obj: WorkflowRaw) -> Optional[WorkFlowUnitDescription]:
        # inactive → trivial object
        if not raw_obj.active:
            return None

        # dynamic import
        try:
            module = importlib.import_module(raw_obj.module)
            try:
                unit_class = getattr(module, raw_obj.processing_unit)
                unit = unit_class(raw_obj.name)
            except AttributeError as e:
                raise TriggeringConfigurationError(
                    f"Class {raw_obj.processing_unit} not found in module {raw_obj.module} for workflow",
                ) from e
        except (
            ImportError,
            ModuleNotFoundError,
            SyntaxError,
            AttributeError,
            PermissionError,
            ValueError,
            TypeError,
            OSError,
            NameError,
        ) as e:
            raise TriggeringConfigurationError(f"Error while importing module {raw_obj.module} : {type(e)} {e}") from e

        mode = raw_obj.mode or unit.get_default_mode()

        # validations
        req_inputs = unit.get_mandatory_input_list(**raw_obj.parameters)
        if not all(k in raw_obj.inputs for k in req_inputs):
            raise TriggerInvalidWorkflow(
                f"Missing input for unit {raw_obj.module}.{raw_obj.processing_unit}:{raw_obj.name},"
                f" provided {raw_obj.inputs.keys()} "
                f"while requested {unit.get_mandatory_input_list(**raw_obj.parameters)}",
            )

        req_adfs = unit.get_mandatory_adf_list(**raw_obj.parameters)
        if not all(k in raw_obj.adfs for k in req_adfs):
            raise TriggerInvalidWorkflow(
                f"Missing input adf for unit {raw_obj.module}.{raw_obj.processing_unit}:{raw_obj.name}, "
                f"provided {raw_obj.adfs.keys()} "
                f"while requested {unit.get_mandatory_adf_list(**raw_obj.parameters)}",
            )

        return WorkFlowUnitDescription(
            raw_obj.active,
            mode,
            unit,
            raw_obj.inputs,
            raw_obj.adfs,
            raw_obj.outputs,
            raw_obj.parameters,
            raw_obj.step,
            raw_obj.validate,
        )
