import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Flag, auto
from typing import Any, Literal

import numpy as np
import xarray as xr
from xarray import DataTree

logger = logging.getLogger("eopf.dask_utils.datatree_analyser")
AnalysisAnomalyCategories = Literal["TooSmallChunks", "TooBigChunks", "TooSmallArray", "TooMuchNode"]


class AnalysisMode(Flag):
    """Bit flags selecting which analysis families to run."""

    TooSmallChunks = auto()
    TooBigChunks = auto()
    TooSmallArray = auto()
    TooMuchNode = auto()
    Full = TooSmallChunks | TooBigChunks | TooSmallArray | TooMuchNode


@dataclass
class AnomalyDescriptor:
    level: str  # "warning" | "error" | "info"
    rule: AnalysisAnomalyCategories
    node_path: str
    variable: str | None
    message: str
    details: dict[str, Any]


class AnalysisRule(ABC):
    category: AnalysisAnomalyCategories
    rule_type: str

    @abstractmethod
    def analyse(self, datatree: xr.DataArray | DataTree, node_path: str | None) -> list[AnomalyDescriptor]:
        """Analyze a DataArray or DataTree and return detected anomalies."""
        ...

    def optimize(self, datatree: xr.DataArray | DataTree) -> xr.DataArray | DataTree:
        """Return an optimized version of the input object."""
        return datatree  # default : no-op


class TooSmallChunksRule(AnalysisRule):
    category = "TooSmallChunks"
    rule_type = "dataset"

    def __init__(self, min_mb: float = 10.0):
        """Initialize the rule with a minimum chunk size threshold in MB."""
        self.min_mb = min_mb

    def analyse(self, datatree: xr.DataArray | DataTree, node_path: str | None) -> list[AnomalyDescriptor]:
        """Detect chunks smaller than the configured minimum size."""
        if not isinstance(datatree, xr.DataArray) or not datatree.chunks:
            return []

        dtype_size = datatree.dtype.itemsize
        anomalies: list[AnomalyDescriptor] = []
        for shape in zip(*datatree.chunks):
            size_mb = np.prod(shape) * dtype_size / 1024**2
            if size_mb < self.min_mb:
                anomalies.append(
                    AnomalyDescriptor(
                        level="warning",
                        rule=self.category,
                        node_path=node_path or "",
                        variable=str(datatree.name),
                        message=f"Chunks are too small < {self.min_mb} Mb (too many tasks)",
                        details={"size_mb": round(size_mb, 2)},
                    ),
                )
                break

        return anomalies

    def optimize(self, datatree: xr.DataArray | DataTree) -> xr.DataArray | DataTree:
        """Rechunk a DataArray using Dask auto-chunking."""
        if not isinstance(datatree, xr.DataArray):
            return datatree
        return datatree.chunk("auto")


class TooBigChunksRule(AnalysisRule):
    category = "TooBigChunks"
    rule_type = "dataset"

    def __init__(self, max_mb: float = 1000.0):
        """Initialize the rule with a maximum chunk size threshold in MB."""
        self.max_mb = max_mb

    def analyse(self, datatree: xr.DataArray | DataTree, node_path: str | None) -> list[AnomalyDescriptor]:
        """Detect chunks larger than the configured maximum size."""
        if not isinstance(datatree, xr.DataArray) or not datatree.chunks:
            return []

        dtype_size = datatree.dtype.itemsize
        anomalies: list[AnomalyDescriptor] = []
        for shape in zip(*datatree.chunks):
            size_mb = np.prod(shape) * dtype_size / 1024**2
            if size_mb > self.max_mb:
                anomalies.append(
                    AnomalyDescriptor(
                        level="warning",
                        rule=self.category,
                        node_path=node_path or "",
                        variable=str(datatree.name),
                        message=f"Chunks are too big > {self.max_mb} Mb (out of memory risk)",
                        details={"size_mb": round(size_mb, 2)},
                    ),
                )
                break

        return anomalies


class TooSmallArrayRule(AnalysisRule):
    category = "TooSmallArray"
    rule_type = "dataset"

    def __init__(self, min_mb: float = 1.0):
        """Initialize the rule with a minimum array size threshold in MB."""
        self.min_mb = min_mb

    def analyse(self, datatree: xr.DataArray | DataTree, node_path: str | None) -> list[AnomalyDescriptor]:
        """Detect DataArrays that are too small for Dask."""
        if not isinstance(datatree, xr.DataArray):
            return []

        size_mb = datatree.nbytes / 1024**2
        if size_mb < self.min_mb:
            return [
                AnomalyDescriptor(
                    level="info",
                    rule=self.category,
                    node_path=node_path or "",
                    variable=str(datatree.name),
                    message="DataArray too small for Dask",
                    details={"size_mb": round(size_mb, 4)},
                ),
            ]
        return []


class TooMuchNodeRule(AnalysisRule):
    category = "TooMuchNode"
    rule_type = "datatree"

    def __init__(self, max_node: int = 1):
        """Initialize the rule with a maximum node count."""
        self.max_node = max_node

    def analyse(self, datatree: xr.DataArray | DataTree, node_path: str | None) -> list[AnomalyDescriptor]:
        """Detect DataTrees whose node count exceeds the configured limit."""
        if not isinstance(datatree, DataTree):
            return []

        node_size = len(list(datatree.subtree))
        if node_size > self.max_node:
            return [
                AnomalyDescriptor(
                    level="warning",
                    rule=self.category,
                    node_path=node_path or "",
                    variable=None,
                    message="The node number is too big for Dask",
                    details={"current_node_size": node_size, "target_node_size": self.max_node},
                ),
            ]
        return []


class DaskAnalyzerData:
    def __init__(self, rules: list[AnalysisRule]):
        """Create an analyzer with the provided rules."""
        self.rules = rules

    def analyse(self, dt: DataTree) -> list[AnomalyDescriptor]:
        """Run all applicable rules on a DataTree and its dataset variables."""
        anomalies: list[AnomalyDescriptor] = []
        for rule in self.rules:
            if rule.rule_type == "datatree":
                anomalies.extend(rule.analyse(dt, None))

        for node in dt.subtree:
            if node.ds is None:
                continue

            node_path = node.path
            for data_array in node.ds.data_vars.values():
                for rule in self.rules:
                    if rule.rule_type == "dataset":
                        anomalies.extend(rule.analyse(data_array, node_path))

        return anomalies


@dataclass
class NormalizedParameters:
    """Normalized analysis thresholds used internally by the analyzer."""

    min_chunk_size: float
    max_chunk_size: float
    min_array_size: float
    max_node: int


def _normalize_analysis_parameters(
    max_chunk_size: float | None,
    min_chunk_size: float | None,
    min_array_size: float | None,
    max_node: int | None,
) -> NormalizedParameters:
    """Normalize optional analysis parameters into concrete values."""
    return NormalizedParameters(
        min_chunk_size=float(min_chunk_size) if min_chunk_size is not None else 0.0,
        max_chunk_size=float(max_chunk_size) if max_chunk_size is not None else float("inf"),
        min_array_size=float(min_array_size) if min_array_size is not None else 0.0,
        max_node=int(max_node) if max_node is not None else 0,
    )


def _build_analysis_rules(
    mode: AnalysisMode,
    min_chunk_size: float,
    max_chunk_size: float,
    min_array_size: float,
    max_node: int,
) -> list[AnalysisRule]:
    """Build the list of analysis rules from the selected mode and thresholds."""
    rules: list[AnalysisRule] = []
    if mode & AnalysisMode.TooSmallChunks:
        rules.append(TooSmallChunksRule(min_mb=min_chunk_size))
    if mode & AnalysisMode.TooBigChunks:
        rules.append(TooBigChunksRule(max_mb=max_chunk_size))
    if mode & AnalysisMode.TooSmallArray:
        rules.append(TooSmallArrayRule(min_mb=min_array_size))
    if mode & AnalysisMode.TooMuchNode:
        rules.append(TooMuchNodeRule(max_node=max_node))
    return rules


def run_analysis(
    dt: DataTree,
    mode: AnalysisMode,
    max_chunk_size: float | None = None,
    min_chunk_size: float | None = None,
    min_array_size: float | None = None,
    max_node: int | None = None,
) -> list[AnomalyDescriptor]:
    """
    run analysis according to the selected mode and thresholds, and return the list of detected anomalies.

    Parameters
    ----------
    dt : DataTree
        The datatree to analyse
    mode : AnalysisMode
        Analysis mode flags
    max_chunk_size : float, optional
        Override max chunk size in MB
    min_chunk_size : float, optional
        Override min chunk size in MB
    min_array_size : float, optional
        Override min array size in MB
    max_node : int, optional
        Override max number of nodes
    """

    params = _normalize_analysis_parameters(
        max_chunk_size=max_chunk_size,
        min_chunk_size=min_chunk_size,
        min_array_size=min_array_size,
        max_node=max_node,
    )

    rules = _build_analysis_rules(
        mode=mode,
        min_chunk_size=params.min_chunk_size,
        max_chunk_size=params.max_chunk_size,
        min_array_size=params.min_array_size,
        max_node=params.max_node,
    )

    if not rules:
        raise ValueError(f"No analysis rules selected for mode: {mode}")

    logger.info(f"Running analysis with rules: {[r.category for r in rules]}")
    return DaskAnalyzerData(rules).analyse(dt)
