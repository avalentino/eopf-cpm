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
workflow.py

Workflow executor for the triggering


"""

from __future__ import annotations

import gc
import re
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Iterable, List, Mapping, Optional, Sequence, Tuple

from xarray import DataTree
from zarr.errors import GroupNotFoundError

from eopf import EOConfiguration, open_datatree, write_datatree
from eopf.common.file_utils import AnyPath, join_uri
from eopf.common.functions_utils import AllowedMultiplicity, parse_flag_expr, verify_multiplicity
from eopf.common.temp_utils import EOTemporaryFolder
from eopf.common.type_utils import module_available, require_dask
from eopf.common.types import ImmediateJob, Job
from eopf.computing import EOProcessingUnit
from eopf.computing.types import AuxiliaryDataFile, DataType, MappingAuxiliary, MappingDataType
from eopf.computing.validation import validate_adf_keys, validate_input_keys
from eopf.computing.validation_model import EOProcessingModel
from eopf.exceptions.error_handling import ERROR_POLICY_MAPPING, ErrorPolicy
from eopf.exceptions.errors import (
    DaskMonitorCriticalError,
    EONoRegisteredReaderError,
    EOStoreInvalidPathError,
    MissingConfigurationParameterError,
    StoreLoadFailure,
    TriggeringConfigurationError,
    TriggerInvalidWorkflow,
)
from eopf.logging import EOLogging
from eopf.product.datatree_validation import ValidationMode
from eopf.qualitycontrol.eo_qc_processor import EOQCProcessor
from eopf.store.writer_registry import EOWriterRegistry
from eopf.triggering.interfaces import (
    EOADFStoreParserResult,
    EOInputProductParserResult,
    EOIOParserResult,
    EOOutputProductParserResult,
    EOQCTriggeringConf,
    PathType,
)

if TYPE_CHECKING:
    from eopf.dask_utils.dask_context_manager import DaskContext


def _is_dask_delayed(value: object) -> bool:
    if not module_available("dask"):
        return False

    from dask.delayed import Delayed

    return isinstance(value, Delayed)


def _compute_dask_collection(collection: Any) -> list[Any]:
    require_dask("Dask write result computation")

    if module_available("distributed"):
        from distributed import get_client

        try:
            client = get_client()
        except ValueError:
            client = None
        if client is not None:
            return client.compute([collection])

    import dask

    return [ImmediateJob(result=value) for value in dask.compute(collection)]


@dataclass
class DaskWriteJob(Job):
    """Job wrapper for one or more Dask futures produced by write operations."""

    futures: list[Any]

    def done(self) -> bool:
        return all(f.done() for f in self.futures)

    def result(self, timeout: float | None = None) -> Any:
        """
        Return the results of all tracked futures.

        Parameters
        ----------
        timeout : float | None, optional
            Maximum time in seconds to wait for completion. If None, wait
            indefinitely.

        Returns
        -------
        Any
            The collected result(s) from the tracked futures, or None if there
            is nothing left to wait for.

        Raises
        ------
        Exception
            Re-raises any exception raised by one of the futures.
        TimeoutError
            If the operation does not complete before the timeout expires.
        """
        if self.futures:
            res = [future.result(timeout=timeout) for future in self.futures]
            self.futures.clear()
            return res
        return None

    def exception(self, timeout: float | None = None) -> BaseException | None:
        """
        Return the first exception raised by the tracked futures, if any.

        Parameters
        ----------
        timeout : float | None, optional
            Maximum time in seconds to wait for completion. If None, wait
            indefinitely.

        Returns
        -------
        BaseException | None
            The first exception raised by a future, or None if all futures
            completed successfully or if there is nothing left to inspect.

        Raises
        ------
        TimeoutError
            If the operation does not complete before the timeout expires.
        """
        for future in self.futures:
            exc = future.exception(timeout=timeout)
            if exc is not None:
                return exc
        return None

    def cancel(self) -> bool:
        """
        Attempt to cancel all tracked futures.

        Returns
        -------
        bool
            True if there were pending futures to cancel, False otherwise.
        """
        if self.futures:
            for future in self.futures:
                future.cancel()
            self.futures.clear()
            return True
        return False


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

    @property
    def identifier(self) -> Any:
        return self.processing_unit.identifier


@dataclass
class OutputWriteStatus:
    """
    Dataclass holding an output writing status
    """

    writer_params: dict[str, Any]
    reopen_params: dict[str, Any] | None
    product_path: str
    product_name: str | None
    product_id: str
    job: Job | None
    engine: str | None = None


class EOProcessorWorkFlow:
    """

    It is used when the workflow is a list of processing units.
    Input EOProcessingUnits are sorted at init time to be sure that the
    execution can be done in the correct order.
    """

    CACHE_OUTPUT = "cache"

    def __init__(
        self,
        *,
        workflow_units: Sequence[WorkFlowUnitDescription],
    ) -> None:
        self._logger = EOLogging().get_logger("eopf.triggering.workflow")
        self._requested_io_outputs: dict[str, list[str]] = {}
        self._requested_io_inputs: dict[str, list[str]] = {}
        self._requested_io_adfs: dict[str, list[str]] = {}
        # reorder units
        processing_units_names = [workflow_unit.identifier for workflow_unit in workflow_units if workflow_unit.active]
        if len(set(processing_units_names)) != len(processing_units_names):
            raise TriggerInvalidWorkflow("Twice the same unit identifier in the workflow !!!!")

        # Build the internal graphs
        self._build_graphs(processing_units_names, workflow_units)
        # Build the internal list of requested ios
        self._build_requested_ios(workflow_units)

        # Error policy
        self._init_error_policy()
        # Dask monitor
        self._cluster_state_type: Any | None
        if EOConfiguration().triggering__dask_monitor__enabled:
            if module_available("distributed"):
                from eopf.dask_utils.dask_cluster_monitor import ClusterState, DaskClusterMonitor

                self._dask_monitor: Optional[DaskClusterMonitor] = DaskClusterMonitor()
                self._cluster_state_type = ClusterState
            else:
                self._logger.warning("Dask cluster monitoring disabled: distributed is not installed")
                self._dask_monitor = None
                self._cluster_state_type = None
        else:
            self._dask_monitor = None
            self._cluster_state_type = None

    def _init_error_policy(self) -> None:
        try:
            self._error_policy_handler: ErrorPolicy = ERROR_POLICY_MAPPING[EOConfiguration().triggering__error_policy]()
        except KeyError as exc:
            raise TriggerInvalidWorkflow(
                f"Error policy {EOConfiguration().triggering__error_policy} is not valid",
            ) from exc

    def _build_requested_ios(self, workflow_units: Sequence[WorkFlowUnitDescription]) -> None:
        # create vertices of the processing_units_graph
        for workflow_unit in workflow_units:
            if not workflow_unit.active:
                break
            # create the list of adfs that will be requested in io section
            for adf_name, adf_id in workflow_unit.adfs.items():
                if any(
                    re.fullmatch(p, adf_name)
                    for p in workflow_unit.processing_unit.get_mandatory_adf_list(**workflow_unit.parameters)
                ):
                    self._requested_io_adfs[adf_id] = self._requested_io_adfs.get(adf_id, [])
                    self._requested_io_adfs[adf_id].append(f"{workflow_unit.identifier}.{adf_name}")
            # create the list of outputs that will be provided
            for output_name, output_id in workflow_unit.outputs.items():
                if output_id == EOProcessorWorkFlow.CACHE_OUTPUT:
                    break
                self._requested_io_outputs[output_id] = self._requested_io_outputs.get(output_id, [])
                self._requested_io_outputs[output_id].append(f"{workflow_unit.identifier}.{output_name}")

    def _build_graphs(
        self,
        processing_units_names: list[str],
        workflow_units: Sequence[WorkFlowUnitDescription],
    ) -> None:
        punits_indices, indexed_unit_workflow, output_of_units_dict = self._preprocess_mandatory(workflow_units)
        self._punits_indices = punits_indices
        self._processing_units_graph = Graph(len(self._punits_indices))
        self._processing_units_weak_graph = Graph(len(self._punits_indices))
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
                    unit_input_name,
                    workflow_unit,
                )
        if self._processing_units_graph.has_cyclic_dependency():
            raise TriggerInvalidWorkflow("Workflow has cyclic dependencies, only acyclic allowed")
        order = self._processing_units_graph.topological_sort()
        self._logger.debug(f"Dependency graph : {self._processing_units_graph.graph}")
        self._workflow = [indexed_unit_workflow[o] for o in order]

    def _add_unit_input_to_graph(
        self,
        input_product_id: str,
        output_of_units_dict: dict[str, list[str]],
        processing_units_names: list[str],
        unit_input_name: str,
        workflow_unit: WorkFlowUnitDescription,
    ) -> None:
        # input id is either an I/O Id or <source_process_uni>.<outputid>
        pu_id = input_product_id.split(".")[0]
        if pu_id in processing_units_names:
            self._processing_units_graph.add_edge(
                self._punits_indices[workflow_unit.identifier],
                self._punits_indices[pu_id],
            )
            self._processing_units_weak_graph.add_edge(
                self._punits_indices[workflow_unit.identifier],
                self._punits_indices[pu_id],
            )
            return
        if input_product_id in output_of_units_dict:
            for unit_id in output_of_units_dict[input_product_id]:
                if unit_id != workflow_unit.identifier:
                    self._processing_units_graph.add_edge(
                        self._punits_indices[workflow_unit.identifier],
                        self._punits_indices[unit_id],
                    )
            return
        # create the list of products that will be requested in io section
        if any(
            re.fullmatch(p, unit_input_name)
            for p in workflow_unit.processing_unit.get_mandatory_input_list(
                **workflow_unit.parameters,
            )
        ):
            self._requested_io_inputs[input_product_id] = self._requested_io_inputs.get(
                input_product_id,
                [],
            )
            self._requested_io_inputs.get(input_product_id, []).append(
                f"{workflow_unit.identifier}.{unit_input_name}",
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
                break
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

    def run_workflow(
        self,
        io_config: EOIOParserResult,
        dask_context: DaskContext | None,
        eoqc_cfg: Optional[EOQCTriggeringConf],
    ) -> None:
        """Run the configured workflow and write its declared outputs."""
        # Reset error policy
        self._init_error_policy()
        # If datatree option then deactivate validation
        if bool(EOConfiguration().triggering__use_datatree):
            self._logger.debug("Datatree mode activated, deactivating validation")
            EOConfiguration()["triggering.validate_run"] = False

        # i/o config
        inputs_io_products: dict[str, EOInputProductParserResult] = {p.id: p for p in io_config.input_products}
        inputs_io_adfs: dict[str, EOADFStoreParserResult] = {p.id: p for p in io_config.adfs}
        output_io_products: dict[str, EOOutputProductParserResult] = {p.id: p for p in io_config.output_products}

        # Validate the workflow consistency
        self.validate_workflow(
            inputs_io_adfs,
            inputs_io_products,
            output_io_products,
        )

        # Instance EOQCProcessor
        if eoqc_cfg is not None:
            self._logger.debug("Instantiating EOQCProcessor")
            _eoqc_processor: EOQCProcessor = EOQCProcessor(
                config_folders=eoqc_cfg.config_folders,
                parameters=eoqc_cfg.parameters,
                update_attrs=eoqc_cfg.update_attrs,
                report_folder=eoqc_cfg.report_folder,
            )
        else:
            _eoqc_processor = EOQCProcessor()

        # Start timing
        self._logger.info("Opening input products")
        start_time = time.time()
        # Open input products
        io_opened_products: Mapping[str, DataType | Iterable[DataType]] = self.open_input_products(
            inputs_io_products,
        )
        elapsed = time.time() - start_time
        minutes, seconds = divmod(elapsed, 60)
        self._logger.info(f"Opened input products in {int(minutes)}m {seconds:.2f}s")

        # List ADFs
        io_interpreted_adf = self.list_input_adfs(inputs_io_adfs)

        self._logger.info("Starting workflow run")

        self._run(
            inputs=io_opened_products,
            available_adfs=io_interpreted_adf,
            output_io_products=output_io_products,
            eoqc_processor=_eoqc_processor,
            dask_context=dask_context,
            validate=EOConfiguration().triggering__validate_run,
            validation_mode=parse_flag_expr(EOConfiguration().triggering__validate_mode, ValidationMode),
        )
        elapsed = time.time() - start_time
        minutes, seconds = divmod(elapsed, 60)

        # End of computation part
        self._logger.info(f"Computation finished and output products written in {int(minutes)}m {seconds:.2f}s")

    def _run(
        self,
        inputs: MappingDataType,
        output_io_products: Mapping[str, EOOutputProductParserResult],
        eoqc_processor: EOQCProcessor,
        validate: bool,
        validation_mode: ValidationMode,
        available_adfs: MappingAuxiliary,
        dask_context: DaskContext | None,
        **kwargs: Any,
    ) -> None:
        """

        Parameters
        ----------
        inputs : MappingDataType
            Input dictionary
        available_adfs : MappingAuxiliary
            Input ADF dictionary
        kwargs :
            Any other parameters

        Returns
        -------
         MappingDataType : Dictionary of the various internal outputs mapped to payload I/O identifier
         Output keys are constructed as:
            {unit_description.identifier}.{processing_unit_output_name}.{output_payload_io_id}

        """

        store_instances: dict[str, List[OutputWriteStatus]] = {}
        available_products: dict[str, DataType | Iterable[DataType]] = dict(inputs)
        available_store_instances: dict[str, List[OutputWriteStatus]] = {}

        try:
            for unit_description in self._workflow:
                if not unit_description.active:
                    self._logger.debug(f"{unit_description.processing_unit.identifier} is not activated")
                    continue
                try:
                    # check cluster health
                    self._check_cluster_health()

                    self._logger.debug(f"Available product {available_products.keys()}")
                    unit_outputs: MappingDataType = self._run_processing_unit(
                        available_adfs,
                        available_products,
                        available_store_instances,
                        unit_description,
                        validate,
                        validation_mode,
                    )
                    self._handle_unit_outputs(
                        available_products,
                        available_store_instances,
                        eoqc_processor,
                        output_io_products,
                        store_instances,
                        unit_description,
                        unit_outputs,
                    )
                    del unit_outputs
                    gc.collect()
                except Exception as e:
                    self._logger.exception(f"{unit_description.processing_unit.identifier} has raised an exception")
                    self._error_policy_handler.handle(e)
        finally:
            # No longer needed at this point
            available_products.clear()
            available_store_instances.clear()
            try:
                # Close the store, cancel if failures detected
                self._close_store_instances(
                    store_instances,
                    cancel_flush=len(self._error_policy_handler.errors) != 0,
                )
            except Exception as e:
                self._error_policy_handler.handle(e)
            self._error_policy_handler.finalize()

    def _check_cluster_health(self) -> None:
        """
        Check cluster health is dask monitor is activated in configuration
        Returns
        -------

        """
        if self._dask_monitor is not None:
            cluster_state = self._dask_monitor.check()
            if self._cluster_state_type is None:
                return
            if (
                EOConfiguration().triggering__dask_monitor__cancel
                and parse_flag_expr(
                    EOConfiguration().triggering__dask_monitor__cancel_state,
                    self._cluster_state_type,
                )
                == cluster_state
            ):
                self._logger.error(f"Cluster is in error state ! {[s.name for s in cluster_state]}")
                raise DaskMonitorCriticalError(
                    f"Cluster is in error state ! {[s.name for s in cluster_state]}",
                )

    def _handle_unit_outputs(
        self,
        available_products: dict[str, DataType | Iterable[DataType]],
        available_store_instances: dict[str, List[OutputWriteStatus]],
        eoqc_processor: EOQCProcessor,
        output_io_products: Mapping[str, EOOutputProductParserResult],
        store_instances: dict[str, List[OutputWriteStatus]],
        unit_description: WorkFlowUnitDescription,
        unit_outputs: MappingDataType,
    ) -> None:
        """
        Handle unit outputs, to write them or not etc

        Parameters
        ----------
        available_products
        available_store_instances
        eoqc_processor
        output_io_products
        store_instances
        unit_description
        unit_outputs

        Returns
        -------

        """
        for output_payload_regex, output_payload_id in unit_description.outputs.items():
            matched: bool = False
            for output_name in unit_outputs.keys():
                if re.match(output_payload_regex, output_name):
                    matched = True
                    self._logger.debug(
                        f"Matched {output_payload_id} with {unit_description.identifier}.{output_name}",
                    )
                    # Handle Cache case
                    if output_payload_id == EOProcessorWorkFlow.CACHE_OUTPUT:
                        output_io_param, output_payload_id = self._cache_output_io_param(output_name, unit_description)
                    else:
                        output_io_param = output_io_products[output_payload_id]

                    # This output might already have unit providing output to it
                    available_store_instances[f"outputs.{output_payload_id}"] = available_store_instances.get(
                        f"outputs.{output_payload_id}",
                        [],
                    )

                    current_output = unit_outputs[output_name]
                    self._handle_unit_output(
                        current_output,
                        output_name,
                        output_io_param,
                        output_payload_id,
                        unit_description,
                        available_store_instances,
                        eoqc_processor,
                        store_instances,
                    )
            if not matched:
                self._logger.warning(
                    f"{output_payload_regex} haven't match with any of {unit_description.identifier} outputs, "
                    f"available outputs : {unit_outputs.keys()}",
                )
        if not self._processing_units_weak_graph.is_leaf(self._punits_indices[unit_description.identifier]):
            for unit_output in unit_outputs.items():
                available_products[f"{unit_description.identifier}.{unit_output[0]}"] = unit_output[1]

    def _handle_unit_output(
        self,
        current_output: DataType | Iterable[DataType],
        output_name: str,
        output_io_param: EOOutputProductParserResult,
        output_payload_id: str,
        unit_description: WorkFlowUnitDescription,
        available_store_instances: dict[str, List[OutputWriteStatus]],
        eoqc_processor: EOQCProcessor,
        store_instances: dict[str, List[OutputWriteStatus]],
    ) -> None:
        if not isinstance(current_output, DataTree) and isinstance(
            current_output,
            Iterable,
        ):
            self._logger.debug(f"Iterable found in {output_name}")

            store_instances[f"{unit_description.identifier}.{output_name}.{output_payload_id}"] = []
            for eo_data in current_output:
                if isinstance(eo_data, DataTree):
                    store_instance = self._write_single_output(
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
                    store_instances[f"{unit_description.identifier}.{output_name}.{output_payload_id}"].append(
                        store_instance,
                    )
                    available_store_instances[f"outputs.{output_payload_id}"].append(
                        store_instance,
                    )
                else:
                    raise TriggerInvalidWorkflow(
                        f"Output {output_name} contains invalid data : {type(eo_data)} {type(current_output)}",
                    )
            return
        if isinstance(current_output, DataTree):
            store_instance = self._write_single_output(
                current_output,
                eoqc_processor=eoqc_processor,
                engine=output_io_param.engine,
                writer_params=output_io_param.writer_params,
                reopen_params=output_io_param.reopen_params,
                output_id=output_io_param.id,
                output_type=output_io_param.path_type,
                output_path=output_io_param.path,
                apply_eoqc=output_io_param.apply_eoqc,
            )
            store_instances[f"{unit_description.identifier}.{output_name}.{output_payload_id}"] = [
                store_instance,
            ]
            available_store_instances[f"outputs.{output_payload_id}"].append(store_instance)
            return
        raise TriggerInvalidWorkflow(f"Output {output_name} is not a valid output DataType")

    @staticmethod
    def _cache_output_io_param(
        output_name: str,
        unit_description: WorkFlowUnitDescription,
    ) -> Tuple[EOOutputProductParserResult, str]:
        """
        Handles the cache case by generating a new io param for product writing along with a new payload_id for next
        processing unit to be able to use it

        Parameters
        ----------
        output_name
        unit_description

        Returns
        -------
        io_param, payloadèid
        """
        if EOConfiguration().get("triggering__create_temporary", True):
            output_payload_id = f"{unit_description.identifier}.{output_name}"
            temp_folder: AnyPath = EOTemporaryFolder().get_uuid_subfolder()
            xarray_path, xarray_storage_options = temp_folder.get_url_and_params()
            # special cache mode
            output_io_param = EOOutputProductParserResult(
                writer_params={"storage_options": xarray_storage_options["storage_options"]}
                if "storage_options" in xarray_storage_options
                else {},
                reopen_params=None,
                id=output_payload_id,
                path_type=PathType.Folder,
                engine="cpm_zarr",
                path=xarray_path,
                apply_eoqc=False,
            )
        else:
            raise TriggeringConfigurationError("Requested CACHE writing but triggering__create_temporary==False")
        return output_io_param, output_payload_id

    def _close_store_instances(
        self,
        store_instances: dict[str, list[OutputWriteStatus]],
        cancel_flush: bool = False,
    ) -> None:
        """
        Close the store instances properly

        Parameters
        ----------
        store_instances
        cancel_flush

        Returns
        -------

        """
        for output_unit_id, store_results in store_instances.items():
            self._logger.debug(f"Closing id : {output_unit_id}")
            self._logger.debug(f"Closing Stores: {store_results}")
            for store_result in store_results:
                if store_result.job is not None:
                    if cancel_flush:
                        store_result.job.cancel()
                    else:
                        store_result.job.result()
                    gc.collect()
                    store_result.job = None
            store_results.clear()
        store_instances.clear()
        gc.collect()

    def _run_processing_unit(
        self,
        available_adfs: MappingAuxiliary,
        available_products: dict[str, DataType | Iterable[DataType]],
        available_store_instances: dict[str, List[OutputWriteStatus]],
        unit_description: WorkFlowUnitDescription,
        validate: bool,
        validation_mode: ValidationMode,
    ) -> MappingDataType:
        """
        Run a processing unit

        Parameters
        ----------
        available_adfs
        available_products
        available_store_instances
        unit_description
        validate
        validation_mode

        Returns
        -------

        """
        unit_adfs, unit_inputs = self._get_processing_unit_inputs(
            available_adfs,
            available_products,
            available_store_instances,
            unit_description,
        )
        self._logger.debug(
            f"RUN {unit_description.processing_unit.identifier} with input {unit_inputs.keys()}, "
            f"adf {unit_adfs.keys()} and parameters {unit_description.parameters}",
        )
        if not validate or not unit_description.validate:
            unit_outputs = unit_description.processing_unit.run(
                inputs=unit_inputs,
                adfs=unit_adfs,
                mode=unit_description.mode,
                **unit_description.parameters,
            )
        else:
            unit_outputs = unit_description.processing_unit.run_validating(
                inputs=unit_inputs,
                adfs=unit_adfs,
                validation_mode=validation_mode,
                mode=unit_description.mode,
                **unit_description.parameters,
            )
        if not isinstance(unit_outputs, dict):
            raise TriggerInvalidWorkflow(f"ProcessingUnit {unit_description.identifier} has not output a dict")
        return unit_outputs

    def _get_processing_unit_inputs(
        self,
        available_adfs: MappingAuxiliary,
        available_products: dict[str, DataType | Iterable[DataType]],
        available_store_instances: dict[str, List[OutputWriteStatus]],
        unit_description: WorkFlowUnitDescription,
    ) -> Tuple[MappingAuxiliary, MappingDataType]:
        unit_inputs: dict[str, Any] = {}
        for prod_name, prod_id in unit_description.inputs.items():
            self._logger.debug(f"Requesting : {prod_id}")
            try:
                if f"outputs.{prod_id}" in available_store_instances:
                    unit_inputs[prod_name] = self._get_input_from_stores(prod_id, available_store_instances)
                else:
                    unit_inputs[prod_name] = available_products[prod_id]
            except KeyError as e:
                if prod_name in unit_description.processing_unit.get_mandatory_input_list(
                    **unit_description.parameters,
                ):
                    raise TriggerInvalidWorkflow(
                        f"Missing input in pointers list : {e} for ProcessingUnit {unit_description.identifier}",
                    ) from e
        unit_adfs = {}
        for adf_name, adf_id in unit_description.adfs.items():
            try:
                unit_adfs[adf_name] = available_adfs[adf_id]
            except KeyError as e:
                if adf_id in unit_description.processing_unit.get_mandatory_adf_list(**unit_description.parameters):
                    raise TriggerInvalidWorkflow(
                        f"Missing input adf in payload : {e} for ProcessingUnit {unit_description.identifier}",
                    ) from e
        return unit_adfs, unit_inputs

    def _get_input_from_stores(
        self,
        prod_id: str,
        available_store_instances: dict[str, List[OutputWriteStatus]],
    ) -> DataType | Iterable[DataType]:
        """
        Get the input from store
        Parameters
        ----------
        prod_id
        available_store_instances

        Returns
        -------

        """
        output_product_statuses = available_store_instances[f"outputs.{prod_id}"]
        self._logger.info(f"Reusing previous outputs : {output_product_statuses}")
        if len(output_product_statuses) > 1:
            input_products = []
            for prod_tuple in available_store_instances[f"outputs.{prod_id}"]:
                if prod_tuple.job is not None:
                    self._logger.info(
                        f"Previous job {prod_tuple.job} is not finished, closing it",
                    )
                    prod_tuple.job.result()
                    prod_tuple.job = None
                reader_params = self._get_reopen_params(prod_tuple)
                input_products.append(
                    self._open_product(
                        reader_params=reader_params,
                        engine=prod_tuple.engine,
                        path=prod_tuple.product_path,
                        product_id=prod_tuple.product_id,
                    ),
                )
            return input_products

        prod_tuple = available_store_instances[f"outputs.{prod_id}"][0]
        if prod_tuple.job is not None:
            prod_tuple.job.result()
            prod_tuple.job = None

        return self._open_product(
            reader_params=self._get_reopen_params(prod_tuple),
            engine=prod_tuple.engine,
            path=prod_tuple.product_path,
            product_id=prod_tuple.product_id,
        )

    @staticmethod
    def _get_reopen_params(prod_tuple: OutputWriteStatus) -> dict[str, Any]:
        if prod_tuple.reopen_params is not None:
            return dict(prod_tuple.reopen_params)

        writer_params = dict(prod_tuple.writer_params or {})
        safe_keys = {"storage_options"}
        return {k: v for k, v in writer_params.items() if k in safe_keys}

    def list_input_adfs(
        self,
        inputs_io_adfs: dict[str, EOADFStoreParserResult],
    ) -> dict[str, AuxiliaryDataFile]:
        """
        Convert ADF definition from TT to ADF structures
        Parameters
        ----------
        processing_workflow
        inputs_io_adfs

        Returns
        -------
        io_interpreted_adf
        """
        io_interpreted_adf: dict[str, AuxiliaryDataFile] = {}
        for adf in inputs_io_adfs.values():
            adf_id = adf.id
            new_adf = AuxiliaryDataFile(name=adf_id, path=adf.path, adf_params=adf.adf_params)
            if adf_id in self._requested_io_adfs:
                raise TriggerInvalidWorkflow(
                    f"{adf_id} adf is requested for {self._requested_io_adfs[adf_id]} but is not able to open it",
                )
            io_interpreted_adf[adf_id] = new_adf
            self._logger.debug(f"Adding ADF : {new_adf} to the available list")
        return io_interpreted_adf

    def open_input_products(
        self,
        inputs_io_products: Mapping[str, EOInputProductParserResult],
    ) -> MappingDataType:
        """
        Open the input products defined in the TT
        Parameters
        ----------

        inputs_io_products : TT products infos

        Returns
        -------
        input products mapping
        """
        io_opened_products: dict[str, DataType | Iterable[DataType]] = {}
        for input_product in inputs_io_products.values():
            self._logger.debug(f"Opening product : {input_product}")
            input_product_path: str = input_product.path
            product_id = input_product.id
            input_type = input_product.path_type
            reader_params = input_product.reader_params
            engine = input_product.engine
            regex = input_product.regex
            multiplicity = input_product.multiplicity

            # list product to read for this product_id
            product_path_list = self._get_input_product_path_list(
                input_product_path,
                input_type,
                product_id,
                reader_params,
                regex,
                multiplicity,
            )

            try:
                if len(product_path_list) == 0:
                    raise TriggerInvalidWorkflow(f"No product found for : {input_product} !!!!")
                if len(product_path_list) > 1:
                    io_opened_products[product_id] = []
                    for p in product_path_list:
                        product = self._open_product(
                            reader_params=reader_params,
                            engine=engine,
                            path=p,
                            product_id=product_id,
                        )
                        # Ignore type as it seems mypy doesn't detect that it is a list
                        io_opened_products[product_id].append(product)  # type: ignore
                else:
                    io_opened_products[product_id] = self._open_product(
                        reader_params=reader_params,
                        engine=engine,
                        path=product_path_list[0],
                        product_id=product_id,
                    )
            except (
                StoreLoadFailure,
                EOStoreInvalidPathError,
                TriggerInvalidWorkflow,
                GroupNotFoundError,
                FileNotFoundError,
                EONoRegisteredReaderError,
                KeyError,  # from .zmetadata missing on xarray.open_datatree
            ) as err:
                if product_id in self._requested_io_inputs:
                    raise TriggerInvalidWorkflow(
                        f"{product_id} input is requested for {self._requested_io_inputs[product_id]}"
                        f" but we are not able to open it",
                    ) from err
        return MappingProxyType(io_opened_products)

    @staticmethod
    def _get_input_product_path_list(
        input_product_path: str,
        input_type: PathType,
        product_id: str,
        reader_params: dict[str, Any],
        regex: str | None,
        multiplicity: AllowedMultiplicity | int | None,
    ) -> list[str]:
        """
        List the input product to read depending on the type and configuration
        Parameters
        ----------
        input_product_path
        input_type
        product_id
        reader_params

        Returns
        -------

        """

        if input_type not in (PathType.Regex, PathType.Folder):
            return [input_product_path]
        input_product_anypath = AnyPath(input_product_path, **reader_params.get("storage_options", {}))
        if input_type == PathType.Regex:
            if regex is None:
                raise KeyError("missing regex param in store_params for regex selection")
            product_path_list = input_product_anypath.glob(regex)
            if multiplicity is not None:
                verify_multiplicity(product_path_list, multiplicity)
            return [p.get_url_and_params()[0] for p in product_path_list]
        if input_type == PathType.Folder:
            return [p.get_url_and_params()[0] for p in input_product_anypath.ls()]
        raise ValueError("Unsupported input type {}".format(input_type))

    def _open_product(
        self,
        *,
        reader_params: dict[str, Any],
        engine: str | None = None,
        path: str,
        product_id: str,
    ) -> DataType:
        """
        Open a product input

        Parameters
        ----------
        reader_params
        engine
        path
        product_id

        Returns
        -------

        """
        # DataTree prevails in case of zarr store and datatree activated
        self._logger.debug(f"Reading : {path} with params {reader_params}")
        product = open_datatree(engine=engine, filename_or_obj=path, **reader_params)
        product.name = product_id
        return product

    def validate_workflow(
        self,
        inputs_io_adfs: Mapping[str, EOADFStoreParserResult],
        inputs_io_products: Mapping[str, EOInputProductParserResult],
        output_io_products: Mapping[str, EOOutputProductParserResult],
    ) -> None:
        """
        Validate that the workflow is ok to be run, if not raise TriggerInvalidWorkFlow
        Parameters
        ----------
        inputs_io_adfs
        inputs_io_products
        output_io_products

        Returns
        -------
        None

        Raises
        ------
        TriggerInvalidWorkflow
        """
        # Do some verification
        for requested_input, units_requesting in self._requested_io_inputs.items():
            if requested_input not in inputs_io_products:
                raise TriggerInvalidWorkflow(
                    f"{requested_input} input is requested for {units_requesting}"
                    f" but is not available in I/O configuration",
                )
        for requested_adf, units_requesting in self._requested_io_adfs.items():
            if requested_adf not in inputs_io_adfs:
                raise TriggerInvalidWorkflow(
                    f"{requested_adf} adf input is requested for {units_requesting}"
                    f" but is not available in I/O adf configuration",
                )
        for requested_output, units_requesting in self._requested_io_outputs.items():
            if requested_output not in output_io_products:
                raise TriggerInvalidWorkflow(
                    f"{requested_output} output is requested for {units_requesting}"
                    f" but is not available in I/O configuration",
                )
            if len(units_requesting) > 1 and output_io_products[requested_output].path_type != PathType.Folder:
                raise TriggerInvalidWorkflow(
                    f"{requested_output} output is requested multiple times for {units_requesting}"
                    f" but is not a folder type",
                )
        # verify conf
        try:
            EOConfiguration().validate_mandatory_parameters(throws=True)
        except MissingConfigurationParameterError as e:
            raise TriggerInvalidWorkflow("Missing EOConfiguration params to run the TaskTable") from e

    def _write_single_output(
        self,
        eo_data: DataType,
        *,
        eoqc_processor: EOQCProcessor,
        engine: str | None = None,
        writer_params: dict[str, Any],
        reopen_params: dict[str, Any] | None,
        output_id: str,
        output_type: PathType,
        output_path: str,
        apply_eoqc: bool,
    ) -> OutputWriteStatus:
        """
        Write an output product
        """

        self._logger.debug(
            f"In single product write {output_id} of type {output_type} in {output_path} "
            f"with param {writer_params}: {eo_data.name}",
        )

        # Resolve the name and path base on parameters
        product_path = EOProcessorWorkFlow._resolve_output_product_name_and_path(
            eo_product=eo_data,
            output_path=output_path,
            output_type=output_type,
            engine=engine,
        )
        writer_params = writer_params if writer_params is not None else {}
        # This will write the product
        self._logger.info(
            f"Writing Datatree {eo_data.name} to {product_path} with params {writer_params}",
        )
        if EOConfiguration().has_value("dask__export_graphs"):
            folder = Path(EOConfiguration().dask__export_graphs)
            self._logger.debug(f"EOVariables Dask graphs export requested in {folder}")
            folder.mkdir(exist_ok=True)
            eo_data.cpm.export_dask_graph(folder)
        # Apply qualitycontrol if requested
        if apply_eoqc:
            self._logger.info(
                f"Applying EOQC to EOProduct '{eo_data.name}'",
            )
            eoqc_processor.check(eo_data)
        # Effectively write it down
        self._logger.info(f"Writing : {eo_data} to {product_path}")
        writer_result = write_datatree(dtree=eo_data, filename_or_obj=product_path, engine=engine, **writer_params)
        if _is_dask_delayed(writer_result):
            writer_future = _compute_dask_collection(writer_result)
            job: Job = DaskWriteJob(futures=writer_future)
        else:
            job = ImmediateJob(result=writer_result)
        self._logger.info(f"Job  ? {job}")
        return OutputWriteStatus(
            writer_params=writer_params,
            reopen_params=reopen_params,
            product_path=product_path,
            product_name=eo_data.name,
            product_id=output_id,
            engine=engine,
            job=job,
        )

    @staticmethod
    def _resolve_output_product_name_and_path(
        *,
        eo_product: DataType,
        output_path: str,
        output_type: PathType,
        engine: str | None = None,
    ) -> str:
        if output_type != PathType.Folder:
            return output_path

        if engine is None:
            raise TriggerInvalidWorkflow("Can't have folder type without the engine parameter as we can't guess format")

        writer_extension = EOWriterRegistry.get_by_name(engine).get_default_extension()

        if EOConfiguration().triggering__use_default_filename:
            product_name = eo_product.cpm.product_id()
        else:
            product_name = eo_product.name if eo_product.name is not None else ""

        filename = f"{product_name}{writer_extension}"
        return join_uri(output_path, filename)
