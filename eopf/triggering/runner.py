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
runner.py

Workflow runner

"""

from __future__ import annotations

import importlib
import logging
import sys
import time
from abc import ABC
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from eopf import EOConfiguration, __version__
from eopf.common.execution_status import reset_execution_status
from eopf.config.secrets_manager import SecretsManager
from eopf.exceptions.errors import TriggeringConfigurationError, TriggerInvalidWorkflow
from eopf.logging import (
    configure_logging_from_default,
    configure_logging_from_file,
    install_password_filter,
    reset_logging,
    set_dask_log_level,
    setup_basic_logging,
)
from eopf.triggering.interfaces import (
    EOBreakPointParserResult,
    EOExternalModuleImportParserResult,
    EOIOParserResult,
    EOQCTriggeringConf,
)
from eopf.triggering.parsers import (
    BreakPointSectionRaw,
    ConfigFilesSection,
    ContextManagersSectionRaw,
    DaskConfigSectionRaw,
    EOIOSectionRaw,
    ExternalModulesSection,
    GeneralConfigurationSection,
    LoggingFilesSection,
    ProductConventionRaw,
    ProductConventionSection,
    QualityControlSection,
    SecretSection,
    WorkflowCallbacksSectionRaw,
    WorkflowSectionRaw,
    build_breakpoints,
    build_context_managers,
    build_dask_config_context,
    build_io,
    build_workflow,
    build_workflow_callbacks,
    load_section,
    normalize_legacy_dask_context_section,
)
from eopf.triggering.workflow_types import WorkflowExecutionReport

if TYPE_CHECKING:
    from eopf.triggering.workflow import EOProcessorWorkFlow

logger = logging.getLogger(__name__)


EOConfiguration().register_requested_parameter(
    "triggering__validate_run",
    False,
    description="validate outputs of units",
)
EOConfiguration().register_requested_parameter(
    "triggering__dry_run",
    False,
    description="Validate and log the workflow plan without opening products, running units, or writing outputs",
)
EOConfiguration().register_requested_parameter(
    "triggering__validate_mode",
    "STRUCTURE",
    description=(
        "Validation mode, python Flags : STRUCTURE | METADATA, NONE, "
        "MODEL | METADATA, FULL (full validation). METADATA enforces "
        "the ProductConvention, including STAC and CPM metadata rules."
    ),
)
EOConfiguration().register_requested_parameter(
    "triggering__use_default_filename",
    True,
    description="Use default filename when using folder outputs, else use product.name",
)
EOConfiguration().register_requested_parameter(
    "triggering__use_basic_logging",
    False,
    description="Setup a basic logging",
)
EOConfiguration().register_requested_parameter(
    "triggering__load_default_logging",
    False,
    description="Load the default logging configuration from cpm",
)
EOConfiguration().register_requested_parameter(
    "triggering__logging_offuscate",
    True,
    description="Install the password filter after triggering logging setup",
)
EOConfiguration().register_requested_parameter(
    "triggering__load_default_configuration",
    True,
    description="Load the default EOConfiguration file before payload configuration files",
)
EOConfiguration().register_requested_parameter(
    "triggering__wait_before_exit",
    0,
    description="Wait N seconds at end of processing to analyze dask dashboard",
)
EOConfiguration().register_requested_parameter(
    "triggering__use_datatree",
    False,
    description="Use Datatree as product type in processor unit",
)

EOConfiguration().register_requested_parameter(
    "triggering__use_datatree_xarray",
    True,
    description="Use xarray.open_datatree directly to open dtree, otherwise iterate on zarr groups",
)

EOConfiguration().register_requested_parameter(
    "triggering__error_policy",
    "FAIL_FAST",
    description="Error handling policy : default to exit at first error",
)

EOConfiguration().register_requested_parameter(
    "triggering__create_temporary",
    True,
    description="Create a temporary folder if not already setup as EOTemporaryFolder singleton",
)

EOConfiguration().register_requested_parameter(
    "triggering__clean_temporary",
    default_value=True,
    description="Clean the temporary folder created by triggering",
)

EOConfiguration().register_requested_parameter(
    "triggering__temporary_shared",
    False,
    description="Ensure that the temporary folder is reachable from all the dask worker",
)
EOConfiguration().register_requested_parameter(
    "triggering__cache_writer_params",
    {},
    description="Writer parameters used for temporary workflow cache products",
)
EOConfiguration().register_requested_parameter(
    "triggering__cache_reader_params",
    {},
    description="Reader parameters used to reopen temporary workflow cache products",
)
EOConfiguration().register_requested_parameter(
    "triggering__progress_logging",
    True,
    description="Log coarse estimated workflow progress at triggering orchestration milestones",
)
EOConfiguration().register_requested_parameter(
    "triggering__output_generator_consumption",
    "round_robin",
    description=(
        "How iterable workflow outputs are consumed: round_robin randomly selects the next active generator, "
        "output_order consumes one item per generator in output order, and exhaustive consumes one generator fully "
        "before the next"
    ),
)
EOConfiguration().register_requested_parameter(
    "triggering__id",
    "",
    description="Identifier added to triggering startup logs and telemetry spans",
)
EOConfiguration().register_requested_parameter(
    "triggering__interrupt_grace_period",
    2.0,
    description="Seconds to wait after signalling distributed tasks before continuing SIGINT cleanup",
)


@dataclass
class ParsersResults:
    """
    Dataclass holding the overall parsers results
    """

    breakpoints: EOBreakPointParserResult | None
    general_config: dict[str, Any]
    processing_workflow: EOProcessorWorkFlow
    io_config: EOIOParserResult
    dask_config: dict[str, Any] | None
    context_managers: list[Any]
    logging_config: list[Path]
    config: list[Path]
    secret_files: list[Path]
    eoqc_config: EOQCTriggeringConf | None


class EORunner(ABC):
    """EORunner class implement workflow execution from a given payload"""

    def __init__(self, *, clean: bool = True) -> None:
        """
        Parameters
        ----------
        clean:
            If true, clear loaded ``EOConfiguration`` values and reset Python
            logging before loading the payload configuration. If false, keep
            the current process configuration and logging state.
        """
        self.clean = clean
        self.eotemp_trigger_created: bool = False
        self._payload_dir: Path | None = None
        self._working_dir: Path | None = None
        self._last_report = WorkflowExecutionReport(workflow_id="")

    def get_report(self) -> WorkflowExecutionReport:
        """Return the report for the latest execution."""
        return self._last_report

    def run_from_file(
        self,
        payload_file: Path | str,
        working_dir: Path | str | None = None,
    ) -> None:
        """

        Parameters
        ----------
        working_dir : optional working dir
        payload_file : yaml payload file

        Notes
        -----
        If working dir is not provided the working directory will be set to the payload_file.parent
        Thus all relative path will be resolved against it

        Returns
        -------
        None

        """
        from eopf.common.functions_utils import change_working_dir  # pylint: disable=import-outside-toplevel
        from eopf.triggering.payload_loader import (
            load_triggering_payload_file,  # pylint: disable=import-outside-toplevel
        )

        payload_dir = Path(payload_file).resolve().parent
        working_dir = Path(working_dir) if working_dir is not None else payload_dir
        payload = load_triggering_payload_file(payload_file)
        if working_dir is not None:
            logger.info(f"Changing working directory to : {working_dir}")
        with change_working_dir(working_dir):
            self.run(payload)

    def run(self, payload: dict[str, Any]) -> None:
        """Generic method that apply the algorithm of the processing unit
        from the payload and write the result product.

        Notes
        -----
        Any relative path in the payload will be resolved using the current working directory.

        Parameters
        ----------
        payload: dict[str, Any]
            dict of metadata to find and run the processing unit, create the output product
            and write it.
        """

        logger.debug(f" >> {EORunner.run.__qualname__}")
        reset_execution_status()
        logger.info(f"CPM Version {__version__}")
        self._last_report = WorkflowExecutionReport(workflow_id="")

        parsers_results = self.extract_from_payload_and_init_conf_logging(payload)
        workflow_id = EOConfiguration().get("triggering__id", "")
        if workflow_id:
            logger.info("Triggering workflow id: %s", workflow_id)
        # Create the temporary folder if needed
        self._create_temporary()
        workflow = parsers_results.processing_workflow
        workflow_started = False
        workflow_error: BaseException | None = None
        try:
            workflow.emit_workflow_setup(
                {
                    "input_ids": list(parsers_results.io_config.input_products.keys()),
                    "adf_ids": list(parsers_results.io_config.adfs.keys()),
                    "output_ids": list(parsers_results.io_config.output_products.keys()),
                    "workflow_id": workflow_id,
                },
            )
            workflow_started = True
            with ExitStack() as context_stack:
                context_stack.enter_context(build_dask_config_context(parsers_results.dask_config))
                for context_manager in parsers_results.context_managers:
                    context_stack.enter_context(context_manager)

                workflow.run_workflow(
                    parsers_results.io_config,
                    parsers_results.eoqc_config,
                    emit_lifecycle_callbacks=False,
                )

                # Wait to let the user check the local dask dashboard
                if not EOConfiguration().get("triggering__dry_run", False):
                    logger.info(f"Sleeping for {EOConfiguration().triggering__wait_before_exit}s")
                    time.sleep(EOConfiguration().triggering__wait_before_exit)
        except Exception as exc:
            workflow_error = exc
            raise
        finally:
            if workflow_started:
                teardown_metadata = workflow.last_teardown_metadata
                teardown_metadata["error_count"] = workflow.error_count + int(workflow_error is not None)
                if workflow_error is not None:
                    teardown_metadata["exception"] = workflow_error
                    teardown_metadata["exception_type"] = type(workflow_error).__name__
                    teardown_metadata["exception_message"] = str(workflow_error)
                workflow.emit_workflow_teardown(teardown_metadata)
                self._last_report = workflow.get_report()
                if workflow_error is not None:
                    self._last_report.status = "failed"
                    self._last_report.exception_type = type(workflow_error).__name__
                    self._last_report.exception_message = str(workflow_error)
                    self._last_report.error_count = teardown_metadata["error_count"]
                logger.info("%s", self._last_report.format())
            # clean-up temp dir if any and has been created by triggering
            self._clean_temporary()

    def _clean_temporary(self) -> None:
        """Clean the triggering temporary folder when this runner created it."""
        from eopf.common.temp_utils import EOTemporaryFolder  # pylint: disable=import-outside-toplevel

        if (
            EOTemporaryFolder.is_instantiated()
            and self.eotemp_trigger_created
            and EOConfiguration().get("triggering__clean_temporary", True)
        ):
            logger.info(f"Cleaning up temporary folder in : {EOTemporaryFolder().get()}")
            EOTemporaryFolder().cleanup()
            EOTemporaryFolder.clear()

    def _create_temporary(self) -> None:
        """Create and validate the triggering temporary folder when requested."""
        from eopf.common.temp_utils import EOTemporaryFolder  # pylint: disable=import-outside-toplevel

        # Temporary dictionary ?
        if EOConfiguration().get("triggering__create_temporary", True):
            self.eotemp_trigger_created = False
            if not EOTemporaryFolder.is_instantiated():
                self.eotemp_trigger_created = True
            temp_dir = EOTemporaryFolder(
                dont_clean=bool(EOConfiguration().get("triggering__clean_temporary", True)),
            ).get()
            if EOConfiguration().get("triggering__temporary_shared", False):
                from eopf.common.type_utils import module_available  # pylint: disable=import-outside-toplevel

                if module_available("distributed"):
                    from eopf.dask_utils.dask_helpers import (
                        is_worker_reachable,  # pylint: disable=import-outside-toplevel
                    )

                    reachable = is_worker_reachable(temp_dir)
                else:
                    reachable = temp_dir.exists()
                if not reachable:
                    raise TriggerInvalidWorkflow(f"Temporary folder {temp_dir} is not reachable from the workers !!!!")

    def extract_from_payload_and_init_conf_logging(self, payload: dict[str, Any]) -> ParsersResults:
        """Retrieve all the information from the given payload

        the payload should have this keys:

            * 'workflow': describe the processing workflow to run
            * 'breakpoints': configure workflow element as breakpoint
            * 'io': configure Input/Output element
            * 'context_managers': configure runtime context managers, such as Dask
            * 'logging': configure logging ( optional)
            * 'config' : configure all (optional)

        See :ref:`triggering-usage`

        Parameters
        ----------
        payload: dict[str, Any]

        Returns
        -------
        tuple:
            All component corresponding to the metadata
        """

        payload = normalize_legacy_dask_context_section(payload)
        from eopf.triggering.payload_loader import prepare_triggering_payload  # pylint: disable=import-outside-toplevel

        payload = prepare_triggering_payload(payload)
        if self.clean:
            # Clear process state so successive runs do not leak configuration or logging into each other.
            EOConfiguration().clear_loaded_configurations()
            reset_logging()
            SecretsManager.clear()
            from eopf.product.product_convention_provider import (  # pylint: disable=import-outside-toplevel
                reset_product_convention,
            )

            reset_product_convention()
        product_convention = load_section(payload, ProductConventionSection).product_convention
        self.configure_product_convention(
            product_convention.make_absolute() if product_convention is not None else None,
        )
        config, general_config, secret_files = self._load_eo_configuration(payload)

        logging_config: list[Path] = [
            log_conf.resolve() for log_conf in load_section(payload, LoggingFilesSection).logging
        ]
        self._setup_logging(logging_config)
        # Additional imports
        additional_imported_modules: list[EOExternalModuleImportParserResult] = load_section(
            payload,
            ExternalModulesSection,
        ).external_modules
        self.import_external_modules([a.make_absolute() for a in additional_imported_modules])
        # Breakpoint activation
        breakpoints = build_breakpoints(load_section(payload, BreakPointSectionRaw).breakpoints)
        EORunner.activate_breakpoints(breakpoints)
        # Load the other elements ( breakpoints, workflow, I/O)

        # Worflow stuff
        dask_config = load_section(payload, DaskConfigSectionRaw).dask_config
        context_managers = build_context_managers(load_section(payload, ContextManagersSectionRaw).context_managers)
        io_config = build_io(load_section(payload, EOIOSectionRaw).io)

        workflow_callbacks = build_workflow_callbacks(
            load_section(payload, WorkflowCallbacksSectionRaw).workflow_callbacks,
        )
        processing_workflow = build_workflow(
            load_section(payload, WorkflowSectionRaw).workflow,
            callbacks=workflow_callbacks,
        )
        eoqc_config = load_section(payload, QualityControlSection).eoqc

        return ParsersResults(
            breakpoints=breakpoints,
            general_config=general_config,
            processing_workflow=processing_workflow,
            io_config=io_config,
            dask_config=dask_config,
            context_managers=context_managers,
            logging_config=logging_config,
            config=config,
            secret_files=secret_files,
            eoqc_config=eoqc_config.make_absolute() if eoqc_config is not None else None,
        )

    def _setup_logging(self, logging_config: list[Path]) -> None:
        """Configure logging from payload and EOConfiguration settings."""
        logging_obfuscate = bool(EOConfiguration().get("triggering__logging_offuscate", True))
        use_basic_logging = bool(EOConfiguration().get("triggering__use_basic_logging", False))
        load_default_logging = bool(EOConfiguration().get("triggering__load_default_logging", default=False))
        self._validate_logging_configuration_options(
            use_basic_logging=use_basic_logging,
            load_default_logging=load_default_logging,
            logging_config=logging_config,
        )
        self._setup_basic_logging(logging_obfuscate)
        self._setup_file_logging(logging_config)
        if logging_obfuscate:
            install_password_filter()
        if EOConfiguration().has_value("logging__dask_level"):
            set_dask_log_level(EOConfiguration().logging__dask_level)

    @staticmethod
    def _setup_basic_logging(logging_obfuscate: bool) -> None:
        """Configure basic logging when requested."""
        if EOConfiguration().get("triggering__use_basic_logging", False):
            setup_basic_logging(
                level=EOConfiguration().get("logging__level", None),
                obfuscate=logging_obfuscate,
            )

    @staticmethod
    def _setup_file_logging(logging_config: list[Path]) -> None:
        """Configure logging from default and payload logging files."""
        disable_existing = EOConfiguration().get("logging__disable_existing_loggers", None)
        if EOConfiguration().get("triggering__load_default_logging", default=False):
            configure_logging_from_default(disable_existing_loggers=disable_existing)
        for log_conf in logging_config:
            configure_logging_from_file(
                log_conf.resolve(),
                disable_existing_loggers=disable_existing,
            )

    @staticmethod
    def _validate_logging_configuration_options(
        *,
        use_basic_logging: bool,
        load_default_logging: bool,
        logging_config: list[Path],
    ) -> None:
        """Validate mutually exclusive logging configuration modes."""
        if not use_basic_logging:
            return
        if load_default_logging:
            raise TriggeringConfigurationError(
                "triggering__use_basic_logging is incompatible with triggering__load_default_logging",
            )
        if logging_config:
            raise TriggeringConfigurationError(
                "triggering__use_basic_logging is incompatible with logging configuration files",
            )

    @staticmethod
    def _load_eo_configuration(payload: dict[str, Any]) -> tuple[list[Path], dict[str, Any], list[Path]]:
        """
        Load all the eoconfiguration relation element from the payload

        Parameters
        ----------
        payload: dict[str, Any] yaml payload loaded

        Returns
        -------
        (config file list, general_config dict, secret_files list)
        """
        # load the config
        from eopf.common.file_utils import make_absolute_path  # pylint: disable=import-outside-toplevel

        config = [conf.resolve() for conf in load_section(payload, ConfigFilesSection).config]
        general_config = dict(load_section(payload, GeneralConfigurationSection).general_configuration)
        if payload.get("id") is not None and "triggering__id" not in general_config:
            general_config["triggering__id"] = payload["id"]
        # register the provided configuration files
        for conf in config:
            EOConfiguration().load_file(conf)
        # secrets
        from eopf.config.secret_providers.file_secret_store import (
            FileSecretStore,  # pylint: disable=import-outside-toplevel
        )

        secret_files = [make_absolute_path(sec) for sec in load_section(payload, SecretSection).secret]
        # register the provided secret files
        secret_store = SecretsManager()
        for sec in secret_files:
            secret_provider = FileSecretStore(sec)
            secret_store.add_provider(secret_provider)
        # load the general config
        EOConfiguration().load_dict(general_config)
        if EOConfiguration().get("triggering__load_default_configuration", True):
            EOConfiguration().load_default_file(policy="old")
        return config, general_config, secret_files

    @staticmethod
    def activate_breakpoints(io_breakpoint: EOBreakPointParserResult | None) -> None:
        """
        Activate the corresponding breakpoints. If all or ALL in the list activate ALL breakpoints in the code
        Parameters
        ----------
        io_breakpoint : breakpoints data coming from parser

        Returns
        -------

        """
        if io_breakpoint is None:
            return
        io_breakpoint.make_absolute()

        if io_breakpoint.all:
            EOConfiguration()["breakpoints__activate_all"] = True
            return
        for brkp in io_breakpoint.ids:
            EOConfiguration()[f"breakpoints__{brkp}"] = True
        if io_breakpoint.folder is not None:
            EOConfiguration()["breakpoints__folder"] = io_breakpoint.folder
        if io_breakpoint.beakpoint_params is not None and "storage_options" in io_breakpoint.beakpoint_params:
            EOConfiguration()["breakpoints__storage_options"] = io_breakpoint.beakpoint_params["storage_options"]

    def import_external_modules(self, module_list: list[EOExternalModuleImportParserResult]) -> None:
        """
        Import external modules
        Parameters
        ----------
        module_list : list of modules to load

        Returns
        -------

        """
        global_dict = globals()
        for module in module_list:
            module_name = module.name
            module_folder = module.folder
            module_alias = module.alias if module.alias else module.name
            module_star_import = module.star_import
            self._import_one_module(global_dict, module_alias, module_folder, module_name, module_star_import)

    def configure_product_convention(self, convention: ProductConventionRaw | None) -> None:
        """Configure the payload-declared product convention before any default convention lookup."""
        if convention is None:
            return

        global_dict = globals()
        module_alias = convention.module
        self._import_one_module(global_dict, module_alias, convention.folder, convention.module, False)
        module = global_dict[module_alias]
        try:
            convention_class = getattr(module, convention.convention)
        except AttributeError as err:
            raise TriggerInvalidWorkflow(
                f"Product convention {convention.convention} not found in module {convention.module}",
            ) from err

        from eopf.product.product_convention_provider import (  # pylint: disable=import-outside-toplevel
            configure_product_convention,
        )

        configure_product_convention(convention_class)

    def _import_one_module(
        self,
        global_dict: dict[str, Any],
        module_alias: str,
        module_folder: Path | None,
        module_name: str,
        module_star_import: bool,
    ) -> None:
        """Import one payload-declared external module."""
        try:
            # add folder to sys.path if provided
            if module_folder is not None:
                # Convert to absolute string path
                import_path = module_folder.resolve()
                if not import_path.exists():
                    raise TriggerInvalidWorkflow(
                        f"Import folder {import_path} does not exist",
                    )

                # Add to sys.path if not already present
                if str(import_path) not in sys.path:
                    logger.info(f"Adding {import_path} to sys.path for imports")
                    sys.path.insert(0, str(import_path))

            # Determine the name to use in the global namespace
            imported_module = importlib.import_module(module_name)
            global_dict[module_alias] = imported_module
            logger.info(f"Module {module_name} loaded successfully as {module_alias}")
            if module_star_import:
                # Optionally, you can also inject specific attributes of the module
                for attribute_name in dir(imported_module):
                    # don't load private attr
                    if not attribute_name.startswith("_"):
                        global_dict[attribute_name] = getattr(imported_module, attribute_name)
        except ModuleNotFoundError as err:
            raise TriggerInvalidWorkflow(f"Module {module_name} not found") from err
        except Exception as err:
            raise TriggerInvalidWorkflow(f"Error while importing module {module_name}: {err}") from err
