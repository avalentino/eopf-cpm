"""eopf.computing module provide to re-engineered processor developers a
homogeneous API implementing advanced parallelism features whatever the execution context: HPC, Cloud or local.
"""
from .abstract import (
    EOProcessingStep,
    EOProcessingUnit,
)
from .breakpoint import eopf_breakpoint, eopf_class_breakpoint
from .utils import EOExtractRoiUnit, EORechunkingUnit

__all__ = [
    "EOProcessingStep",
    "EOProcessingUnit",
    "eopf_breakpoint",
    "eopf_class_breakpoint",
    "EOExtractRoiUnit",
    "EORechunkingUnit",
]
