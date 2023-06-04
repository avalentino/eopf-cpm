"""The store package provides stores and accessors that allow reading and writing the EOProducts.

All stores and accessors are based on the main abstract EOProductStore class.
"""

from .abstract import EOProductStore, EOReadOnlyStore, StorageStatus
from .cog import EOCogStore
from .conveniences import convert, convert_file, remote_dask_cluster
from .netcdf import EONetCDFStore
from .safe import EOSafeStore
from .zarr import EOZarrStore

__all__ = [
    "remote_dask_cluster",
    "convert",
    "convert_file",
    "EOZarrStore",
    "EOProductStore",
    "StorageStatus",
    "EONetCDFStore",
    "EOSafeStore",
    "EOCogStore",
    "EOReadOnlyStore",
]
