from itertools import zip_longest
from typing import Any, Iterable, List

import dask.array
import numpy


def polynomial_fitting(poly_a: dask.array, poly_b: dask.array, degree: Any) -> dask.array:
    if len(poly_a.shape) > 1 and len(poly_b.shape) > 1:
        raise AttributeError("Input polynoms must be 1d arrays")
    if len(poly_a.chunks) != len(poly_b.chunks):
        raise AttributeError("Input chunking is different, try rechunk")
    return dask.array.map_blocks(lambda a, b, d: numpy.polyfit(a, b, d), poly_a, poly_b, degree, dtype=numpy.float_)


def polynomial_fitting_parralell(poly_a: dask.array, poly_b: dask.array, degree: Any) -> List[float]:
    raw_data = polynomial_fitting(poly_a, poly_b, degree)
    return compute_average(raw_data.compute(), degree)


def group_values(iterable: Iterable[Any], grouping: int) -> zip_longest[Any]:
    # Group an iterable in smaller subgroups [1, 2, 3, 4, 5, 6] -> [(1, 2), (3, 4), (5, 6)]
    args = [iter(iterable)] * grouping
    return zip_longest(*args)


def compute_average(input_list: List[Any], degree: int) -> List[Any]:
    # Create a list for each coefficient, and group items from input_list
    mini = medi = maxi = []
    for chunk_points in list(group_values(input_list, degree + 1)):
        mini.append(chunk_points[0])
        medi.append(chunk_points[1])
        maxi.append(chunk_points[2])
    # Return average value for each coefficient
    return [(sum(mini) / len(mini), sum(medi) / len(medi), sum(maxi) / len(maxi))]
