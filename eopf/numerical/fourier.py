from typing import Any

import dask.array
import scipy.fft

from eopf.numerical.utils import rechunk_array


def fft(data: dask.array.Array, **kwargs: Any) -> dask.array.Array:
    """
    This function is used to Compute the 1-D discrete Fourier Transform of an EoVariable.

    Parameters
    ----------
    data: dask.array, shape (x,), chunks((*,*), (*,*))
        dask.array unidimensional shaped, multidimensional chunked data.

    kwargs [optional]
    ----------
    n: int
        Length of the transformed axis of the output
    axis: int
        Axis over which to rechunk and compute the FFT. If not given, the last axis is used
    norm: dict {“backward”, “ortho”, “forward”}
        Normalization mode. Default is “backward”
    overwrite_x: bool
        If True, the contents of x can be destroyed; the default is False.
    workers: int
        Maximum number of workers to use for parallel computation.

    Raises
    ----------
    IndexError
        if axes is larger than the last axis of eo_variable.data.

    Return
    ------
    ndarray[Complex]
        The truncated or zero-padded input, transformed along the axis indicated by axis,
    """
    if type(data) is not dask.array.Array:
        raise TypeError("Input data type must be an array-like")
    axis = kwargs.get("axis", -1)  # get a specific axis, -1 othwerise (select all)
    rechunked_data = rechunk_array(data, **kwargs)
    # Register scipy.fft and force dask.array to map it
    scipy_fft = dask.array.fft.fft_wrap(scipy.fft.fft)
    return scipy_fft(rechunked_data, axis=axis)


def ifft(data: dask.array.Array, **kwargs: Any) -> dask.array.Array:
    """
    This function is used to Compute the 1-D inverse discrete Fourier Transform of an EoVariable.

    Parameters
    ----------
    data: dask.array, shape (x,), chunks((*,*), (*,*))
        dask.array unidimensional shaped, multidimensional chunked data.

    kwargs [optional]
    ----------
    n: int
        Length of the transformed axis of the output
    axis: int
        Axis over which to rechunk and compute the FFT. If not given, the last axis is used
    norm: dict {“backward”, “ortho”, “forward”}
        Normalization mode. Default is “backward”
    overwrite_x: bool
        If True, the contents of x can be destroyed; the default is False.
    workers: int
        Maximum number of workers to use for parallel computation.

    Raises
    ----------
    IndexError
        if axes is larger than the last axis of eo_variable.data.

    Return
    ------
    ndarray[Complex]
        The truncated or zero-padded input, transformed along the axis indicated by axis,
    """
    if type(data) is not dask.array.Array:
        raise TypeError("Input data type must be an array-like")
    axis = kwargs.get("axis", -1)
    rechunked_data = rechunk_array(data, **kwargs)
    # Register scipy.ifft and force dask.array to map it
    scipy_ifft = dask.array.fft.fft_wrap(scipy.fft.ifft)
    return scipy_ifft(rechunked_data, axis=axis)


def fft2d(data: dask.array.Array, **kwargs: Any) -> dask.array.Array:
    """
    This function is used to Compute the 2-D discrete Fourier Transform of an EoVariable.
    By default, the transform is computed over the last two axes of the input array

    Parameters
    ----------
    data: dask.array, shape (x,y), chunks((*,*), (*,*))
        dask.array multidimensional shaped, multidimensional chunked data.

    kwargs [optional]
    ----------
    s: sequence of ints
        Shape (length of each transformed axis) of the output
    axes: sequence of ints
        Axes over which to compute the FFT. If not given, the last two axes are used.
    norm: dict {“backward”, “ortho”, “forward”}
        Normalization mode. Default is “backward”
    overwrite_x: bool
        If True, the contents of x can be destroyed; the default is False.
    workers: int
        Maximum number of workers to use for parallel computation.

    Raises
    ----------
    ValueError
        If s and axes have different length, or axes not given and len(s) != 2.
    IndexError
        if axes is larger than the last axis of eo_variable.data.

    Return
    ------
    ndarray[Complex]
        The truncated or zero-padded input, transformed along the axis indicated by axis,
    """
    if type(data) is not dask.array.Array:
        raise TypeError("Input data type must be an array-like")
    if len(data.shape) < 2:
        raise AttributeError("Variable size incompatible with bidimensional FT Fourier")
    rechunked_data = rechunk_array(data)
    return dask.array.fft.fft2(rechunked_data)


def ifft2d(data: dask.array.Array, **kwargs: Any) -> dask.array.Array:
    """
    This function is used to Compute the 2-D inverse discrete Fourier Transform of an EoVariable.
    By default, the transform is computed over the last two axes of the input array

    Parameters
    ----------
    data: dask.array, shape (x,y), chunks((*,*), (*,*))
        dask.array multidimensional shaped, multidimensional chunked data.

    kwargs [optional]
    ----------
    s: sequence of ints
        Shape (length of each transformed axis) of the output
    axes: sequence of ints
        Axes over which to compute the FFT. If not given, the last two axes are used.
    norm: dict {“backward”, “ortho”, “forward”}
        Normalization mode. Default is “backward”
    overwrite_x: bool
        If True, the contents of x can be destroyed; the default is False.
    workers: int
        Maximum number of workers to use for parallel computation.

    Raises
    ----------
    ValueError
        If s and axes have different length, or axes not given and len(s) != 2.
    IndexError
        if axes is larger than the last axis of eo_variable.data.

    Return
    ------
    ndarray[Complex]
        The truncated or zero-padded input, transformed along the axis indicated by axis,
    """
    if type(data) is not dask.array.Array:
        raise TypeError("Input data type must be an array-like")
    if len(data.shape) < 2:
        raise AttributeError("Variable size incompatible with bidimensional FT Fourier")
    rechunked_data = rechunk_array(data)
    return dask.array.fft.ifft2(rechunked_data)
