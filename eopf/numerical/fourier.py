from typing import Any

import dask.array
import scipy.fft

from eopf.product.core import EOVariable


def rechunk_array(eo_variable: EOVariable, **kwargs: Any) -> dask.array:
    # rechunk to 1dimensional array
    chunk_size: Any = eo_variable.chunks
    # If axis is specified rechunk it, othwerise rechunk whole raster
    if (axis := kwargs.get("axis", None)) is not None:  # Maybe check if axis is an integer
        # Rechunk specified axis if needed
        if len(chunk_size[axis]) > 2:
            return eo_variable.data.rechunk({axis: -1}, block_size_limit=1e8)
    else:
        # Rechunk the first 2 dimensions (row/columns) if needed
        if len(chunk_size[0]) > 2 and len(chunk_size[1]) > 2:
            return eo_variable.data.rechunk({0: -1, 1: -1}, block_size_limit=1e8)
    # No need for rechunk
    return eo_variable.data


def fft(eo_variable: EOVariable, **kwargs: Any) -> dask.array:
    axis = kwargs.get("axis", -1)  # get a specific axis, -1 othwerise (select all)
    rechunked_data = rechunk_array(eo_variable, **kwargs)
    # Register scipy.fft and force dask.array to map it
    scipy_fft = dask.array.fft.fft_wrap(scipy.fft.fft)
    return scipy_fft(rechunked_data, axis=axis)


def ifft(eo_variable: EOVariable, **kwargs: Any) -> dask.array:
    axis = kwargs.get("axis", -1)
    rechunked_data = rechunk_array(eo_variable, **kwargs)
    # Register scipy.ifft and force dask.array to map it
    scipy_ifft = dask.array.fft.fft_wrap(scipy.fft.ifft)
    return scipy_ifft(rechunked_data, axis=axis)


def fft2d(eo_variable: EOVariable, **kwargs: Any) -> dask.array:
    if len(eo_variable.data.shape) < 2:
        raise AttributeError("Variable size incompatible with bidimensional FT Fourier")
    rechunked_data = rechunk_array(eo_variable)
    return dask.array.fft.fft2(rechunked_data)


def ifft2d(eo_variable: EOVariable, **kwargs: Any) -> dask.array:
    if len(eo_variable.data.shape) < 2:
        raise AttributeError("Variable size incompatible with bidimensional FT Fourier")
    rechunked_data = rechunk_array(eo_variable)
    return dask.array.fft.ifft2(rechunked_data)
