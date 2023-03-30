from itertools import zip_longest
from typing import Any, Iterable, List

import dask.array
import numpy


def polynomial_fitting(poly_a: dask.array.Array, poly_b: dask.array.Array, degree: int) -> dask.array.Array:
    """
    This function is used for Least squares polynomial fit.

    Parameters
    ----------
    poly_a: dask.array, shape (M,)
        Dask array, x-coordinates of the M sample points (x[i], y[i]).
    poly_b: dask.array, shape (M,) or (M, K)
        Dask array y-coordinates, y-coordinates of the sample points.
        Several data sets of sample points sharing the same x-coordinates can be
        fitted at once by passing in a 2D-array that contains one dataset per column.
    degree: int
        Degree of the fitting polynomial
    Return
    ------
    List
        List of fitting coefficients
    """
    if not (isinstance(poly_a, dask.array.Array) and isinstance(poly_b, dask.array.Array)):
        raise TypeError("Input data should be dask-array")
    if len(poly_a.shape) > 1 and len(poly_b.shape) > 1:
        raise AttributeError("Input polynomials must be 1d arrays")
    if len(poly_a.chunks) != len(poly_b.chunks):
        raise AttributeError("Input chunking is different, try rechunk")
    return dask.array.map_blocks(lambda a, b, d: numpy.polyfit(a, b, d), poly_a, poly_b, degree, dtype=numpy.float_)


def polynomial_fitting_parralell(poly_a: dask.array.Array, poly_b: dask.array.Array, degree: Any) -> List[float]:
    """
    This function is used for chunked polynomials that need fitting.
    It produce 3 coefficients for each chunk and the compute and average.
    This function is not lazy.

    Parameters
    ----------
    poly_a: dask.array
        Dask array with chunked data.
    poly_b: dask.array
        Dask array with chunked data.
    degree: int
        Degree of the fitting polynomial
    Return
    ------
    List
        List of average coefficients (min, med, max)
    """
    if not (isinstance(poly_a, dask.array.Array) and isinstance(poly_b, dask.array.Array)):
        raise TypeError("Input data should be dask-array")
    raw_data = polynomial_fitting(poly_a, poly_b, degree)
    return compute_average(raw_data.compute(), degree)


def group_values(iterable: Iterable[Any], grouping: int) -> zip_longest:  # type: ignore
    """
    Group an iterable in smaller subgroups
    EX: Grouping = 2
    [1, 2, 3, 4, 5, 6] -> [(1, 2), (3, 4), (5, 6)]
    EX: Grouping = 3
    [1, 2, 3, 4, 5, 6] -> [(1, 2, 3), (4, 5, 6)]

    Parameters
    ----------
    iterable: List
        iterable list with data
    grouping: int
        length of output groups
    Return
    ------
    List[Tuple]
        Grouped subgroups
    """
    args = [iter(iterable)] * grouping
    return zip_longest(*args)


def compute_average(input_list: List[Any], degree: int) -> List[Any]:
    """
    Create a list for each coefficient, and group items from input_list

    Parameters
    ----------
    input_list: List
        iterable list with data
    Return
    ------
    List
        average value for each coefficient
    """
    mini = medi = maxi = []
    for chunk_points in list(group_values(input_list, degree + 1)):
        mini.append(chunk_points[0])
        medi.append(chunk_points[1])
        maxi.append(chunk_points[2])
    return [(sum(mini) / len(mini), sum(medi) / len(medi), sum(maxi) / len(maxi))]
