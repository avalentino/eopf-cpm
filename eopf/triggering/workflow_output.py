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

"""Output retention and persistence management for triggering workflows."""

from __future__ import annotations

import gc
import logging
import re
import secrets
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from xarray import DataTree

from eopf import EOConfiguration
from eopf.common.file_utils import AnyPath
from eopf.common.temp_utils import EOTemporaryFolder
from eopf.computing.types import DataType, DataTypeValue, MappingDataType
from eopf.exceptions.errors import TriggeringConfigurationError, TriggerInvalidWorkflow
from eopf.qualitycontrol.eo_qc_processor import EOQCProcessor
from eopf.triggering.interfaces import EOOutputProductParserResult, PathType
from eopf.triggering.workflow_callbacks import (
    WORKFLOW_EVENT_AFTER_OUTPUT_WRITE_FLUSH,
    WORKFLOW_EVENT_AFTER_OUTPUT_WRITE_SUBMIT,
    WORKFLOW_EVENT_BEFORE_OUTPUT_WRITE_FLUSH,
    WORKFLOW_EVENT_BEFORE_OUTPUT_WRITE_SUBMIT,
    WORKFLOW_EVENT_ON_OUTPUT_WRITE_FLUSH_ERROR,
    WORKFLOW_EVENT_ON_OUTPUT_WRITE_SUBMIT_ERROR,
)
from eopf.triggering.workflow_types import (
    WORKFLOW_CACHE_OUTPUT,
    OutputWriteStatus,
    OutputWriteStatuses,
    WorkflowProducts,
    WrittenProductReport,
)
from eopf.triggering.workflow_writer import ProductWriter

if TYPE_CHECKING:
    from eopf.triggering.workflow_plan import WorkflowPlan, WorkFlowUnitDescription

logger = logging.getLogger(__name__)

WorkflowCallbackRunner = Callable[[str, "WorkFlowUnitDescription | None", Mapping[str, Any] | None], None]


class OutputGeneratorConsumption(StrEnum):
    """Supported iterable output consumption strategies."""

    ROUND_ROBIN = "round_robin"
    EXHAUSTIVE = "exhaustive"
    OUTPUT_ORDER = "output_order"


@dataclass
class ActiveOutputGenerator:
    """One lazy output stream consumed during output writing."""

    output_name: str
    iterator: Iterator[Any]
    output_io_param: EOOutputProductParserResult
    output_payload_id: str
    unit_description: WorkFlowUnitDescription
    eoqc_processor: EOQCProcessor


def _log_write_job_finished(store_result: OutputWriteStatus, *, action: str) -> None:
    """Log completion timing for delayed write jobs."""
    if not store_result.write_is_delayed:
        return
    finished_at = store_result.write_finished_at or time.perf_counter()
    logger.info(
        "%s write job for output %s (%s) in %.2fs",
        action,
        store_result.product_id,
        store_result.product_path,
        finished_at - store_result.write_started_at,
    )


class WorkflowOutputManager:
    """Manage workflow output persistence, retention, cache products, and store reuse."""

    def __init__(
        self,
        *,
        plan: WorkflowPlan,
        product_writer: ProductWriter,
        product_opener: Callable[..., DataType],
        initial_products: MappingDataType,
        callback_runner: WorkflowCallbackRunner | None = None,
    ) -> None:
        """Initialize output state for one workflow run."""
        self._plan = plan
        self._product_writer = product_writer
        self._product_opener = product_opener
        self._callback_runner = callback_runner
        self.available_products: WorkflowProducts = dict(initial_products)
        self.available_store_instances: OutputWriteStatuses = {}
        self.store_instances: OutputWriteStatuses = {}

    def resolve_product_input(self, prod_id: str) -> DataTypeValue:
        """Resolve a processing-unit input from memory or a previously written store."""
        if f"outputs.{prod_id}" in self.available_store_instances:
            return self._get_input_from_stores(prod_id)
        return self.available_products[prod_id]

    def handle_unit_outputs(
        self,
        eoqc_processor: EOQCProcessor,
        output_io_products: Mapping[str, EOOutputProductParserResult],
        unit_description: WorkFlowUnitDescription,
        unit_outputs: MappingDataType,
    ) -> None:
        """Persist declared outputs and retain intermediate products for downstream units."""
        active_generators: list[ActiveOutputGenerator] = []
        for output_payload_regex, output_payload_id in unit_description.outputs.items():
            matched = False
            for output_name in unit_outputs:
                if re.fullmatch(output_payload_regex, output_name):
                    matched = True
                    matched_output_payload_id = output_payload_id
                    logger.debug(
                        f"Matched {output_payload_id} with {unit_description.identifier}.{output_name}",
                    )
                    if output_payload_id == WORKFLOW_CACHE_OUTPUT:
                        output_io_param, matched_output_payload_id = self._cache_output_io_param(
                            output_name,
                            unit_description,
                        )
                    else:
                        output_io_param = output_io_products[output_payload_id]

                    self.available_store_instances[f"outputs.{matched_output_payload_id}"] = (
                        self.available_store_instances.get(
                            f"outputs.{matched_output_payload_id}",
                            [],
                        )
                    )

                    current_output = unit_outputs[output_name]
                    active_generator = self._handle_unit_output(
                        current_output,
                        output_name,
                        output_io_param,
                        matched_output_payload_id,
                        unit_description,
                        eoqc_processor,
                    )
                    if active_generator is not None:
                        active_generators.append(active_generator)
            if not matched:
                logger.warning(
                    f"{output_payload_regex} haven't match with any of {unit_description.identifier} outputs, "
                    f"available outputs : {unit_outputs.keys()}",
                )
        self._consume_output_generators(active_generators)
        if not self._plan.processing_units_weak_graph.is_leaf(self._plan.punits_indices[unit_description.identifier]):
            for unit_output in unit_outputs.items():
                # Keep direct in-memory references only while a later unit can consume them.
                self.available_products[f"{unit_description.identifier}.{unit_output[0]}"] = unit_output[1]

    def _handle_unit_output(
        self,
        current_output: DataTypeValue,
        output_name: str,
        output_io_param: EOOutputProductParserResult,
        output_payload_id: str,
        unit_description: WorkFlowUnitDescription,
        eoqc_processor: EOQCProcessor,
    ) -> ActiveOutputGenerator | None:
        """Validate and write one matched output value."""
        if not isinstance(current_output, DataTree) and isinstance(
            current_output,
            Iterable,
        ):
            logger.debug("Detected generator output: %s", output_name)
            self.store_instances[f"{unit_description.identifier}.{output_name}.{output_payload_id}"] = []
            return ActiveOutputGenerator(
                output_name=output_name,
                iterator=iter(current_output),
                output_io_param=output_io_param,
                output_payload_id=output_payload_id,
                unit_description=unit_description,
                eoqc_processor=eoqc_processor,
            )
        if isinstance(current_output, DataTree):
            store_instance = self._write_output(
                current_output,
                eoqc_processor=eoqc_processor,
                output_io_param=output_io_param,
                output_id=output_io_param.id,
                output_name=output_name,
                unit_description=unit_description,
            )
            self.store_instances[f"{unit_description.identifier}.{output_name}.{output_payload_id}"] = [
                store_instance,
            ]
            self.available_store_instances[f"outputs.{output_payload_id}"].append(store_instance)
            return None
        raise TriggerInvalidWorkflow(f"Output {output_name} is not a valid output DataType")

    def _consume_output_generators(self, active_generators: list[ActiveOutputGenerator]) -> None:
        """Consume lazy output streams according to triggering__output_generator_consumption."""
        if not active_generators:
            return

        raw_mode = str(
            EOConfiguration().get(
                "triggering__output_generator_consumption",
                OutputGeneratorConsumption.ROUND_ROBIN.value,
            ),
        )
        try:
            mode = OutputGeneratorConsumption(raw_mode)
        except ValueError as exc:
            raise TriggeringConfigurationError(
                "Invalid triggering__output_generator_consumption="
                f"{raw_mode!r}. Expected one of {[mode.value for mode in OutputGeneratorConsumption]}",
            ) from exc

        if mode == OutputGeneratorConsumption.EXHAUSTIVE:
            self._consume_output_generators_exhaustively(active_generators)
            return

        if mode == OutputGeneratorConsumption.OUTPUT_ORDER:
            self._consume_output_generators_in_output_order(active_generators)
            return

        self._consume_output_generators_round_robin(active_generators)

    def _consume_next_generated_output(self, active_generator: ActiveOutputGenerator) -> bool:
        try:
            eo_data = next(active_generator.iterator)
        except StopIteration:
            logger.debug("Output generator exhausted: %s", active_generator.output_name)
            return False
        except Exception as exc:
            logger.exception("Failed while consuming output generator: %s", active_generator.output_name)
            raise TriggerInvalidWorkflow(
                f"Failed while consuming output generator {active_generator.output_name!r}",
            ) from exc

        logger.debug("Writing generated item from output: %s", active_generator.output_name)
        self._write_generated_output(eo_data, active_generator)
        return True

    def _consume_output_generators_exhaustively(self, active_generators: list[ActiveOutputGenerator]) -> None:
        for active_generator in active_generators:
            while self._consume_next_generated_output(active_generator):
                pass

    def _consume_output_generators_in_output_order(self, active_generators: list[ActiveOutputGenerator]) -> None:
        while active_generators:
            active_generators = [
                active_generator
                for active_generator in active_generators
                if self._consume_next_generated_output(active_generator)
            ]

    def _consume_output_generators_round_robin(self, active_generators: list[ActiveOutputGenerator]) -> None:
        while active_generators:
            active_generator = secrets.choice(active_generators)
            if not self._consume_next_generated_output(active_generator):
                active_generators.remove(active_generator)

    def _write_generated_output(self, eo_data: Any, active_generator: ActiveOutputGenerator) -> None:
        if not isinstance(eo_data, DataTree):
            raise TriggerInvalidWorkflow(
                f"Output {active_generator.output_name} contains invalid data : "
                f"{type(eo_data)} {type(active_generator.iterator)}",
            )
        store_instance = self._write_output(
            eo_data,
            eoqc_processor=active_generator.eoqc_processor,
            output_io_param=active_generator.output_io_param,
            output_id=active_generator.output_io_param.id,
            output_name=active_generator.output_name,
            unit_description=active_generator.unit_description,
        )
        self.store_instances[
            f"{active_generator.unit_description.identifier}."
            f"{active_generator.output_name}."
            f"{active_generator.output_payload_id}"
        ].append(store_instance)
        self.available_store_instances[f"outputs.{active_generator.output_payload_id}"].append(store_instance)

    def _write_output(
        self,
        eo_data: DataType,
        *,
        eoqc_processor: EOQCProcessor,
        output_io_param: EOOutputProductParserResult,
        output_id: str,
        output_name: str,
        unit_description: WorkFlowUnitDescription,
    ) -> OutputWriteStatus:
        """Write one output and emit write submit callbacks."""
        metadata = {
            "output_id": output_id,
            "output_name": output_name,
            "output_path": output_io_param.path,
            "engine": output_io_param.engine,
            "path_type": output_io_param.path_type.value,
            "apply_eoqc": output_io_param.apply_eoqc,
            "product_name": eo_data.name,
        }
        self._run_callback(WORKFLOW_EVENT_BEFORE_OUTPUT_WRITE_SUBMIT, unit_description, metadata)
        try:
            store_instance = self._product_writer.write(
                eo_data,
                eoqc_processor=eoqc_processor,
                engine=output_io_param.engine,
                writer_params=output_io_param.writer_params,
                reopen_params=output_io_param.reopen_params,
                output_id=output_io_param.id,
                output_type=output_io_param.path_type,
                output_path=output_io_param.path,
                apply_eoqc=output_io_param.apply_eoqc,
            )
            store_instance.unit_identifier = str(unit_description.identifier)
            store_instance.output_name = output_name
        except Exception as exc:
            self._run_callback(
                WORKFLOW_EVENT_ON_OUTPUT_WRITE_SUBMIT_ERROR,
                unit_description,
                {
                    **metadata,
                    "exception": exc,
                    "exception_type": type(exc).__name__,
                    "exception_message": str(exc),
                },
            )
            raise

        self._run_callback(
            WORKFLOW_EVENT_AFTER_OUTPUT_WRITE_SUBMIT,
            unit_description,
            {
                **metadata,
                "product_path": store_instance.product_path,
                "write_is_delayed": store_instance.write_is_delayed,
            },
        )
        return store_instance

    @staticmethod
    def _cache_output_io_param(
        output_name: str,
        unit_description: WorkFlowUnitDescription,
    ) -> tuple[EOOutputProductParserResult, str]:
        """Build a temporary output declaration for cache-only workflow outputs."""
        if EOConfiguration().get("triggering__create_temporary", True):
            output_payload_id = f"{unit_description.identifier}.{output_name}"
            temp_folder: AnyPath = EOTemporaryFolder().get_uuid_subfolder()
            xarray_path, xarray_storage_options = temp_folder.get_url_and_params()
            writer_params = dict(EOConfiguration().get("triggering__cache_writer_params", {}) or {})
            reader_params = dict(EOConfiguration().get("triggering__cache_reader_params", {}) or {})
            if "storage_options" in xarray_storage_options:
                writer_params["storage_options"] = xarray_storage_options["storage_options"]
                reader_params["storage_options"] = xarray_storage_options["storage_options"]
            output_io_param = EOOutputProductParserResult(
                writer_params=writer_params,
                reopen_params=reader_params,
                id=output_payload_id,
                path_type=PathType.Folder,
                engine="cpm_zarr",
                path=xarray_path,
                apply_eoqc=False,
            )
        else:
            raise TriggeringConfigurationError("Requested CACHE writing but triggering__create_temporary==False")
        return output_io_param, output_payload_id

    def _get_input_from_stores(
        self,
        prod_id: str,
    ) -> DataTypeValue:
        """Wait for previous writes, reopen their products, and return them as inputs."""
        output_product_statuses = self.available_store_instances[f"outputs.{prod_id}"]
        logger.info(f"Reusing previous outputs : {output_product_statuses}")
        if len(output_product_statuses) > 1:
            input_products = []
            for prod_tuple in self.available_store_instances[f"outputs.{prod_id}"]:
                if prod_tuple.job is not None:
                    logger.info(
                        f"Previous job {prod_tuple.job} is not finished, closing it",
                    )
                    self._flush_write_job(prod_tuple, action="Finished pending")
                reader_params = self._get_reopen_params(prod_tuple)
                input_products.append(
                    self._product_opener(
                        reader_params=reader_params,
                        engine=None,
                        path=prod_tuple.product_path,
                        product_id=prod_tuple.product_id,
                    ),
                )
            return input_products

        prod_tuple = self.available_store_instances[f"outputs.{prod_id}"][0]
        if prod_tuple.job is not None:
            self._flush_write_job(prod_tuple, action="Finished pending")

        return self._product_opener(
            reader_params=self._get_reopen_params(prod_tuple),
            engine=None,
            path=prod_tuple.product_path,
            product_id=prod_tuple.product_id,
        )

    @staticmethod
    def _get_reopen_params(prod_tuple: OutputWriteStatus) -> dict[str, Any]:
        """Return reader parameters for reopening a previously written output."""
        if prod_tuple.reopen_params is not None:
            return dict(prod_tuple.reopen_params)

        writer_params = dict(prod_tuple.writer_params or {})
        safe_keys = {"storage_options"}
        return {k: v for k, v in writer_params.items() if k in safe_keys}

    def close_store_instances(
        self,
        cancel_flush: bool = False,
    ) -> None:
        """Flush or cancel all pending output write jobs."""
        for output_unit_id, store_results in self.store_instances.items():
            logger.debug(f"Closing id : {output_unit_id}")
            logger.debug(f"Closing Stores: {store_results}")
            for store_result in store_results:
                if store_result.job is not None:
                    if cancel_flush:
                        store_result.job.cancel()
                    else:
                        self._flush_write_job(store_result, action="Finished")
                    gc.collect()
                    store_result.job = None
            store_results.clear()
        self.store_instances.clear()
        gc.collect()

    def written_products_report(self) -> list[WrittenProductReport]:
        """Return report entries for products written during the workflow run."""
        return [
            WrittenProductReport(
                product_id=store_result.product_id,
                path=store_result.product_path,
                unit_identifier=store_result.unit_identifier,
                output_name=store_result.output_name,
                engine=store_result.engine,
                write_total_seconds=store_result.write_total_seconds,
            )
            for store_results in self.available_store_instances.values()
            for store_result in store_results
        ]

    def clear_runtime_state(self) -> None:
        """Release retained products and store references owned by this run."""
        self.available_products.clear()
        self.available_store_instances.clear()

    def _flush_write_job(self, store_result: OutputWriteStatus, *, action: str) -> None:
        """Wait for one pending write job and emit flush callbacks."""
        metadata = self._write_status_metadata(store_result, action=action)
        self._run_callback(WORKFLOW_EVENT_BEFORE_OUTPUT_WRITE_FLUSH, None, metadata)
        try:
            if store_result.job is not None:
                store_result.job.result()
        except Exception as exc:
            self._run_callback(
                WORKFLOW_EVENT_ON_OUTPUT_WRITE_FLUSH_ERROR,
                None,
                {
                    **metadata,
                    "exception": exc,
                    "exception_type": type(exc).__name__,
                    "exception_message": str(exc),
                },
            )
            raise
        store_result.job = None
        if store_result.write_finished_at is None:
            store_result.write_finished_at = time.perf_counter()
        _log_write_job_finished(store_result, action=action)
        self._run_callback(WORKFLOW_EVENT_AFTER_OUTPUT_WRITE_FLUSH, None, metadata)

    @staticmethod
    def _write_status_metadata(store_result: OutputWriteStatus, *, action: str) -> dict[str, Any]:
        """Build callback metadata from an output write status."""
        return {
            "output_id": store_result.product_id,
            "product_name": store_result.product_name,
            "product_path": store_result.product_path,
            "engine": store_result.engine,
            "write_is_delayed": store_result.write_is_delayed,
            "action": action,
        }

    def _run_callback(
        self,
        event: str,
        unit_description: WorkFlowUnitDescription | None,
        metadata: Mapping[str, Any],
    ) -> None:
        """Run the optional workflow callback runner."""
        if self._callback_runner is None:
            return
        self._callback_runner(event, unit_description, metadata)
