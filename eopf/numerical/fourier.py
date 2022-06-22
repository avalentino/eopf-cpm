import dask.array
from eopf.product.core import EOVariable
from typing import Any, Sized

def rechunk_array(eo_variable: EOVariable) -> dask.array:
    # rechunk to 1dimensional array
    chunk_size: Any = eo_variable.chunks
    if len(chunk_size) == 2:
        if len(chunk_size[0]) > 2 and len(chunk_size[1]) > 2:
            return eo_variable.data.rechunk({0: -1, 1: -1}, block_size_limit=1e8)
        return eo_variable.data
    else:
        raise AttributeError("Variable size incompatible with FT Fourier")

def fft(eo_variable: EOVariable) -> dask.array:
    rechunked_data = rechunk_array(eo_variable)
    return dask.array.fft.fft(rechunked_data)


def ifft(eo_variable: EOVariable) -> dask.array:
    rechunked_data = rechunk_array(eo_variable)
    return dask.array.fft.ifft(rechunked_data)

def fft2d(eo_variable: EOVariable) -> dask.array:
    rechunked_data = rechunk_array(eo_variable)
    return dask.array.fft.fft2(rechunked_data)

def ifft2d(eo_variable: EOVariable) -> dask.array:
    rechunked_data = rechunk_array(eo_variable)
    return dask.array.fft.ifft2(rechunked_data)