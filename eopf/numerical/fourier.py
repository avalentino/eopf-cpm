from typing import Any

import dask.array
import scipy.fft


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
    dask.array.Array
        A dask array onf which the fft transformation was applied
    """
    from eopf.product.core import EOVariable

    is_eov: bool = False
    if isinstance(data, EOVariable):
        is_eov = True
    axis = kwargs.get("axis", -1)  # get a specific axis, -1 othwerise (select all)
    if is_eov:
        rechunked_data = data.data.rechunk({axis: -1}, block_size_limit=1e8)  # type: ignore
    else:
        rechunked_data = data.rechunk({axis: -1}, block_size_limit=1e8)
    # Register scipy.fft and force dask.array to map it
    scipy_fft = dask.array.fft.fft_wrap(scipy.fft.fft)
    if is_eov:
        return EOVariable(
            name=data.name,  # type: ignore
            data=scipy_fft(rechunked_data, axis=axis, **kwargs),
            parent=data.parent,  # type: ignore
            attrs=data.attrs,  # type: ignore
            dims=data.dims,  # type: ignore
        )
    else:
        return scipy_fft(rechunked_data, axis=axis, **kwargs)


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
    dask.array.Array
        A dask array onf which the iff2 transformation was applied
    """
    from eopf.product.core import EOVariable

    is_eov: bool = False
    if isinstance(data, EOVariable):
        is_eov = True
    axis = kwargs.get("axis", -1)  # get a specific axis, -1 othwerise (select all)
    if is_eov:
        rechunked_data = data.data.rechunk({axis: -1}, block_size_limit=1e8)  # type: ignore
    else:
        rechunked_data = data.rechunk({axis: -1}, block_size_limit=1e8)
    # Register scipy.fft and force dask.array to map it
    scipy_fft = dask.array.fft.fft_wrap(scipy.fft.ifft)
    if is_eov:
        return EOVariable(
            name=data.name,  # type: ignore
            data=scipy_fft(rechunked_data, axis=axis, **kwargs),
            parent=data.parent,  # type: ignore
            attrs=data.attrs,  # type: ignore
            dims=data.dims,  # type: ignore
        )
    else:
        return scipy_fft(rechunked_data, axis=axis, **kwargs)


def fft2d(data: dask.array.Array, **kwargs: Any) -> dask.array.Array:
    """
    This function is used to Compute the 2-D discrete Fourier Transform of an EOVariable.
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

    Raises
    ----------
    AttributeError
        If data has less than 2 dimensions
    ValueError
        If s and axes have different length, or axes not given and len(s) != 2.
    IndexError
        if axes is larger than the last axis of eo_variable.data.

    Return
    ------
    dask.array.Array
        A dask array onf which the fft2 transformation was applied
    """
    from eopf.product.core import EOVariable

    if len(data.shape) < 2:
        raise AttributeError("Variable size incompatible with bidimensional FT Fourier")

    is_eov: bool = False
    if isinstance(data, EOVariable):
        is_eov = True
    # remove chunking to be able to appy fft2
    if is_eov:
        rechunked_data = data.data.rechunk({0: -1, 1: -1})  # type: ignore
    else:
        rechunked_data = data.rechunk({0: -1, 1: -1})
    if is_eov:
        return EOVariable(
            name=data.name,  # type: ignore
            data=dask.array.fft.fft2(rechunked_data, **kwargs),
            parent=data.parent,  # type: ignore
            attrs=data.attrs,  # type: ignore
            dims=data.dims,  # type: ignore
        )
    else:
        return dask.array.fft.fft2(rechunked_data, **kwargs)


def ifft2d(data: dask.array.Array, **kwargs: Any) -> dask.array.Array:
    """
    This function is used to Compute the 2-D inverse discrete Fourier Transform of an EOVariable.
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

    Raises
    ----------
    AttributeError
        If data has less than 2 dimensions
    ValueError
        If s and axes have different length, or axes not given and len(s) != 2.
    IndexError
        if axes is larger than the last axis of eo_variable.data.

    Return
    ------
    dask.array.Array
        A dask array of which the ifft2 transformation was applied
    """
    from eopf.product.core import EOVariable

    if len(data.shape) < 2:
        raise AttributeError("Variable size incompatible with bidimensional FT Fourier")

    is_eov: bool = False
    if isinstance(data, EOVariable):
        is_eov = True
    # remove chunking to be able to apply ifft2
    if is_eov:
        rechunked_data = data.data.rechunk({0: -1, 1: -1})  # type: ignore
    else:
        rechunked_data = data.rechunk({0: -1, 1: -1})
    if is_eov:
        return EOVariable(
            name=data.name,  # type: ignore
            data=dask.array.fft.ifft2(rechunked_data, **kwargs),
            parent=data.parent,  # type: ignore
            attrs=data.attrs,  # type: ignore
            dims=data.dims,  # type: ignore
        )
    else:
        return dask.array.fft.ifft2(rechunked_data, **kwargs)
