import importlib
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, List, Sequence, Union

from eopf.computing import EOProcessingUnit
from eopf.computing.breakpoint import BreakMode, eopf_class_breakpoint_decorator
from eopf.logging import EOLogging
from eopf.product import EOProduct

from .general import EOTriggeringKeyParser, parse_store_params


class Graph:
    """Class to represent a graph of Processing units"""

    def __init__(self, nb_vertices: int) -> None:
        self._graph: defaultdict[Any, Any] = defaultdict(list)  # dictionary containing adjacency List
        self.V = nb_vertices  # Number of vertices

    def add_edge(self, u: Any, v: Any) -> None:
        """Function to add an edge to graph"""

        self._graph[u].append(v)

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
            if visited[i] is False:
                self.topological_sort_util(i, visited, stack)

        # reverse the order to get the processing units righ execution order
        stack.reverse()
        return stack


class EOBreakPointParser(EOTriggeringKeyParser):
    """breakpoints section Parser"""

    KEY = "breakpoints"
    MANDATORY_KEYS = ("break_mode", "related_unit")
    OPTIONAL_KEYS = ("storage", "store_params")
    OPTIONAL = True
    DEFAULT: dict[str, Any] = {}

    def _parse(self, data_to_parse: Any, **kwargs: Any) -> tuple[Any, list[str]]:
        errors = self.check_mandatory(data_to_parse) + self.check_unknown(data_to_parse)
        if errors:
            return None, errors

        store_params = data_to_parse.get("store_params", {})
        # Breakpoint parser is called twice ( NEEDS of workflow parser ),
        # so to be able get the same result we have to keep
        # the input store_params in the result of parse_store_params
        store_params |= parse_store_params(store_params)

        return {
            "related_unit": data_to_parse.get("related_unit", ""),
            "break_mode": BreakMode(data_to_parse.get("break_mode", "r")),
            "storage": data_to_parse.get("storage", ""),
            "store_params": store_params,
        }, errors

    def parse(self, data_to_parse: Any, **kwargs: Any) -> Any:
        result = {}
        for bp in super().parse(data_to_parse, **kwargs):
            result[bp.pop("related_unit")] = bp
        return result


class EOTriggerWorkflowParser(EOTriggeringKeyParser):
    """workflow section Parser"""

    KEY: str = "workflow"
    NEEDS = ["breakpoints"]
    MANDATORY_KEYS = ("module", "processing_unit")
    OPTIONAL_KEYS = ("name", "parameters", "inputs")

    def __init__(self) -> None:
        super().__init__()
        self.LOGGER = EOLogging().get_logger()

    def _parse(
        self,
        data_to_parse: Any,
        breakpoints: dict[str, Any] = {},
        io_config: dict[str, Any] = {},
        **kwargs: Any,
    ) -> tuple[Any, list[str]]:
        errors = self.check_mandatory(data_to_parse) + self.check_unknown(data_to_parse)
        if errors:
            return None, errors
        module_name = data_to_parse.get("module")
        class_name = data_to_parse.get("processing_unit")
        processing_name = data_to_parse.get("name")
        parameters = data_to_parse.get("parameters", {})
        inputs = data_to_parse.get("inputs", [])
        unit_class = getattr(importlib.import_module(module_name), class_name)
        if breakpoint_config := breakpoints.get(processing_name, {}):
            unit_class = eopf_class_breakpoint_decorator(unit_class)
            parameters |= breakpoint_config

        unit = unit_class(processing_name)
        processing_unit = WorkFlowUnitDescription(unit, inputs, parameters)

        return processing_unit, errors

    def parse(self, data_to_parse: Union[str, dict[str, Any]], **kwargs: Any) -> Any:
        self.LOGGER.debug(f" >> {EOTriggerWorkflowParser.parse.__qualname__}")
        result = super().parse(data_to_parse, **kwargs)
        if len(result) == 1:
            return result[0]
        return EOProcessorWorkFlow(
            workflow_units=result,
        )


@dataclass
class WorkFlowUnitDescription(EOProcessingUnit):
    """Dataclass used to wrap EOProcessingUnit for triggering execution"""

    processing_unit: EOProcessingUnit
    """Wrapped EOProcessingUnit"""
    inputs: list[str]
    """name of each input to use"""
    parameters: dict[str, Any]
    """all kwargs to use a execution time"""

    @property
    def identifier(self) -> Any:
        return self.processing_unit.identifier

    def run(self, *inputs: EOProduct, **kwargs: Any) -> EOProduct:
        return self.processing_unit.run(*inputs, **self.parameters, **kwargs)


class EOProcessorWorkFlow(EOProcessingUnit):
    """Specific EOProcessor for triggering

    It is used when the workflow is a list of processing units.
    Input EOProcessingUnits are sorted at init time to be sure that the
    execution can be done in the correct order.
    """

    def __init__(
        self,
        identifier: Any = "",
        workflow_units: Sequence[WorkFlowUnitDescription] = [],
    ) -> None:
        super().__init__(identifier)
        self.logger = EOLogging().get_logger("eopf.triggering.workflow")
        # reorder units
        processing_units_names = [workflow_unit.identifier for workflow_unit in workflow_units]

        index = 0
        punits_indices = {}
        indexed_workflow = {}
        for workflow_unit in workflow_units:
            punits_indices[workflow_unit.identifier] = index
            indexed_workflow[index] = workflow_unit
            index += 1

        processing_units_graph = Graph(len(punits_indices))
        # create vertices of the processing_units_graph
        for workflow_unit in workflow_units:
            if any(input_product_name in processing_units_names for input_product_name in workflow_unit.inputs):
                for pu_id in workflow_unit.inputs:
                    if pu_id in processing_units_names:
                        processing_units_graph.add_edge(punits_indices[workflow_unit.identifier], punits_indices[pu_id])

        order = processing_units_graph.topological_sort()
        self.workflow = [indexed_workflow[o] for o in order]

    def run(self, *inputs: EOProduct, **kwargs: Any) -> EOProduct:
        available_products = {product.name: product for product in inputs}
        for unit_description in self.workflow:
            self.logger.info(f"RUN {unit_description.processing_unit}")
            prod = unit_description.run(*(available_products[prod_name] for prod_name in unit_description.inputs))
            available_products[unit_description.identifier] = prod
        return prod
