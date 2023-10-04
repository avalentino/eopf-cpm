"""eopf.formatting provide a convenience way to convert object in any eopf workflow.
"""
from .decorators import formatable_func, formatable_method
from .formatters_factory import EOFormatterFactory

__all__ = [
    "EOFormatterFactory",
]
