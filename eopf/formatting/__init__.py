"""eopf.formatting provide a convenience way to convert object in any eopf workflow.
"""
from .formatters_factory import EOFormatterFactory
from .decorators import formatable_method, formatable_func

__all__ = [
    "EOFormatterFactory",
]
