"""eopf.computing module provide to re-engineered processor developers a
homogeneous API implementing advanced parallelism features whatever the execution context: HPC, Cloud or local.
"""

from eopf.computing.abstract import ADF, EOProcessingStep, EOProcessingUnit
from eopf.computing.breakpoint import (
    eopf_breakpoint_decorator,
    eopf_class_breakpoint_decorator,
)
from eopf.computing.overlap import map_overlap

__all__ = [
    "EOProcessingStep",
    "EOProcessingUnit",
    "ADF",
    "eopf_breakpoint_decorator",
    "eopf_class_breakpoint_decorator",
    "map_overlap",
]
