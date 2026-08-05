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
"""Workflow planning types and dependency graph construction."""

from __future__ import annotations

import logging
import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from eopf.computing import EOProcessingUnit
from eopf.computing.validation import validate_adf_keys, validate_input_keys
from eopf.computing.validation_model import EOProcessingModel
from eopf.exceptions.errors import TriggerInvalidWorkflow
from eopf.triggering.workflow_types import WORKFLOW_CACHE_OUTPUT

logger = logging.getLogger(__name__)


class Graph:
    """Class to represent a graph of Processing units"""

    def __init__(self, nb_vertices: int) -> None:
        """Initialize an empty graph with the requested number of vertices."""
        self._graph: defaultdict[Any, Any] = defaultdict(list)
        self.V = nb_vertices

    @property
    def graph(self) -> defaultdict[Any, Any]:
        """Return the graph adjacency mapping."""
        return self._graph

    def add_edge(self, u: int, v: int) -> None:
        """Function to add an edge to graph"""
        self._graph[u].append(v)

    def is_root(self, u: int) -> bool:
        """Return whether a vertex has no parent."""
        return len(self._graph[u]) == 0

    def is_leaf(self, u: int) -> bool:
        """Return whether no vertex references this vertex."""
        return not any(u in v for v in self._graph.values())

    def topological_sort_util(self, v: int, visited: list[Any], stack: list[Any]) -> None:
        """A recursive function used by topological sort"""
        visited[v] = True
        for i in self._graph[v]:
            if visited[i] is False:
                self.topological_sort_util(i, visited, stack)
        stack.insert(0, v)

    def topological_sort(self) -> list[Any]:
        """The function to do Topological Sort. It uses recursive ``togopologicalSortUtil()``"""
        visited = [False] * self.V
        stack: list[Any] = []
        for i in range(self.V):
            if not visited[i]:
                self.topological_sort_util(i, visited, stack)
        stack.reverse()
        return stack

    def has_cyclic_dependency(self) -> bool:
        """Return whether the graph has a cyclic dependency."""
        white = 0
        gray = 1
        black = 2

        def dfs(v: int) -> None:
            """Visit one node and mark whether a cycle is found."""
            nonlocal has_cycle
            visited[v] = gray
            for neighbor in self._graph[v]:
                if visited[neighbor] == white:
                    dfs(neighbor)
                elif visited[neighbor] == gray:
                    has_cycle = True
            visited[v] = black

        visited = [white] * self.V
        has_cycle = False
        for node in range(self.V):
            if visited[node] == white:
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
    """Description of the inputs to use."""
    adfs: dict[str, str]
    """Description of the input ADFs to use."""
    outputs: dict[str, str]
    """Description of the outputs to write."""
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
        """Return the underlying processing unit identifier."""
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
        """Create the execution plan and requested external I/O declarations."""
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
        ) = self._build_graphs(processing_units_names, requested_io_inputs, workflow_units)
        self._build_requested_ios(workflow_units, requested_io_adfs, requested_io_outputs)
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
        """Collect external ADF and output identifiers requested by the workflow."""
        for workflow_unit in workflow_units:
            if not workflow_unit.active:
                continue
            for adf_name, adf_id in workflow_unit.adfs.items():
                if any(
                    re.fullmatch(p, adf_name)
                    for p in workflow_unit.processing_unit.get_mandatory_adf_list(**workflow_unit.parameters)
                ):
                    requested_io_adfs.setdefault(adf_id, [])
                    requested_io_adfs[adf_id].append(f"{workflow_unit.identifier}.{adf_name}")
            for output_name, output_id in workflow_unit.outputs.items():
                if output_id == WORKFLOW_CACHE_OUTPUT:
                    continue
                requested_io_outputs.setdefault(output_id, [])
                requested_io_outputs[output_id].append(f"{workflow_unit.identifier}.{output_name}")

    def _build_graphs(
        self,
        processing_units_names: list[str],
        requested_io_inputs: dict[str, list[str]],
        workflow_units: Sequence[WorkFlowUnitDescription],
    ) -> tuple[list[WorkFlowUnitDescription], dict[Any, int], Graph, Graph]:
        """Build dependency graphs and return the ordered active workflow."""
        punits_indices, indexed_unit_workflow, output_of_units_dict = self._preprocess_mandatory(workflow_units)
        allowed_to_fail_units = {
            workflow_unit.identifier
            for workflow_unit in workflow_units
            if workflow_unit.active and workflow_unit.allowed_to_fail
        }
        processing_units_graph = Graph(len(punits_indices))
        processing_units_weak_graph = Graph(len(punits_indices))
        for workflow_unit in workflow_units:
            if not workflow_unit.active:
                continue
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
        """Add one input dependency or requested external input to the plan."""
        pu_id = self._resolve_processing_unit_reference(input_product_id, processing_units_names)
        if pu_id is not None:
            if pu_id in allowed_to_fail_units:
                self._validate_allowed_to_fail_dependency(pu_id, workflow_unit, input_product_id, unit_input_name)
            processing_units_graph.add_edge(punits_indices[workflow_unit.identifier], punits_indices[pu_id])
            processing_units_weak_graph.add_edge(punits_indices[workflow_unit.identifier], punits_indices[pu_id])
            return
        if input_product_id in output_of_units_dict:
            self._add_producer_dependencies(
                input_product_id,
                output_of_units_dict,
                punits_indices,
                processing_units_graph,
                allowed_to_fail_units,
                unit_input_name,
                workflow_unit,
            )
            return
        self._add_requested_input(input_product_id, requested_io_inputs, unit_input_name, workflow_unit)

    @staticmethod
    def _resolve_processing_unit_reference(input_product_id: str, processing_units_names: Sequence[str]) -> str | None:
        """Return the referenced processing-unit id from a workflow input id."""
        for processing_unit_name in sorted(processing_units_names, key=len, reverse=True):
            if input_product_id == processing_unit_name or input_product_id.startswith(f"{processing_unit_name}."):
                return processing_unit_name
        return None

    def _add_producer_dependencies(
        self,
        input_product_id: str,
        output_of_units_dict: dict[str, list[str]],
        punits_indices: dict[Any, int],
        processing_units_graph: Graph,
        allowed_to_fail_units: set[Any],
        unit_input_name: str,
        workflow_unit: WorkFlowUnitDescription,
    ) -> None:
        """Add dependencies on upstream processing unit outputs."""
        for unit_id in output_of_units_dict[input_product_id]:
            if unit_id == workflow_unit.identifier:
                continue
            if unit_id in allowed_to_fail_units:
                self._validate_allowed_to_fail_dependency(unit_id, workflow_unit, input_product_id, unit_input_name)
            processing_units_graph.add_edge(punits_indices[workflow_unit.identifier], punits_indices[unit_id])

    @staticmethod
    def _add_requested_input(
        input_product_id: str,
        requested_io_inputs: dict[str, list[str]],
        unit_input_name: str,
        workflow_unit: WorkFlowUnitDescription,
    ) -> None:
        """Add an external input requested by a mandatory processing unit input."""
        if any(
            re.fullmatch(p, unit_input_name)
            for p in workflow_unit.processing_unit.get_mandatory_input_list(**workflow_unit.parameters)
        ):
            requested_io_inputs.setdefault(input_product_id, [])
            requested_io_inputs[input_product_id].append(f"{workflow_unit.identifier}.{unit_input_name}")

    @staticmethod
    def _validate_allowed_to_fail_dependency(
        producer_unit_id: Any,
        consumer_unit: WorkFlowUnitDescription,
        input_product_id: str,
        unit_input_name: str,
    ) -> None:
        """Reject mandatory dependencies on allowed-to-fail unit outputs."""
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
    ) -> tuple[dict[Any, int], dict[int, WorkFlowUnitDescription], dict[str, list[str]]]:
        """Index active units and validate declared mandatory I/O keys."""
        index = 0
        punits_indices = {}
        indexed_unit_workflow = {}
        output_of_units_dict: dict[str, list[str]] = {}
        for workflow_unit in workflow_units:
            if not workflow_unit.active:
                continue
            punits_indices[workflow_unit.identifier] = index
            indexed_unit_workflow[index] = workflow_unit
            index += 1
            model: EOProcessingModel | None = workflow_unit.processing_unit.processor_contract()
            if model is not None:
                self._validate_io_keys(model, workflow_unit)
            for output in workflow_unit.outputs.items():
                output_of_units_dict.setdefault(output[1], [])
                output_of_units_dict[output[1]].append(workflow_unit.identifier)
        return punits_indices, indexed_unit_workflow, output_of_units_dict

    def _validate_io_keys(self, model: EOProcessingModel, workflow_unit: WorkFlowUnitDescription) -> None:
        """Validate workflow-declared input and ADF keys against a processing model."""
        try:
            validate_input_keys(
                model,
                list(workflow_unit.inputs.keys()),
                mode=workflow_unit.parameters.get("mode", None),
            )
        except (ValueError, KeyError) as e:
            raise TriggerInvalidWorkflow(f"Missing mandatory input for {workflow_unit.identifier}") from e
        try:
            validate_adf_keys(
                model,
                list(workflow_unit.adfs.keys()),
                mode=workflow_unit.parameters.get("mode", None),
            )
        except (ValueError, KeyError) as e:
            raise TriggerInvalidWorkflow(f"Missing mandatory adf for {workflow_unit.identifier}") from e
