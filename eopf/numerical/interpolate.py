from scipy import interpolate
from eopf.product.core import EOVariable
from typing import Any
import dask.array

def nearest1d(data_x: dask.array, data_y: dask.array, **kwargs: Any) -> interpolate._interpolate.interp1d:
    if len(data_x) != len(data_y):
        raise ValueError(f"Array sizes must match, \n {interpolate.interp1d.__doc__}")
    return interpolate.interp1d(data_x, data_y, kind="nearest", **kwargs)

def nearest2d(data_x: dask.array, data_y: dask.array, data_z: dask.array, **kwargs: Any) -> interpolate._interpolate.interp2d:
    # return interpolate.interp2d(data_x, data_y, data_z, kind="quintic", **kwargs)
    # quintinc = nearest?
    pass

def linear1d(data_x: dask.array, data_y: dask.array, **kwargs: Any) -> interpolate._interpolate.interp1d:
    if len(data_x) != len(data_y):
        raise ValueError(f"Array sizes must match, \n {interpolate.interp1d.__doc__}")
    return interpolate.interp1d(data_x, data_y, kind="linear", **kwargs)

def linear2d(data_x: dask.array, data_y: dask.array, data_z: dask.array, **kwargs: Any) -> interpolate._interpolate.interp2d:
    return interpolate.interp2d(data_x, data_y, data_z, kind="linear", **kwargs)

def cubic1d(data_x: dask.array, data_y: dask.array, **kwargs: Any) -> interpolate._interpolate.interp1d:
    if len(data_x) != len(data_y):
        raise ValueError(f"Array sizes must match, \n {interpolate.interp1d.__doc__}")
    return interpolate.interp1d(data_x, data_y, kind="cubic", **kwargs)

def cubic2d(data_x: dask.array, data_y: dask.array, data_z: dask.array, **kwargs: Any) -> interpolate._interpolate.interp2d:
    # ? bicubic = cubic defined in 2d?
    return interpolate.interp2d(data_x, data_y, data_z, kind="cubic", **kwargs)

def quadratic1d() -> None:
    # To be found
    pass