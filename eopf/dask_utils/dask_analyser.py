from enum import Flag, auto
from typing import Any, Literal
from eopf import EOConfiguration
from xarray import DataTree
from abc import ABC, abstractmethod
from dataclasses import dataclass
from eopf.dask_utils.dask_helpers import estimate_limit_from_dask_conf
import dask.array as da
import numpy as np
import xarray as xr
import logging

logger = logging.getLogger("eopf.dask_utils.dask_analyser")
AnalysisAnomalyCategories = Literal["TooSmallChunks", "TooBigChunks", "TooSmallArray", "TooMuchNode"]


def make_chunked_dataarray(
    name: str,
    shape: tuple[int, int, int] = (100, 1024, 1024),
    chunks: tuple[int, int, int] = (1, 1024, 1024),
    dtype: str = "float32",
    dims: tuple[str, str, str] = ("z", "y", "x"),
) -> xr.DataArray:
    data = da.random.random(shape, chunks=chunks).astype(dtype)
    return xr.DataArray(data, dims=dims, name=name, attrs={"description": "chunked DataArray"})


def make_test_dataset(label: str, chunks: tuple[int, int, int], dtype: str) -> xr.Dataset:
    da1 = make_chunked_dataarray(
        name="data1",
        shape=(10, 10980, 10980),
        chunks=chunks,
        dtype=dtype,
    )

    da2 = make_chunked_dataarray(
        name="data2",
        shape=(10, 10980, 10980),
        chunks=chunks,
        dtype=dtype,
    )

    return xr.Dataset({"data1": da1, "data2": da2}, attrs={"dataset": label})


def count_datatree_chunks(dt: DataTree) -> int:
    total = 0
    for node in dt.subtree:
        if node.ds is None:
            continue
        for data_array in node.ds.data_vars.values():
            array = data_array.data
            if hasattr(array, "npartitions"):
                total += int(array.npartitions)
            else:
                total += 1
    logger.info(f"Total chunks in {dt.name}: {total}")
    return total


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
    def analyze(self, datatree: xr.DataArray | DataTree, node_path: str | None) -> list[AnomalyDescriptor]: ...

    def optimize(self, datatree: xr.DataArray | DataTree) -> xr.DataArray | DataTree:
        return datatree  # par défaut : no-op


class TooSmallChunksRule(AnalysisRule):
    category = "TooSmallChunks"
    rule_type = "dataset"

    def __init__(self, min_mb: float = 10.0):
        self.min_mb = min_mb

    def analyze(self, datatree: xr.DataArray | DataTree, node_path: str | None) -> list[AnomalyDescriptor]:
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
        if not isinstance(datatree, xr.DataArray):
            return datatree
        return datatree.chunk("auto")


class TooBigChunksRule(AnalysisRule):
    category = "TooBigChunks"
    rule_type = "dataset"

    def __init__(self, max_mb: float = 1000.0):
        self.max_mb = max_mb

    def analyze(self, datatree: xr.DataArray | DataTree, node_path: str | None) -> list[AnomalyDescriptor]:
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
        self.min_mb = min_mb

    def analyze(self, datatree: xr.DataArray | DataTree, node_path: str | None) -> list[AnomalyDescriptor]:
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
        self.max_node = max_node

    def analyze(self, datatree: xr.DataArray | DataTree, node_path: str | None) -> list[AnomalyDescriptor]:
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
        self.rules = rules

    def analyze(self, dt: DataTree) -> list[AnomalyDescriptor]:
        anomalies: list[AnomalyDescriptor] = []
        for rule in self.rules:
            if rule.rule_type == "datatree":
                anomalies.extend(rule.analyze(dt, None))

        for node in dt.subtree:
            if node.ds is None:
                continue

            node_path = node.path
            for data_array in node.ds.data_vars.values():
                for rule in self.rules:
                    if rule.rule_type == "dataset":
                        anomalies.extend(rule.analyze(data_array, node_path))

        return anomalies


class DaskOptimizerData:
    def __init__(self, rules: list[AnalysisRule]):
        self.rules = rules

    def optimize(self, dt: DataTree, anomalies: list[AnomalyDescriptor]) -> DataTree:
        for node in dt.subtree:
            if node.ds is None:
                continue

            updated_vars: dict[str, xr.DataArray] = {}
            for name, data_array in node.ds.data_vars.items():
                new_chunks = (int(data_array.sizes["z"] / 2), data_array.sizes["y"], data_array.sizes["x"])
                updated_vars[str(name)] = data_array.chunk(new_chunks)

            node.ds = node.ds.assign(updated_vars)

        return dt


def _normalize_analysis_parameters(
    max_chunk_size: float | None,
    min_chunk_size: float | None,
    min_array_size: float | None,
    max_node: int | None,
) -> tuple[float, float, float, int]:
    return (
        float(min_chunk_size) if min_chunk_size is not None else 0.0,
        float(max_chunk_size) if max_chunk_size is not None else float("inf"),
        float(min_array_size) if min_array_size is not None else 0.0,
        int(max_node) if max_node is not None else 0,
    )


def _build_analysis_rules(
    mode: AnalysisMode,
    min_chunk_size: float,
    max_chunk_size: float,
    min_array_size: float,
    max_node: int,
) -> list[AnalysisRule]:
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
    run analysis according to the selected mode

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

    min_chunk_size, max_chunk_size, min_array_size, max_node = _normalize_analysis_parameters(
        max_chunk_size=max_chunk_size,
        min_chunk_size=min_chunk_size,
        min_array_size=min_array_size,
        max_node=max_node,
    )

    rules = _build_analysis_rules(
        mode=mode,
        min_chunk_size=min_chunk_size,
        max_chunk_size=max_chunk_size,
        min_array_size=min_array_size,
        max_node=max_node,
    )

    if not rules:
        raise ValueError(f"No analysis rules selected for mode: {mode}")

    logger.info(f"Running analysis with rules: {[r.category for r in rules]}")
    return DaskAnalyzerData(rules).analyze(dt)


if __name__ == "__main__":
    from eopf.dask_utils.dask_context_utils import init_from_eo_configuration

    conf = EOConfiguration()
    conf.clear_loaded_configurations()
    conf.load_dict(
        {
            "dask_context": {
                "cluster_type": "local",
                "cluster_config": {"threads_per_worker": 2, "n_workers": 6, "memory_limit": "12GiB"},
            },
        },
    )
    init_from_eo_configuration()
    root = DataTree(name="root")
    root["raw"] = DataTree(dataset=make_test_dataset("raw", chunks=(6, 2560, 2560), dtype="float32"))
    root["processed"] = DataTree(dataset=make_test_dataset("processed", chunks=(5, 2048, 2048), dtype="float32"))
    root["analysis"] = DataTree(
        dataset=make_test_dataset("analysis", chunks=(5, 10 * 10980, 10 * 10980), dtype="float32"),
    )

    dt = root
    min_array_size, min_chunk_size, max_chunk_size, max_node = estimate_limit_from_dask_conf()
    rules = [
        TooMuchNodeRule(max_node=max_node),
        TooSmallChunksRule(min_mb=min_chunk_size),
        TooBigChunksRule(max_mb=max_chunk_size),
        TooSmallArrayRule(min_mb=min_array_size),
    ]

    engine = DaskAnalyzerData(rules)
    anomalies = engine.analyze(dt)
    logger.info("pre analysis")
    count_datatree_chunks(dt)
    logger.info("analyze chunks")
    for i in anomalies:
        logger.info(i)
    logger.info("optimization")
    optimizer = DaskOptimizerData(rules)
    optimized_dt = optimizer.optimize(dt, anomalies)
    logger.info("analyze chunks after optimization")
    anomalies_after_optimization = engine.analyze(optimized_dt)

    for i in anomalies_after_optimization:
        logger.info(i)
