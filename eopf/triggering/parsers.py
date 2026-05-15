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

from __future__ import annotations

import importlib
import logging
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, Optional, TypeVar, Union

from dacite import Config, MissingValueError, WrongTypeError, from_dict

from eopf.common.functions_utils import AllowedMultiplicity
from eopf.common.type_utils import require_dask, require_distributed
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
from eopf.triggering.workflow_callbacks import (
    ExternalWorkflowCallback,
    WorkflowCallback,
    build_default_workflow_callbacks,
)

if TYPE_CHECKING:
    from eopf.dask_utils.dask_context_manager import DaskContext

T = TypeVar("T")


# -----------------------------------------------------------------------------
# Generic dacite loading
# -----------------------------------------------------------------------------


def _load_path(raw: str) -> Path:
    return Path(raw)


def build_dacite_config() -> Config:
    """Build the shared dacite configuration for raw dataclass deserialization."""
    return Config(
        strict=False,
        type_hooks={
            Path: _load_path,
        },
    )


def load_section(data: dict[str, Any], section: type[T]) -> T:
    """
    Deserialize a payload into a raw section dataclass.

    Parameters
    ----------
    data: dict[str, Any]
        Raw payload data.
    section: type[T]
        Target raw dataclass type.

    Returns
    -------
    T
        The deserialized raw dataclass.

    Raises
    ------
    TriggeringConfigurationError
        If the payload cannot be deserialized into the requested dataclass.
    """
    cfg = build_dacite_config()
    try:
        return from_dict(
            data_class=section,
            data=data,
            config=cfg,
        )
    except (MissingValueError, WrongTypeError) as e:
        raise TriggeringConfigurationError(f"Error on payload {e}") from e


# -----------------------------------------------------------------------------
# Raw dataclasses
# -----------------------------------------------------------------------------


@dataclass
class BreakPointRaw:
    ids: list[str]
    all: bool = False
    breakpoints_params: dict[str, Any] = field(default_factory=dict)
    folder: Optional[str] = None


@dataclass
class BreakPointSectionRaw:
    breakpoints: Optional[BreakPointRaw] = None


@dataclass
class ConfigFilesSection:
    config: list[Path] = field(default_factory=list)


@dataclass
class DaskRaw:
    """Raw Dask context configuration parsed from workflow files."""

    cluster_type: str = "address"
    cluster_config: Optional[dict[str, Any]] = None
    client_config: Optional[dict[str, Any]] = None
    performance_report_file: Optional[Union[str, Path]] = None
    task_stream_file: Optional[Union[str, Path]] = None
    memory_sampler_file: Optional[Union[str, Path]] = None
    memory_sampler_config: Optional[dict[str, Any]] = None
    forward_worker_logger: Optional[str] = None
    forward_worker_logger_level: int = logging.NOTSET


@dataclass
class DaskContextSectionRaw:
    dask_context: Optional[DaskRaw] = None


@dataclass
class DaskConfigSectionRaw:
    dask_config: Optional[dict[str, Any]] = None


@dataclass
class DotEnvSection:
    dotenv: list[Path] = field(default_factory=list)


@dataclass
class ExternalModulesSection:
    external_modules: list[EOExternalModuleImportParserResult] = field(default_factory=list)


@dataclass
class GeneralConfigurationSection:
    general_configuration: dict[str, Any] = field(default_factory=dict)


@dataclass
class EOOutputRaw:
    """Raw output product declaration parsed from workflow files."""

    id: str
    path: str
    engine: str | None = None
    writer_params: dict[str, Any] = field(default_factory=dict)
    reopen_params: dict[str, Any] | None = None
    type: str = "file"
    apply_eoqc: bool = False


@dataclass
class EOInputRaw:
    """Raw input product declaration parsed from workflow files."""

    id: str
    path: str
    engine: str | None = None
    reader_params: dict[str, Any] = field(default_factory=dict)
    type: str = "file"
    regex: str | None = None
    multiplicity: AllowedMultiplicity | int | None = None


@dataclass
class EOADFRaw:
    id: str
    path: str
    adf_params: dict[str, Any] = field(default_factory=dict)


@dataclass
class EOIORaw:
    output_products: list[EOOutputRaw] = field(default_factory=list)
    input_products: list[EOInputRaw] = field(default_factory=list)
    adfs: list[EOADFRaw] = field(default_factory=list)


@dataclass
class EOIOSectionRaw:
    io: EOIORaw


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
    """Raw workflow unit declaration parsed from workflow files."""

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
class WorkflowSectionRaw:
    workflow: list[WorkflowRaw] = field(default_factory=list)


@dataclass
class WorkflowCallbackRaw:
    """Raw callback declaration parsed from the triggering payload."""

    module: str
    function: str
    parameters: dict[str, Any] = field(default_factory=dict)
    active: bool = True


@dataclass
class WorkflowCallbacksSectionRaw:
    """Raw workflow callback section parsed from the triggering payload."""

    workflow_callbacks: list[WorkflowCallbackRaw] = field(default_factory=list)


@dataclass
class TriggeringPayloadStructure:
    """Side-effect-free parsed structure of a triggering payload."""

    breakpoints: BreakPointSectionRaw
    config: ConfigFilesSection
    dask_config: DaskConfigSectionRaw
    dask_context: DaskContextSectionRaw
    dotenv: DotEnvSection
    external_modules: ExternalModulesSection
    general_configuration: GeneralConfigurationSection
    io: EOIOSectionRaw
    logging: LoggingFilesSection
    quality_control: QualityControlSection
    secret: SecretSection
    workflow: WorkflowSectionRaw
    workflow_callbacks: WorkflowCallbacksSectionRaw


def validate_triggering_payload_structure(payload: dict[str, Any]) -> TriggeringPayloadStructure:
    """Validate triggering payload structure without applying runtime side effects.

    This helper only deserializes payload sections into their raw dataclasses.
    It does not resolve environment variables, load dotenv/config/secret files,
    configure logging, activate breakpoints, import external modules, create
    Dask contexts, inspect stores, or instantiate processing units.
    """
    return TriggeringPayloadStructure(
        breakpoints=load_section(payload, BreakPointSectionRaw),
        config=load_section(payload, ConfigFilesSection),
        dask_config=load_section(payload, DaskConfigSectionRaw),
        dask_context=load_section(payload, DaskContextSectionRaw),
        dotenv=load_section(payload, DotEnvSection),
        external_modules=load_section(payload, ExternalModulesSection),
        general_configuration=load_section(payload, GeneralConfigurationSection),
        io=load_section(payload, EOIOSectionRaw),
        logging=load_section(payload, LoggingFilesSection),
        quality_control=load_section(payload, QualityControlSection),
        secret=load_section(payload, SecretSection),
        workflow=load_section(payload, WorkflowSectionRaw),
        workflow_callbacks=load_section(payload, WorkflowCallbacksSectionRaw),
    )


# -----------------------------------------------------------------------------
# Builders
# -----------------------------------------------------------------------------
def build_breakpoints(raw: BreakPointRaw | None) -> EOBreakPointParserResult | None:
    """
    Build the parsed breakpoint object from its raw representation.

    Parameters
    ----------
    raw: Optional[BreakPointRaw]
        Raw breakpoint configuration.

    Returns
    -------
    Optional[EOBreakPointParserResult]
        Parsed breakpoint result, or None if no breakpoint section is defined.
    """
    if raw is None:
        return None

    breakpoint_params = resolve_storage_options(raw.breakpoints_params)
    return EOBreakPointParserResult(
        ids=raw.ids,
        all=raw.all,
        folder=raw.folder,
        beakpoint_params=breakpoint_params,
    )


def build_dask_context(raw: Optional[DaskRaw]) -> DaskContext | nullcontext[None]:
    """
    Build the Dask context from its raw configuration.

    Parameters
    ----------
    raw: Optional[DaskRaw]
        Raw Dask context configuration.

    Returns
    -------
    DaskContext | nullcontext[None]
        Configured Dask context, or a null context if no Dask section is provided.

    Raises
    ------
    TriggeringConfigurationError
        If the Dask context cannot be created from the raw configuration.
    """
    if raw is None:
        return nullcontext()

    logger = logging.getLogger("eopf.triggering.parser")
    try:
        if raw.cluster_type == "disabled":
            raise TriggeringConfigurationError(
                "dask_context.cluster_type='disabled' was removed. "
                "Remove dask_context and use top-level dask_config, dask.yaml, or DASK_* environment variables "
                "for config-only Dask runs.",
            )
        require_dask("Dask context")
        require_distributed("Dask context")
        from eopf.dask_utils.dask_cluster_type import ClusterType
        from eopf.dask_utils.dask_context_manager import DaskContext

        return DaskContext(
            cluster_type=ClusterType(raw.cluster_type),
            cluster_config=raw.cluster_config,
            client_config=raw.client_config,
            performance_report_file=raw.performance_report_file,
            task_stream_file=raw.task_stream_file,
            memory_sampler_file=raw.memory_sampler_file,
            memory_sampler_config=raw.memory_sampler_config,
            forward_worker_logger=raw.forward_worker_logger,
            forward_worker_logger_level=raw.forward_worker_logger_level,
        )
    except Exception as e:
        logger.exception(f"Encountered an exception in Dask Context parsing : {e}")
        raise TriggeringConfigurationError(f"Error on dask context parsing : {e}") from e


def build_dask_config_context(raw: Optional[dict[str, Any]]) -> AbstractContextManager[None]:
    """
    Build a plain Dask config context from the top-level triggering payload.

    This is intentionally separate from DaskContext, which manages a
    distributed client/cluster lifecycle.
    """
    if raw is None:
        return nullcontext()

    return _dask_config_context(raw)


@contextmanager
def _dask_config_context(raw: dict[str, Any]) -> Iterator[None]:
    logger = logging.getLogger("eopf.triggering.parser")
    try:
        require_dask("Dask config")
        import dask.config

        with dask.config.set(raw):
            yield
    except Exception as e:
        logger.exception(f"Encountered an exception in Dask config parsing : {e}")
        raise TriggeringConfigurationError(f"Error on dask config parsing : {e}") from e


def build_output_product(raw: EOOutputRaw) -> EOOutputProductParserResult:
    """
    Build an output product parser result from its raw configuration.

    Parameters
    ----------
    raw: EOOutputRaw
        Raw output product configuration.

    Returns
    -------
    EOOutputProductParserResult
        Parsed output product result.

    Raises
    ------
    TriggeringConfigurationError
        If the store type or opening mode is invalid.
    """
    writer_params = resolve_storage_options(raw.writer_params)
    reopen_params = resolve_storage_options(raw.reopen_params) if raw.reopen_params is not None else None
    path_type = PathType(raw.type)
    if raw.engine is not None:
        writer_cls = EOWriterRegistry.get_by_name(raw.engine)
        if path_type is PathType.File:
            if not writer_cls.guess_can_write(raw.path):
                raise TriggeringConfigurationError(f"Engine {raw.engine} is not able to write {raw.path}")
    elif path_type in (PathType.Regex, PathType.Folder):
        raise TriggeringConfigurationError("engine param is mandatory in output desc type is regex or folder")
    else:
        writer_cls = EOWriterRegistry.get_by_target(raw.path)

    if "mode" in writer_params and writer_params["mode"] not in writer_cls.allowed_mode():
        raise TriggeringConfigurationError(f"{writer_params['mode']} not allowed by store {writer_cls.__name__}")

    return EOOutputProductParserResult(
        id=raw.id,
        path=raw.path,
        path_type=path_type,
        engine=raw.engine,
        writer_params=writer_params,
        reopen_params=reopen_params,
        apply_eoqc=raw.apply_eoqc,
    )


def build_input_product(raw: EOInputRaw) -> EOInputProductParserResult:
    """
    Build an input product parser result from its raw configuration.

    Parameters
    ----------
    raw: EOInputRaw
        Raw input product configuration.

    Returns
    -------
    EOInputProductParserResult
        Parsed input product result.

    Raises
    ------
    TriggeringConfigurationError
        If the store type is invalid.
    """
    path_type = PathType(raw.type)
    if path_type == PathType.File:
        assert_reader_available(raw.path, raw.engine)
    else:
        assert_reader_available(None, raw.engine)
    reader_params = resolve_storage_options(raw.reader_params)

    return EOInputProductParserResult(
        id=raw.id,
        path=raw.path,
        path_type=path_type,
        engine=raw.engine,
        reader_params=reader_params,
        regex=raw.regex,
        multiplicity=raw.multiplicity,
    )


def build_adf(raw: EOADFRaw) -> EOADFStoreParserResult:
    """
    Build an ADF parser result from its raw configuration.

    Parameters
    ----------
    raw: EOADFRaw
        Raw ADF configuration.

    Returns
    -------
    EOADFStoreParserResult
        Parsed ADF result.
    """
    adf_params = resolve_storage_options(raw.adf_params)
    return EOADFStoreParserResult(
        id=raw.id,
        path=raw.path,
        adf_params=adf_params,
    )


def _build_id_mapping(items: list[Any], section_name: str) -> dict[str, Any]:
    mapped = {}
    duplicated_ids = set()
    for item in items:
        if item.id in mapped:
            duplicated_ids.add(item.id)
        mapped[item.id] = item
    if duplicated_ids:
        raise TriggeringConfigurationError(
            f"Duplicated id(s) in io.{section_name}: {', '.join(sorted(duplicated_ids))}",
        )
    return mapped


def build_io(raw: EOIORaw) -> EOIOParserResult:
    """
    Build the IO parser result from its raw configuration.

    Parameters
    ----------
    raw: EOIORaw
        Raw IO configuration.

    Returns
    -------
    EOIOParserResult
        Parsed IO section result.
    """
    output_products = [build_output_product(item) for item in raw.output_products]
    input_products = [build_input_product(item) for item in raw.input_products]
    adfs = [build_adf(item) for item in raw.adfs]
    return EOIOParserResult(
        output_products=_build_id_mapping(output_products, "output_products"),
        input_products=_build_id_mapping(input_products, "input_products"),
        adfs=_build_id_mapping(adfs, "adfs"),
    )


def build_workflow_unit(raw: WorkflowRaw) -> Optional[WorkFlowUnitDescription]:
    """
    Build a workflow unit description from a raw workflow unit configuration.

    Parameters
    ----------
    raw: WorkflowRaw
        Raw workflow unit configuration.

    Returns
    -------
    Optional[WorkFlowUnitDescription]
        Built workflow unit description, or None if the unit is inactive.

    Raises
    ------
    TriggeringConfigurationError
        If the processing unit cannot be imported or instantiated.
    TriggerInvalidWorkflow
        If required inputs or ADFs are missing.
    """
    if not raw.active:
        return None
    # inactive → trivial object
    if not raw.active:
        return None

    # dynamic import
    try:
        module = importlib.import_module(raw.module)
        try:
            unit_class = getattr(module, raw.processing_unit)
            unit = unit_class(raw.name)
        except AttributeError as e:
            raise TriggeringConfigurationError(
                f"Class {raw.processing_unit} not found in module {raw.module} for workflow",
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
        raise TriggeringConfigurationError(f"Error while importing module {raw.module} : {type(e)} {e}") from e

    mode = raw.mode or unit.get_default_mode()

    # validations
    req_inputs = unit.get_mandatory_input_list(**raw.parameters)
    if not all(k in raw.inputs for k in req_inputs):
        raise TriggerInvalidWorkflow(
            f"Missing input for unit {raw.module}.{raw.processing_unit}:{raw.name},"
            f" provided {raw.inputs.keys()} "
            f"while requested {unit.get_mandatory_input_list(**raw.parameters)}",
        )

    req_adfs = unit.get_mandatory_adf_list(**raw.parameters)
    if not all(k in raw.adfs for k in req_adfs):
        raise TriggerInvalidWorkflow(
            f"Missing input adf for unit {raw.module}.{raw.processing_unit}:{raw.name}, "
            f"provided {raw.adfs.keys()} "
            f"while requested {unit.get_mandatory_adf_list(**raw.parameters)}",
        )

    return WorkFlowUnitDescription(
        raw.active,
        mode,
        unit,
        raw.inputs,
        raw.adfs,
        raw.outputs,
        raw.parameters,
        raw.step,
        raw.validate,
    )


def build_workflow_callbacks(raw_callbacks: list[WorkflowCallbackRaw]) -> list[WorkflowCallback]:
    """Build external workflow callbacks from payload declarations.

    Parameters
    ----------
    raw_callbacks
        Callback declarations from the ``workflow_callbacks`` payload section.

    Returns
    -------
    list[WorkflowCallback]
        Callable callback adapters ready to be registered on the workflow.

    Raises
    ------
    TriggeringConfigurationError
        If a callback module or callable cannot be imported.
    """
    callbacks: list[WorkflowCallback] = []
    for raw in raw_callbacks:
        if not raw.active:
            continue
        try:
            module = importlib.import_module(raw.module)
            callback = getattr(module, raw.function)
        except (ImportError, ModuleNotFoundError, AttributeError) as e:
            raise TriggeringConfigurationError(
                f"Error while importing workflow callback {raw.module}.{raw.function}: {type(e)} {e}",
            ) from e
        if not callable(callback):
            raise TriggeringConfigurationError(
                f"Workflow callback {raw.module}.{raw.function} is not callable",
            )
        callbacks.append(ExternalWorkflowCallback(callback=callback, parameters=raw.parameters))
    return callbacks


def build_workflow(
    raw_units: list[WorkflowRaw],
    callbacks: list[WorkflowCallback] | None = None,
) -> EOProcessorWorkFlow:
    """
    Build the workflow from its raw workflow unit definitions.

    Parameters
    ----------
    raw_units: list[WorkflowRaw]
        Raw workflow unit configurations.
    callbacks
        Workflow callbacks registered for execution events.

    Returns
    -------
    EOProcessorWorkFlow
        Built workflow object.
    """
    units = [build_workflow_unit(raw) for raw in raw_units]
    return EOProcessorWorkFlow(
        workflow_units=[unit for unit in units if unit is not None],
        callbacks=[*build_default_workflow_callbacks(), *(callbacks or [])],
    )
