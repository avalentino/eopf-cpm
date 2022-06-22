import numpy
import dask.array
from typing import Any

def polynomial_fitting(poly_a: dask.array, poly_b: dask.array, degree: Any) -> dask.array:
    if len(poly_a.shape) > 1 and len(poly_b.shape) > 1:
        raise AttributeError("Input polynoms must be 1d arrays")
    return dask.array.map_blocks(lambda a, b, d: numpy.polyfit(a, b, d), poly_a, poly_b, degree, dtype=numpy.float_)