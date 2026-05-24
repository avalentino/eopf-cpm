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
"""Workflow planning and orchestration for triggering execution."""

from __future__ import annotations

import gc
import logging
import re
import time
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, List, Mapping, Optional, Sequence, Tuple

from eopf import EOConfiguration
from eopf.common.functions_utils import parse_flag_expr
from eopf.computing import EOProcessingUnit
from eopf.computing.types import MappingAuxiliary, MappingDataType
from eopf.computing.validation import validate_adf_keys, validate_input_keys
from eopf.computing.validation_model import EOProcessingModel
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
from eopf.triggering.workflow_pu_runner import WorkflowProcessingUnitRunner
from eopf.triggering.workflow_types import WORKFLOW_CACHE_OUTPUT
from eopf.triggering.workflow_validation import WorkflowValidator
from eopf.triggering.workflow_writer import ProductWriter

if TYPE_CHECKING:
    from eopf.product.datatree_validation import ValidationMode

logger = logging.getLogger(__name__)


class WorkflowProgressLogger:
    """Log coarse workflow progress estimates at stable orchestration milestones."""

    def __init__(self, total_units: int) -> None:
        self._total_units = max(total_units, 0)
        self._current_percent = 0
        self._terminal_logged = False

    @property
    def enabled(self) -> bool:
        return bool(EOConfiguration().get("triggering__progress_logging", True))

    def start(self) -> None:
        self._log(0, "starting workflow")

    def inputs_opened(self) -> None:
        self._log(10, "input products opened")

    def unit_started(self, unit_index: int, unit_description: WorkFlowUnitDescription) -> None:
        percent = self._unit_percent(unit_index, 0.0)
        self._log(
            percent,
            f"running unit {unit_index + 1}/{self._total_units}: {unit_description.identifier}",
        )

    def unit_executed(
        self,
        unit_index: int,
        unit_description: WorkFlowUnitDescription,
        elapsed_seconds: float,
    ) -> None:
        percent = self._unit_percent(unit_index, 0.6)
        self._log(
            percent,
            f"unit {unit_index + 1}/{self._total_units} run call completed: "
            f"{unit_description.identifier} in {elapsed_seconds:.2f}s",
        )

    def unit_outputs_handled(
        self,
        unit_index: int,
        unit_description: WorkFlowUnitDescription,
        elapsed_seconds: float,
    ) -> None:
        percent = self._unit_percent(unit_index, 1.0)
        self._log(
            percent,
            f"unit {unit_index + 1}/{self._total_units} outputs handled: "
            f"{unit_description.identifier} in {elapsed_seconds:.2f}s",
        )

    def flushing_outputs(self) -> None:
        self._log(90, "flushing pending output write jobs")

    def complete(self) -> None:
        self._log(100, "workflow completed")
        self._terminal_logged = True

    def failed(self) -> None:
        if not self.enabled or self._terminal_logged:
            return
        logger.info(f"Workflow progress: {self._current_percent}% - workflow failed before completion")
        self._terminal_logged = True

    def _unit_percent(self, unit_index: int, unit_fraction: float) -> int:
        if self._total_units == 0:
            return 80
        units_completed = unit_index + unit_fraction
        return 10 + int((units_completed / self._total_units) * 80)

    def _log(self, percent: int, message: str, note: str | None = None) -> None:
        enabled = self.enabled
        if not enabled:
            return
        percent = max(self._current_percent, min(percent, 100))
        self._current_percent = percent
        note_part = f" ({note})" if note else ""
        logger.info(f"Workflow progress: {percent}% - {message}{note_part}")


class Graph:
    """Class to represent a graph of Processing units"""

    def __init__(self, nb_vertices: int) -> None:
        self._graph: defaultdict[Any, Any] = defaultdict(list)  # dictionary containing adjacency List
        self.V = nb_vertices  # Number of vertices

    @property
    def graph(self) -> defaultdict[Any, Any]:
        return self._graph

    def add_edge(self, u: int, v: int) -> None:
        """Function to add an edge to graph"""

        self._graph[u].append(v)

    def is_root(self, u: int) -> bool:
        """
        It is a root if it has no parent
        """
        return len(self._graph[u]) == 0

    def is_leaf(self, u: int) -> bool:
        """
        It is a leaf if no one reference it in it's parent
        """
        return not any(u in v for v in self._graph.values())

    def topological_sort_util(self, v: int, visited: List[Any], stack: List[Any]) -> None:
        """A recursive function used by topological sort"""

        # Mark the current node as visited.
        visited[v] = True

        # Recur for all the vertices adjacent to this vertex
        for i in self._graph[v]:
            if visited[i] is False:
                self.topological_sort_util(i, visited, stack)

        # Push current vertex to stack which stores result
        stack.insert(0, v)

    def topological_sort(self) -> List[Any]:
        """The function to do Topological Sort. It uses recursive ``togopologicalSortUtil()``"""

        # Mark all the vertices as not visited
        visited = [False] * self.V
        stack: List[Any] = []

        # Call the recursive helper function to store Topological
        # Sort starting from all vertices one by one
        for i in range(self.V):
            if not visited[i]:
                self.topological_sort_util(i, visited, stack)

        # reverse the order to get the processing units righ execution order
        stack.reverse()
        return stack

    def has_cyclic_dependency(self) -> bool:
        """
        Detect of a graph has cyclic dependency

        Returns
        -------
        True if yes, False if not
        """
        # Colors to mark the status of each vertex during DFS
        WHITE = 0  # Not visited
        GRAY = 1  # Visited but not finished
        BLACK = 2  # Finished

        def dfs(v: int) -> None:
            nonlocal has_cycle
            visited[v] = GRAY

            for neighbor in self._graph[v]:
                if visited[neighbor] == WHITE:
                    dfs(neighbor)
                elif visited[neighbor] == GRAY:
                    has_cycle = True

            visited[v] = BLACK

        # Initialize visited array
        visited = [WHITE] * self.V
        has_cycle: bool = False

        # Start DFS from each unvisited node
        for node in range(self.V):
            if visited[node] == WHITE:
                dfs(node)

        return has_cycle


@dataclass
class WorkFlowUnitDescription:
    """Dataclass used to wrap EOProcessingUnit for triggering execution"""

    active: bool
    """ Is the unit activated """
    mode: str
    """ Mode of the processing unit """
    processing_unit: EOProcessingUnit
    """Wrapped EOProcessingUnit"""
    inputs: dict[str, str]
    """ Description of the inputs to use::

        "inputs": {
                    "processing_unit_input_name" : "I/O input id" | "source_processing_unit_name.outputname"
                   }

    """
    adfs: dict[str, str]
    """ Description of the input adfs to use::

        "adfs": {
                    "adf_input_name" : "I/O adf id"
                   }

    """
    outputs: dict[str, str]
    """ Description of the outputs to write::

        "outputs": { "processing_unit_output_name" : {"id" : "I/O id"} }

    """
    parameters: dict[str, Any]
    """all kwargs to use a execution time"""

    step: int
    """ Step integer number, just for information """

    validate: bool
    """ bool to enable/disable validation if activated in the triggering """

    allowed_to_fail: bool = False
    """Allow this unit to fail without failing the workflow."""

    @property
    def identifier(self) -> Any:
        return self.processing_unit.identifier


@dataclass
class WorkflowPlan:
    """Prepared workflow execution order and required I/O declarations."""

    workflow: list[WorkFlowUnitDescription]
    punits_indices: dict[Any, int]
    processing_units_graph: Graph
    processing_units_weak_graph: Graph
    requested_io_outputs: dict[str, list[str]]
    requested_io_inputs: dict[str, list[str]]
    requested_io_adfs: dict[str, list[str]]


class WorkflowPlanner:
    """Build the executable workflow plan from processing unit descriptions."""

    def build(self, workflow_units: Sequence[WorkFlowUnitDescription]) -> WorkflowPlan:
        """Create the execution plan and requested external I/O declarations.

        Parameters
        ----------
        workflow_units
            Processing-unit descriptions loaded from the triggering payload.

        Returns
        -------
        WorkflowPlan
            Ordered workflow and lookup structures needed during execution.
        """
        requested_io_outputs: dict[str, list[str]] = {}
        requested_io_inputs: dict[str, list[str]] = {}
        requested_io_adfs: dict[str, list[str]] = {}

        processing_units_names = [workflow_unit.identifier for workflow_unit in workflow_units if workflow_unit.active]
        if not processing_units_names:
            raise TriggerInvalidWorkflow("Workflow must contain at least one active processing unit")
        if len(set(processing_units_names)) != len(processing_units_names):
            raise TriggerInvalidWorkflow("Twice the same unit identifier in the workflow !!!!")

        (
            workflow,
            punits_indices,
            processing_units_graph,
            processing_units_weak_graph,
        ) = self._build_graphs(
            processing_units_names,
            requested_io_inputs,
            workflow_units,
        )
        self._build_requested_ios(
            workflow_units,
            requested_io_adfs,
            requested_io_outputs,
        )
        return WorkflowPlan(
            workflow=workflow,
            punits_indices=punits_indices,
            processing_units_graph=processing_units_graph,
            processing_units_weak_graph=processing_units_weak_graph,
            requested_io_outputs=requested_io_outputs,
            requested_io_inputs=requested_io_inputs,
            requested_io_adfs=requested_io_adfs,
        )

    def _build_requested_ios(
        self,
        workflow_units: Sequence[WorkFlowUnitDescription],
        requested_io_adfs: dict[str, list[str]],
        requested_io_outputs: dict[str, list[str]],
    ) -> None:
        # create vertices of the processing_units_graph
        for workflow_unit in workflow_units:
            if not workflow_unit.active:
                continue
            # create the list of adfs that will be requested in io section
            for adf_name, adf_id in workflow_unit.adfs.items():
                if any(
                    re.fullmatch(p, adf_name)
                    for p in workflow_unit.processing_unit.get_mandatory_adf_list(**workflow_unit.parameters)
                ):
                    requested_io_adfs[adf_id] = requested_io_adfs.get(adf_id, [])
                    requested_io_adfs[adf_id].append(f"{workflow_unit.identifier}.{adf_name}")
            # create the list of outputs that will be provided
            for output_name, output_id in workflow_unit.outputs.items():
                if output_id == WORKFLOW_CACHE_OUTPUT:
                    continue
                requested_io_outputs[output_id] = requested_io_outputs.get(output_id, [])
                requested_io_outputs[output_id].append(f"{workflow_unit.identifier}.{output_name}")

    def _build_graphs(
        self,
        processing_units_names: list[str],
        requested_io_inputs: dict[str, list[str]],
        workflow_units: Sequence[WorkFlowUnitDescription],
    ) -> Tuple[list[WorkFlowUnitDescription], dict[Any, int], Graph, Graph]:
        punits_indices, indexed_unit_workflow, output_of_units_dict = self._preprocess_mandatory(workflow_units)
        allowed_to_fail_units = {
            workflow_unit.identifier
            for workflow_unit in workflow_units
            if workflow_unit.active and workflow_unit.allowed_to_fail
        }
        processing_units_graph = Graph(len(punits_indices))
        processing_units_weak_graph = Graph(len(punits_indices))
        # create vertices of the processing_units_graph
        for workflow_unit in workflow_units:
            if not workflow_unit.active:
                continue

            # create the input/output dependency graph
            for unit_input_name, input_product_id in workflow_unit.inputs.items():
                self._add_unit_input_to_graph(
                    input_product_id,
                    output_of_units_dict,
                    processing_units_names,
                    punits_indices,
                    processing_units_graph,
                    processing_units_weak_graph,
                    requested_io_inputs,
                    allowed_to_fail_units,
                    unit_input_name,
                    workflow_unit,
                )
        if processing_units_graph.has_cyclic_dependency():
            raise TriggerInvalidWorkflow("Workflow has cyclic dependencies, only acyclic allowed")
        order = processing_units_graph.topological_sort()
        logger.debug(f"Dependency graph : {processing_units_graph.graph}")
        workflow = [indexed_unit_workflow[o] for o in order]
        return workflow, punits_indices, processing_units_graph, processing_units_weak_graph

    def _add_unit_input_to_graph(
        self,
        input_product_id: str,
        output_of_units_dict: dict[str, list[str]],
        processing_units_names: list[str],
        punits_indices: dict[Any, int],
        processing_units_graph: Graph,
        processing_units_weak_graph: Graph,
        requested_io_inputs: dict[str, list[str]],
        allowed_to_fail_units: set[Any],
        unit_input_name: str,
        workflow_unit: WorkFlowUnitDescription,
    ) -> None:
        # input id is either an I/O Id or <source_process_uni>.<outputid>
        pu_id = input_product_id.split(".")[0]
        if pu_id in processing_units_names:
            if pu_id in allowed_to_fail_units:
                self._validate_allowed_to_fail_dependency(pu_id, workflow_unit, input_product_id, unit_input_name)
            processing_units_graph.add_edge(
                punits_indices[workflow_unit.identifier],
                punits_indices[pu_id],
            )
            processing_units_weak_graph.add_edge(
                punits_indices[workflow_unit.identifier],
                punits_indices[pu_id],
            )
            return
        if input_product_id in output_of_units_dict:
            for unit_id in output_of_units_dict[input_product_id]:
                if unit_id != workflow_unit.identifier:
                    if unit_id in allowed_to_fail_units:
                        self._validate_allowed_to_fail_dependency(
                            unit_id,
                            workflow_unit,
                            input_product_id,
                            unit_input_name,
                        )
                    processing_units_graph.add_edge(
                        punits_indices[workflow_unit.identifier],
                        punits_indices[unit_id],
                    )
            return
        # create the list of products that will be requested in io section
        if any(
            re.fullmatch(p, unit_input_name)
            for p in workflow_unit.processing_unit.get_mandatory_input_list(
                **workflow_unit.parameters,
            )
        ):
            requested_io_inputs[input_product_id] = requested_io_inputs.get(
                input_product_id,
                [],
            )
            requested_io_inputs.get(input_product_id, []).append(
                f"{workflow_unit.identifier}.{unit_input_name}",
            )

    @staticmethod
    def _validate_allowed_to_fail_dependency(
        producer_unit_id: Any,
        consumer_unit: WorkFlowUnitDescription,
        input_product_id: str,
        unit_input_name: str,
    ) -> None:
        if producer_unit_id == consumer_unit.identifier:
            return
        is_mandatory = any(
            re.fullmatch(pattern, unit_input_name)
            for pattern in consumer_unit.processing_unit.get_mandatory_input_list(**consumer_unit.parameters)
        )
        if not is_mandatory:
            logger.warning(
                f"Workflow unit {consumer_unit.identifier} has optional input {unit_input_name} "
                f"wired to output {input_product_id} from allowed-to-fail unit {producer_unit_id}",
            )
            return
        raise TriggerInvalidWorkflow(
            f"Workflow unit {consumer_unit.identifier} depends on output {input_product_id} "
            f"from allowed-to-fail unit {producer_unit_id}",
        )

    def _preprocess_mandatory(
        self,
        workflow_units: Sequence[WorkFlowUnitDescription],
    ) -> Tuple[dict[Any, int], dict[int, WorkFlowUnitDescription], dict[str, list[str]]]:
        index = 0
        punits_indices = {}
        indexed_unit_workflow = {}
        output_of_units_dict: dict[str, list[str]] = {}
        # Build some infos and validate mandatory inputs of units
        for workflow_unit in workflow_units:
            if not workflow_unit.active:
                continue
            punits_indices[workflow_unit.identifier] = index
            indexed_unit_workflow[index] = workflow_unit
            index += 1
            model: EOProcessingModel | None = workflow_unit.processing_unit.processing_model()
            if model is not None:
                self._validate_io_keys(model, workflow_unit)

            for output in workflow_unit.outputs.items():
                output_of_units_dict.setdefault(output[1], [])
                output_of_units_dict[output[1]].append(workflow_unit.identifier)
        return punits_indices, indexed_unit_workflow, output_of_units_dict

    def _validate_io_keys(self, model: EOProcessingModel, workflow_unit: WorkFlowUnitDescription) -> None:
        try:
            validate_input_keys(
                model,
                list(workflow_unit.inputs.keys()),
                mode=workflow_unit.parameters.get("mode", None),
            )
        except (ValueError, KeyError) as e:
            raise TriggerInvalidWorkflow(
                f"Missing mandatory input for {workflow_unit.identifier}",
            ) from e

        try:
            validate_adf_keys(
                model,
                list(workflow_unit.adfs.keys()),
                mode=workflow_unit.parameters.get("mode", None),
            )
        except (ValueError, KeyError) as e:
            raise TriggerInvalidWorkflow(
                f"Missing mandatory adf for {workflow_unit.identifier}",
            ) from e


class EOProcessorWorkFlow:
    """Execute a prepared list of triggering processing units."""

    def __init__(
        self,
        *,
        workflow_units: Sequence[WorkFlowUnitDescription],
        callbacks: Sequence[WorkflowCallback] | None = None,
    ) -> None:
        self._plan = WorkflowPlanner().build(workflow_units)
        self._input_manager = WorkflowInputManager(plan=self._plan)
        self._product_writer = ProductWriter()
        self._processing_unit_runner = WorkflowProcessingUnitRunner()
        self._validator = WorkflowValidator(plan=self._plan)
        self._callbacks = list(callbacks or [])
        self._last_teardown_metadata: dict[str, Any] = {}

        # Error policy
        self._init_error_policy()

    def _init_error_policy(self) -> None:
        try:
            self._error_policy_handler: ErrorPolicy = ERROR_POLICY_MAPPING[EOConfiguration().triggering__error_policy]()
        except KeyError as exc:
            raise TriggerInvalidWorkflow(
                f"Error policy {EOConfiguration().triggering__error_policy} is not valid",
            ) from exc

    @property
    def plan(self) -> WorkflowPlan:
        return self._plan

    @property
    def error_count(self) -> int:
        """Return the number of errors collected by the workflow error policy."""
        return len(self._error_policy_handler.errors)

    @property
    def last_teardown_metadata(self) -> dict[str, Any]:
        """Return metadata collected at the end of the latest workflow execution."""
        return dict(self._last_teardown_metadata)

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
        eoqc_cfg: Optional[EOQCTriggeringConf],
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

        # Validate the workflow consistency
        progress_logger = WorkflowProgressLogger(total_units=len(self._plan.workflow))
        progress_logger.start()

        try:
            self._validator.validate(
                inputs_io_adfs,
                inputs_io_products,
                output_io_products,
            )
        except Exception:
            progress_logger.failed()
            raise

        if EOConfiguration().get("triggering__dry_run", False):
            try:
                self._input_manager.validate_input_references(inputs_io_products, inputs_io_adfs)
            except Exception:
                progress_logger.failed()
                raise
            self._log_dry_run_plan(inputs_io_products, inputs_io_adfs, output_io_products)
            progress_logger.complete()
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
        start_time = time.time()
        # Open input products
        try:
            io_opened_products: MappingDataType = self._input_manager.open_input_products(
                inputs_io_products,
            )
        except Exception:
            progress_logger.failed()
            raise
        elapsed = time.time() - start_time
        minutes, seconds = divmod(elapsed, 60)
        logger.info(f"Opened input products in {int(minutes)}m {seconds:.2f}s")
        progress_logger.inputs_opened()

        # List ADFs
        io_interpreted_adf = self._input_manager.list_input_adfs(inputs_io_adfs)

        workflow_id = EOConfiguration().get("triggering__id", "")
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
            )
        except Exception:
            progress_logger.failed()
            raise
        elapsed = time.time() - start_time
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

        progress_logger = progress_logger or WorkflowProgressLogger(total_units=len(self._plan.workflow))

        output_manager = WorkflowOutputManager(
            plan=self._plan,
            product_writer=self._product_writer,
            product_opener=self._input_manager.open_product,
            initial_products=inputs,
            callback_runner=self._run_callbacks,
        )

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
            )
        finally:
            self._finalize_run(output_manager, progress_logger, emit_lifecycle_callbacks)

    def _emit_setup_if_requested(
        self,
        emit_lifecycle_callbacks: bool,
        *,
        inputs: MappingDataType,
        available_adfs: MappingAuxiliary,
        output_io_products: Mapping[str, EOOutputProductParserResult],
    ) -> None:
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
    ) -> None:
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
    ) -> None:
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
    ) -> None:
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
        progress_logger.unit_executed(execution_index, unit_description, time.perf_counter() - unit_start_time)
        output_handling_start_time = time.perf_counter()
        output_manager.handle_unit_outputs(
            eoqc_processor,
            output_io_products,
            unit_description,
            unit_outputs,
        )
        progress_logger.unit_outputs_handled(
            execution_index,
            unit_description,
            time.perf_counter() - output_handling_start_time,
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

    def _finalize_run(
        self,
        output_manager: WorkflowOutputManager,
        progress_logger: WorkflowProgressLogger,
        emit_lifecycle_callbacks: bool,
    ) -> None:
        try:
            progress_logger.flushing_outputs()
            output_manager.close_store_instances(cancel_flush=len(self._error_policy_handler.errors) != 0)
            if len(self._error_policy_handler.errors) == 0:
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
