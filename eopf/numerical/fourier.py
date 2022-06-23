from typing import Any

import dask.array

from eopf.product.core import EOVariable


def rechunk_array(eo_variable: EOVariable, **kwargs: Any) -> dask.array:
    # rechunk to 1dimensional array
    chunk_size: Any = eo_variable.chunks
    # If axis is specified rechunk it, othwerise whole raster
    if (axis := kwargs.get("axis", None)) is not None:
        chunking_expression = {axis: -1}
    else:
        chunking_expression = {0: -1, 1: -1}
    # chunking_expression = {axis: -1} if (axis := kwargs.get("axis", None)) else {0: -1, 1: -1}
    if len(chunk_size) == 2:
        if len(chunk_size[0]) > 2 and len(chunk_size[1]) > 2:
            return eo_variable.data.rechunk(chunking_expression, block_size_limit=1e8)
        return eo_variable.data
    else:
        raise AttributeError("Variable size incompatible with FT Fourier")


def fft(eo_variable: EOVariable, **kwargs: Any) -> dask.array:
    axis = kwargs.get("axis", -1)  # get a specific axis, -1 othwerise (select all)
    rechunked_data = rechunk_array(eo_variable, **kwargs)
    return dask.array.fft.fft(rechunked_data, axis=axis)


def ifft(eo_variable: EOVariable, **kwargs: Any) -> dask.array:
    axis = kwargs.get("axis", -1)
    rechunked_data = rechunk_array(eo_variable)
    return dask.array.fft.ifft(rechunked_data, axis=axis)


def fft2d(eo_variable: EOVariable, **kwargs: Any) -> dask.array:
    axis = kwargs.get("axis", -1)
    rechunked_data = rechunk_array(eo_variable)
    return dask.array.fft.fft2(rechunked_data, axis=axis)


def ifft2d(eo_variable: EOVariable, **kwargs: Any) -> dask.array:
    axis = kwargs.get("axis", -1)
    rechunked_data = rechunk_array(eo_variable)
    return dask.array.fft.ifft2(rechunked_data, axis=axis)
