"""Earth Observation Platform Core Python Modules"""
from .config import EOConfiguration
from .logging import EOLogging
from .product import EOProduct
from .store.cog import EOCogStore
from .store.conveniences import convert, convert_file, create_product
from .store.netcdf import EONetCDFStore
from .store.safe import EOSafeStore
from .store.zarr import EOZarrStore

# More features to be imported and listed here
__all__ = [
    "EOProduct",
    "EOSafeStore",
    "EOZarrStore",
    "EONetCDFStore",
    "EOCogStore",
    "convert",
    "convert_file",
    "create_product",
    "EOConfiguration",
    "EOLogging",
]
__version__ = "1.4.1"
