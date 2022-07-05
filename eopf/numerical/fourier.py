from typing import Any

import dask.array
import scipy.fft

from eopf.numerical.utils import rechunk_array
from eopf.product.core import EOVariable


def fft(eo_variable: EOVariable, **kwargs: Any) -> dask.array:
    axis = kwargs.get("axis", -1)  # get a specific axis, -1 othwerise (select all)
    rechunked_data = rechunk_array(eo_variable.data, **kwargs)
    # Register scipy.fft and force dask.array to map it
    scipy_fft = dask.array.fft.fft_wrap(scipy.fft.fft)
    return scipy_fft(rechunked_data, axis=axis)


def ifft(eo_variable: EOVariable, **kwargs: Any) -> dask.array:
    axis = kwargs.get("axis", -1)
    rechunked_data = rechunk_array(eo_variable.data, **kwargs)
    # Register scipy.ifft and force dask.array to map it
    scipy_ifft = dask.array.fft.fft_wrap(scipy.fft.ifft)
    return scipy_ifft(rechunked_data, axis=axis)


def fft2d(eo_variable: EOVariable, **kwargs: Any) -> dask.array:
    if len(eo_variable.data.shape) < 2:
        raise AttributeError("Variable size incompatible with bidimensional FT Fourier")
    rechunked_data = rechunk_array(eo_variable.data)
    return dask.array.fft.fft2(rechunked_data)


def ifft2d(eo_variable: EOVariable, **kwargs: Any) -> dask.array:
    if len(eo_variable.data.shape) < 2:
        raise AttributeError("Variable size incompatible with bidimensional FT Fourier")
    rechunked_data = rechunk_array(eo_variable.data)
    return dask.array.fft.ifft2(rechunked_data)
