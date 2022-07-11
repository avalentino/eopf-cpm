from typing import Any

import dask.array


def rechunk_array(data: dask.array, **kwargs: Any) -> dask.array:
    # rechunk to 1dimensional array
    chunk_size: Any = data.chunks
    # If axis is specified rechunk it, othwerise rechunk whole raster
    if (axis := kwargs.get("axis", None)) is not None:  # Maybe check if axis is an integer
        # Rechunk specified axis if needed
        if len(chunk_size[axis]) > 2:
            return data.rechunk({axis: -1}, block_size_limit=1e8)
    else:
        # Rechunk the first 2 dimensions (row/columns) if needed
        if len(chunk_size[0]) > 2 and len(chunk_size[1]) > 2:
            return data.rechunk({0: -1, 1: -1}, block_size_limit=1e8)
    # No need for rechunk
    return data


def wrap_numerical(func: Any, *args: Any, **kwargs: Any) -> Any:
    #
    try:
        return func(*args, **kwargs)
    except Exception as initial_exception:
        # Try to rechunk each input along axis
        axis = kwargs.get("axis", 0)
        if any([hasattr(arr, "chunks") for arr in args]):
            rechunked_data = [rechunk_array(data_array, axis=axis) for data_array in args]
            try:
                return func(rechunked_data, **kwargs)
            except Exception as final_exception:
                raise AttributeError(
                    f"Function {func.__name__} cannot be called with fully rechunked variables \n"
                    f"exception raised {final_exception}",
                )
        raise AttributeError(f"Function cannot be called, and arrays cannot be rechunked, error {initial_exception}")
