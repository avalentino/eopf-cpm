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
"""Workflow planning and orchestration for triggering execution."""

from __future__ import annotations

import gc
import logging
import time
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

from eopf import EOConfiguration
from eopf.common.functions_utils import parse_flag_expr
from eopf.computing.types import MappingAuxiliary, MappingDataType
from eopf.dask_utils import clear_computation_interrupt, signal_computation_interrupt
from eopf.exceptions.error_handling import ERROR_POLICY_MAPPING, ErrorPolicy
from eopf.exceptions.errors import (
    TriggerInvalidWorkflow,
)
from eopf.qualitycontrol.eo_qc_processor import EOQCProcessor
from eopf.triggering.interfaces import EOIOParserResult, EOOutputProductParserResult, EOQCTriggeringConf
from eopf.triggering.workflow_callbacks import (
    WORKFLOW_EVENT_AFTER_UNIT,
    WORKFLOW_EVENT_BEFORE_UNIT,
    WORKFLOW_EVENT_ON_UNIT_ERROR,
    WORKFLOW_EVENT_SETUP,
    WORKFLOW_EVENT_TEARDOWN,
    WorkflowCallback,
    WorkflowCallbackContext,
)
from eopf.triggering.workflow_input import WorkflowInputManager
from eopf.triggering.workflow_output import WorkflowOutputManager
from eopf.triggering.workflow_plan import WorkflowPlan, WorkflowPlanner, WorkFlowUnitDescription
from eopf.triggering.workflow_progress import WorkflowProgressLogger
from eopf.triggering.workflow_pu_runner import WorkflowProcessingUnitRunner
from eopf.triggering.workflow_types import WorkflowExecutionReport, WorkflowUnitReport
from eopf.triggering.workflow_validation import WorkflowValidator
from eopf.triggering.workflow_writer import ProductWriter

if TYPE_CHECKING:
    from eopf.product.datatree_validation import ValidationMode

logger = logging.getLogger(__name__)


class EOProcessorWorkFlow:
    """Execute a prepared list of triggering processing units."""

    def __init__(
        self,
        *,
        workflow_units: Sequence[WorkFlowUnitDescription],
        callbacks: Sequence[WorkflowCallback] | None = None,
    ) -> None:
        """Build workflow execution state from unit descriptions and callbacks."""
        self._plan = WorkflowPlanner().build(workflow_units)
        self._input_manager = WorkflowInputManager(plan=self._plan)
        self._product_writer = ProductWriter()
        self._processing_unit_runner = WorkflowProcessingUnitRunner()
        self._validator = WorkflowValidator(plan=self._plan)
        self._callbacks = list(callbacks or [])
        self._last_teardown_metadata: dict[str, Any] = {}
        self._last_report = WorkflowExecutionReport(workflow_id="")

        # Error policy
        self._init_error_policy()

    def _init_error_policy(self) -> None:
        """Initialize the configured workflow error policy."""
        try:
            self._error_policy_handler: ErrorPolicy = ERROR_POLICY_MAPPING[EOConfiguration().triggering__error_policy]()
        except KeyError as exc:
            raise TriggerInvalidWorkflow(
                f"Error policy {EOConfiguration().triggering__error_policy} is not valid",
            ) from exc

    @property
    def plan(self) -> WorkflowPlan:
        """Return the prepared workflow plan."""
        return self._plan

    @property
    def error_count(self) -> int:
        """Return the number of errors collected by the workflow error policy."""
        return len(self._error_policy_handler.errors)

    @property
    def last_teardown_metadata(self) -> dict[str, Any]:
        """Return metadata collected at the end of the latest workflow execution."""
        return dict(self._last_teardown_metadata)

    def get_report(self) -> WorkflowExecutionReport:
        """Return the report for the latest workflow execution."""
        return self._last_report

    def emit_workflow_setup(self, metadata: Mapping[str, Any]) -> None:
        """Emit the workflow setup callback event."""
        self._run_callbacks(WORKFLOW_EVENT_SETUP, metadata=metadata)

    def emit_workflow_teardown(self, metadata: Mapping[str, Any]) -> None:
        """Emit the workflow teardown callback event."""
        try:
            self._run_callbacks(WORKFLOW_EVENT_TEARDOWN, metadata=metadata)
        except Exception as e:
            logger.exception("Workflow teardown callback has raised an exception")
            self._error_policy_handler.handle(e)

    def run_workflow(
        self,
        io_config: EOIOParserResult,
        eoqc_cfg: EOQCTriggeringConf | None,
        *,
        emit_lifecycle_callbacks: bool = True,
    ) -> None:
        """Open declared inputs, execute processing units, and write outputs.

        Parameters
        ----------
        io_config
            Resolved input, output, and ADF declarations from the triggering payload.
        eoqc_cfg
            Optional EOQC configuration applied to outputs requesting quality control.
        """
        # Reset error policy
        self._init_error_policy()
        # If datatree option then deactivate validation
        if bool(EOConfiguration().triggering__use_datatree):
            logger.debug("Datatree mode activated, deactivating validation")
            EOConfiguration()["triggering.validate_run"] = False

        # i/o config
        inputs_io_products = io_config.input_products
        inputs_io_adfs = io_config.adfs
        output_io_products = io_config.output_products
        workflow_id = str(EOConfiguration().get("triggering__id", "") or "")
        report = WorkflowExecutionReport(
            workflow_id=workflow_id,
            status="running",
            dry_run=bool(EOConfiguration().get("triggering__dry_run", False)),
            input_ids=list(inputs_io_products.keys()),
            adf_ids=list(inputs_io_adfs.keys()),
            output_ids=list(output_io_products.keys()),
        )
        self._last_report = report
        overall_start_time = time.perf_counter()

        # Validate the workflow consistency
        progress_logger = WorkflowProgressLogger.from_workflow_units(
            self._plan.workflow,
            input_product_count=len(inputs_io_products),
        )
        progress_logger.start()

        try:
            self._validator.validate(
                inputs_io_adfs,
                inputs_io_products,
                output_io_products,
            )
        except Exception as exc:
            report.status = "failed"
            report.exception_type = type(exc).__name__
            report.exception_message = str(exc)
            report.overall_seconds = time.perf_counter() - overall_start_time
            progress_logger.failed()
            raise

        if EOConfiguration().get("triggering__dry_run", False):
            try:
                self._input_manager.validate_input_references(inputs_io_products, inputs_io_adfs)
            except Exception as exc:
                report.status = "failed"
                report.exception_type = type(exc).__name__
                report.exception_message = str(exc)
                report.overall_seconds = time.perf_counter() - overall_start_time
                progress_logger.failed()
                raise
            self._log_dry_run_plan(inputs_io_products, inputs_io_adfs, output_io_products)
            progress_logger.complete()
            report.status = "dry_run"
            report.overall_seconds = time.perf_counter() - overall_start_time
            return

        # Instance EOQCProcessor
        if eoqc_cfg is not None:
            logger.debug("Instantiating EOQCProcessor")
            _eoqc_processor: EOQCProcessor = EOQCProcessor(
                config_folders=eoqc_cfg.config_folders,
                parameters=eoqc_cfg.parameters,
                update_attrs=eoqc_cfg.update_attrs,
                report_folder=eoqc_cfg.report_folder,
            )
        else:
            _eoqc_processor = EOQCProcessor()

        # Start timing
        logger.info("Opening input products")
        start_time = time.perf_counter()
        # Open input products
        try:
            io_opened_products: MappingDataType = self._input_manager.open_input_products(
                inputs_io_products,
            )
        except Exception as exc:
            report.status = "failed"
            report.exception_type = type(exc).__name__
            report.exception_message = str(exc)
            report.overall_seconds = time.perf_counter() - overall_start_time
            progress_logger.failed()
            raise
        elapsed = time.perf_counter() - start_time
        report.input_opening_seconds = elapsed
        minutes, seconds = divmod(elapsed, 60)
        logger.info(f"Opened input products in {int(minutes)}m {seconds:.2f}s")
        progress_logger.inputs_opened()

        # List ADFs
        io_interpreted_adf = self._input_manager.list_input_adfs(inputs_io_adfs)

        if workflow_id:
            logger.info("Starting workflow run with id %s", workflow_id)
        else:
            logger.info("Starting workflow run")

        try:
            from eopf.product.datatree_validation import ValidationMode  # pylint: disable=import-outside-toplevel

            self._run(
                inputs=io_opened_products,
                available_adfs=io_interpreted_adf,
                output_io_products=output_io_products,
                eoqc_processor=_eoqc_processor,
                validate=EOConfiguration().triggering__validate_run,
                validation_mode=parse_flag_expr(EOConfiguration().triggering__validate_mode, ValidationMode),
                progress_logger=progress_logger,
                emit_lifecycle_callbacks=emit_lifecycle_callbacks,
                report=report,
            )
        except Exception as exc:
            report.status = "failed"
            report.exception_type = type(exc).__name__
            report.exception_message = str(exc)
            report.overall_seconds = time.perf_counter() - overall_start_time
            progress_logger.failed()
            raise
        elapsed = time.perf_counter() - overall_start_time
        report.overall_seconds = elapsed
        minutes, seconds = divmod(elapsed, 60)

        # End of computation part
        logger.info(f"Computation finished and output products written in {int(minutes)}m {seconds:.2f}s")

    def _log_dry_run_plan(
        self,
        inputs_io_products: Mapping[str, Any],
        inputs_io_adfs: Mapping[str, Any],
        output_io_products: Mapping[str, EOOutputProductParserResult],
    ) -> None:
        """Log the validated execution plan without running processing units."""
        logger.info("Dry-run mode enabled: workflow validated; no products will be opened or written")
        logger.info(f"Dry-run declared inputs: {sorted(inputs_io_products)}")
        logger.info(f"Dry-run declared ADFs: {sorted(inputs_io_adfs)}")
        logger.info(f"Dry-run declared outputs: {sorted(output_io_products)}")
        for execution_index, unit_description in enumerate(self._plan.workflow, start=1):
            logger.info(
                f"Dry-run unit {execution_index}/{len(self._plan.workflow)}: {unit_description.identifier} "
                f"inputs={unit_description.inputs} adfs={unit_description.adfs} outputs={unit_description.outputs}",
            )

    def _run(
        self,
        inputs: MappingDataType,
        output_io_products: Mapping[str, EOOutputProductParserResult],
        eoqc_processor: EOQCProcessor,
        validate: bool,
        validation_mode: ValidationMode,
        available_adfs: MappingAuxiliary,
        progress_logger: WorkflowProgressLogger | None = None,
        emit_lifecycle_callbacks: bool = True,
        report: WorkflowExecutionReport | None = None,
    ) -> None:
        """Run the processing-unit loop against already opened input data.

        Parameters
        ----------
        inputs
            Opened input products keyed by payload input id.
        output_io_products
            Output declarations keyed by payload output id.
        eoqc_processor
            Quality-control processor used by the output manager.
        validate
            Whether processing units should run through validation-aware entrypoints.
        validation_mode
            Validation mode passed to validation-aware processing-unit calls.
        available_adfs
            Declared ADFs keyed by payload ADF id.
        """

        progress_logger = progress_logger or WorkflowProgressLogger.from_workflow_units(
            self._plan.workflow,
            input_product_count=len(inputs),
        )
        if report is not None:
            self._last_report = report

        output_manager = WorkflowOutputManager(
            plan=self._plan,
            product_writer=self._product_writer,
            product_opener=self._input_manager.open_product,
            initial_products=inputs,
            callback_runner=self._run_callbacks,
        )

        interrupted = False
        clear_computation_interrupt()
        try:
            self._emit_setup_if_requested(
                emit_lifecycle_callbacks,
                inputs=inputs,
                available_adfs=available_adfs,
                output_io_products=output_io_products,
            )
            self._run_units(
                available_adfs=available_adfs,
                eoqc_processor=eoqc_processor,
                output_io_products=output_io_products,
                output_manager=output_manager,
                progress_logger=progress_logger,
                validate=validate,
                validation_mode=validation_mode,
                report=report,
            )
        except KeyboardInterrupt:
            interrupted = True
            self._handle_keyboard_interrupt()
            raise
        finally:
            self._finalize_run(
                output_manager,
                progress_logger,
                emit_lifecycle_callbacks=emit_lifecycle_callbacks,
                interrupted=interrupted,
                report=report,
            )

    def _emit_setup_if_requested(
        self,
        emit_lifecycle_callbacks: bool,
        *,
        inputs: MappingDataType,
        available_adfs: MappingAuxiliary,
        output_io_products: Mapping[str, EOOutputProductParserResult],
    ) -> None:
        """Emit setup lifecycle callbacks for direct workflow execution."""
        if not emit_lifecycle_callbacks:
            return
        self.emit_workflow_setup(
            {
                "input_ids": list(inputs.keys()),
                "adf_ids": list(available_adfs.keys()),
                "output_ids": list(output_io_products.keys()),
                "workflow_id": EOConfiguration().get("triggering__id", ""),
            },
        )

    def _run_units(
        self,
        *,
        available_adfs: MappingAuxiliary,
        eoqc_processor: EOQCProcessor,
        output_io_products: Mapping[str, EOOutputProductParserResult],
        output_manager: WorkflowOutputManager,
        progress_logger: WorkflowProgressLogger,
        validate: bool,
        validation_mode: ValidationMode,
        report: WorkflowExecutionReport | None,
    ) -> None:
        """Run active workflow units in planned order."""
        for execution_index, unit_description in enumerate(self._plan.workflow):
            if not unit_description.active:
                logger.debug(f"{unit_description.processing_unit.identifier} is not activated")
                continue
            self._run_one_unit(
                available_adfs=available_adfs,
                eoqc_processor=eoqc_processor,
                execution_index=execution_index,
                output_io_products=output_io_products,
                output_manager=output_manager,
                progress_logger=progress_logger,
                unit_description=unit_description,
                validate=validate,
                validation_mode=validation_mode,
                report=report,
            )

    def _run_one_unit(
        self,
        *,
        available_adfs: MappingAuxiliary,
        eoqc_processor: EOQCProcessor,
        execution_index: int,
        output_io_products: Mapping[str, EOOutputProductParserResult],
        output_manager: WorkflowOutputManager,
        progress_logger: WorkflowProgressLogger,
        unit_description: WorkFlowUnitDescription,
        validate: bool,
        validation_mode: ValidationMode,
        report: WorkflowExecutionReport | None,
    ) -> None:
        """Run one workflow unit and apply the unit error policy."""
        unit_index: int | None = None
        try:
            unit_index = self._plan.punits_indices[unit_description.identifier]
            self._execute_unit(
                available_adfs=available_adfs,
                eoqc_processor=eoqc_processor,
                execution_index=execution_index,
                output_io_products=output_io_products,
                output_manager=output_manager,
                progress_logger=progress_logger,
                unit_description=unit_description,
                validate=validate,
                validation_mode=validation_mode,
                report=report,
            )
        except Exception as e:
            self._handle_unit_exception(e, unit_description, unit_index)

    def _execute_unit(
        self,
        *,
        available_adfs: MappingAuxiliary,
        eoqc_processor: EOQCProcessor,
        execution_index: int,
        output_io_products: Mapping[str, EOOutputProductParserResult],
        output_manager: WorkflowOutputManager,
        progress_logger: WorkflowProgressLogger,
        unit_description: WorkFlowUnitDescription,
        validate: bool,
        validation_mode: ValidationMode,
        report: WorkflowExecutionReport | None,
    ) -> None:
        """Execute one unit and persist its outputs."""
        progress_logger.unit_started(execution_index, unit_description)
        self._run_callbacks(
            WORKFLOW_EVENT_BEFORE_UNIT,
            unit_description,
            metadata={"unit_index": self._plan.punits_indices[unit_description.identifier]},
        )
        logger.debug(f"Available product {output_manager.available_products.keys()}")
        unit_start_time = time.perf_counter()
        unit_outputs = self._processing_unit_runner.run(
            available_adfs=available_adfs,
            output_manager=output_manager,
            unit_description=unit_description,
            validate=validate,
            validation_mode=validation_mode,
        )
        unit_processing_seconds = time.perf_counter() - unit_start_time
        progress_logger.unit_executed(execution_index, unit_description, unit_processing_seconds)
        output_handling_start_time = time.perf_counter()
        output_manager.handle_unit_outputs(
            eoqc_processor,
            output_io_products,
            unit_description,
            unit_outputs,
        )
        output_handling_seconds = time.perf_counter() - output_handling_start_time
        progress_logger.unit_outputs_handled(
            execution_index,
            unit_description,
            output_handling_seconds,
        )
        if report is not None:
            report.processing_seconds += unit_processing_seconds
            report.output_writing_seconds += output_handling_seconds
            report.units.append(
                WorkflowUnitReport(
                    identifier=str(unit_description.identifier),
                    processing_seconds=unit_processing_seconds,
                    output_writing_seconds=output_handling_seconds,
                    output_names=list(unit_outputs.keys()),
                ),
            )
        self._run_callbacks(
            WORKFLOW_EVENT_AFTER_UNIT,
            unit_description,
            metadata={
                "output_names": list(unit_outputs.keys()),
                "available_product_ids": list(output_manager.available_products.keys()),
                "available_store_instance_ids": list(output_manager.available_store_instances.keys()),
            },
        )
        del unit_outputs
        gc.collect()

    def _handle_unit_exception(
        self,
        error: Exception,
        unit_description: WorkFlowUnitDescription,
        unit_index: int | None,
    ) -> None:
        """Handle a processing unit exception according to workflow policy."""
        try:
            self._run_callbacks(
                WORKFLOW_EVENT_ON_UNIT_ERROR,
                unit_description,
                metadata={
                    "unit_index": unit_index,
                    "exception": error,
                    "exception_type": type(error).__name__,
                    "exception_message": str(error),
                },
            )
        except Exception as callback_error:
            logger.exception("Workflow on_unit_error callback has raised an exception")
            self._error_policy_handler.handle(callback_error)
        if unit_description.allowed_to_fail:
            logger.warning(
                f"Workflow unit {unit_description.identifier} failed but is marked "
                f"allowed_to_fail; continuing: {error}",
            )
            return
        logger.exception(f"{unit_description.processing_unit.identifier} has raised an exception")
        self._error_policy_handler.handle(error)

    def _handle_keyboard_interrupt(self) -> None:
        """Signal distributed tasks after a workflow keyboard interruption."""
        interrupt_signalled = signal_computation_interrupt()
        logger.warning("Workflow interrupted; signalling distributed tasks and cancelling pending output jobs")
        if not interrupt_signalled:
            return

        grace_period_value = EOConfiguration().get("triggering__interrupt_grace_period", 2.0)
        grace_period = 2.0 if grace_period_value is None else float(grace_period_value)
        if grace_period <= 0:
            return

        logger.info(
            "Waiting %.2fs for distributed tasks to observe the interruption event",
            grace_period,
        )
        time.sleep(grace_period)

    def _finalize_run(
        self,
        output_manager: WorkflowOutputManager,
        progress_logger: WorkflowProgressLogger,
        emit_lifecycle_callbacks: bool,
        *,
        interrupted: bool,
        report: WorkflowExecutionReport | None,
    ) -> None:
        """Flush pending writes, emit teardown, clear runtime state, and finalize errors."""
        try:
            progress_logger.flushing_outputs()
            flush_start_time = time.perf_counter()
            output_manager.close_store_instances(
                cancel_flush=interrupted or len(self._error_policy_handler.errors) != 0,
            )
            if report is not None:
                report.output_flush_seconds = time.perf_counter() - flush_start_time
            if not interrupted and len(self._error_policy_handler.errors) == 0:
                progress_logger.complete()
        except Exception as e:
            self._error_policy_handler.handle(e)
        teardown_metadata = {
            "error_count": len(self._error_policy_handler.errors),
            "available_product_ids": list(output_manager.available_products.keys()),
            "available_store_instance_ids": list(output_manager.available_store_instances.keys()),
            "store_instance_ids": list(output_manager.store_instances.keys()),
        }
        self._last_teardown_metadata = teardown_metadata
        if report is not None:
            report.error_count = len(self._error_policy_handler.errors)
            report.status = "failed" if interrupted or report.error_count else "completed"
            report.written_products = output_manager.written_products_report()
        if emit_lifecycle_callbacks:
            self.emit_workflow_teardown(teardown_metadata)
        output_manager.clear_runtime_state()
        self._error_policy_handler.finalize()

    def _run_callbacks(
        self,
        event: str,
        unit_description: WorkFlowUnitDescription | None = None,
        metadata: Mapping[str, Any] | None = None,
    ) -> None:
        """Run registered callbacks for a workflow event.

        Parameters
        ----------
        event
            Workflow event identifier.
        unit_description
            Unit related to the event, when applicable.
        metadata
            Lightweight event details exposed to callbacks.
        """
        context = WorkflowCallbackContext(
            event=event,
            plan=self._plan,
            unit=unit_description,
            metadata=dict(metadata or {}),
        )
        for callback in self._callbacks:
            callback(context)
