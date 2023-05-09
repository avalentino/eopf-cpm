from typing import Any

import dask.array


def rechunk_array(data: dask.array.Array, **kwargs: Any) -> dask.array.Array:
    """
    This function is used to rechunk axes of an dask array.
    If axis is not mentioned, first 2 dimension are rechunked.
    If data is already chunked, nothing happened.
    Data shape is not modified during runtime of this function.

    Parameters
    ----------
    data: dask.array
        Numpy / scipy function to be wrapped
    axis: int
        axis on which to perform rechunking.

    Return
    ------
    data
        1dimensional chunked data.
    """
    # rechunk to 1dimensional array
    chunk_size: Any = data.chunks
    # If axis is specified rechunk it, othwerise rechunk whole raster
    if (axis := kwargs.get("axis", None)) is not None:  # Maybe check if axis is an integer
        # Rechunk specified axis if needed
        if len(chunk_size[axis]) > 2:
            return data.rechunk({axis: -1}, block_size_limit=1e8)
    else:
        if len(data.shape) < 2:
            chunks = {0: -1}
            return data.rechunk(chunks, block_size_limit=1e8)
        else:
            chunks = {0: -1, 1: -1}
            if len(chunk_size[0]) > 2 and len(chunk_size[1]) > 2:
                return data.rechunk(chunks, block_size_limit=1e8)
    # No need for rechunk
    return data


def wrap_numerical(func: Any, *args: Any, **kwargs: Any) -> Any:
    """
    This function is used wrap any developer-defined functions from scipy and numpy.
    Args-parameters can also contain chunked data.

    Parameters
    ----------
    func: Callable
        Numpy / scipy function to be wrapped
    *args: Any
        Inputs of wrapped function.
    **kwargs: Any
        Keyword arguments of wrapped function.

    Raises
    ------
    AttributeError:
        If wrapped function raise any exception even if data is/not chunked.

    Return
    ------
    Any
        Output of wrapped function
    """
    try:
        return func(*args, **kwargs)
    except Exception as initial_exception:
        # Try to rechunk each input along axis
        axis = kwargs.get("axis", None)
        if any([hasattr(arr, "chunks") for arr in args]):
            rechunked_data = [rechunk_array(data_array, axis=axis) for data_array in args]
            try:
                return func(*rechunked_data, **kwargs)
            except Exception as final_exception:
                raise AttributeError(
                    f"Function {func.__name__} cannot be called with fully rechunked variables \n"
                    f"exception raised {final_exception}",
                )
        raise AttributeError(f"Function cannot be called, and arrays cannot be rechunked, error {initial_exception}")
