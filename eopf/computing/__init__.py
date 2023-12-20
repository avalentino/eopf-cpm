"""eopf.computing module provide to re-engineered processor developers a
homogeneous API implementing advanced parallelism features whatever the execution context: HPC, Cloud or local.
"""
from .abstract import EOProcessingStep, EOProcessingUnit
from .breakpoint import eopf_breakpoint_decorator, eopf_class_breakpoint_decorator
from .utils import EOExtractRoiUnit, EORechunkingUnit

__all__ = [
    "EOProcessingStep",
    "EOProcessingUnit",
    "eopf_breakpoint_decorator",
    "eopf_class_breakpoint_decorator",
    "EOExtractRoiUnit",
    "EORechunkingUnit",
]
