from typing import Any

import dask.array
from scipy import interpolate


def nearest1d(data_x: dask.array.Array, data_y: dask.array.Array, **kwargs: Any) -> interpolate._interpolate.interp1d:
    """
    Used to Interpolate a 1-D function using nearest-interpolation method.

    Parameters
    ----------
    data_x: array shaped (N,)
        A 1-D array of real values.
    data_y: array shaped (\*, N, \*)
        A N-D array of real values. The length of y along the interpolation axis must be equal to the length of x.

    kwargs
    ----------
    kind: str | int
       Specifies the kind of interpolation as a string or as an integer specifying the order of the
       spline interpolator to use.
    axis: int
       Specifies the axis of y along which to interpolate. Interpolation defaults to the last axis of y.
    copy: bool
        If True, the class makes internal copies of x and y. If False, references to x and y are used.
        The default is to copy.
    bounds_error: bool
        If True, a ValueError is raised any time interpolation is attempted on a value outside of the range of x
        (where extrapolation is necessary). If False, out of bounds values are assigned fill_value. By default,
        an error is raised unless fill_value="extrapolate".

    Return
    ----------
    Callable
        The interpolation function
    """
    if not (isinstance(data_x, dask.array.Array) and isinstance(data_y, dask.array.Array)):
        raise TypeError("Input data should be dask-array")
    if len(data_x) != len(data_y):
        raise ValueError(f"Array sizes must match, \n {interpolate.interp1d.__doc__}")
    return interpolate.interp1d(data_x, data_y, kind="nearest", **kwargs)


def nearest2d(data_x: dask.array.Array, data_y: dask.array.Array, **kwargs: Any) -> interpolate._interpolate.interp2d:
    """
    Used to compute Nearest-neighbor interpolation for multi dimensional input.

    Parameters
    ----------
    data_x: array shaped (Npoints, Ndims)
        Data points coordinates.
    data_y: array shaped (Npoints,)
        Data values.

    kwargs
    ----------
    rescale: bool
        Rescale points to unit cube before performing interpolation.

    Return
    ----------
    Callable
        The interpolation function
    """
    if not (isinstance(data_x, dask.array.Array) and isinstance(data_y, dask.array.Array)):
        raise TypeError("Input data should be dask-array")
    return interpolate.NearestNDInterpolator(data_x, data_y, **kwargs)


def linear1d(data_x: dask.array.Array, data_y: dask.array.Array, **kwargs: Any) -> interpolate._interpolate.interp1d:
    """
    Used to Interpolate a 1-D function using linear-interpolation method.

    Parameters
    ----------
    data_x: array shaped (N,)
        A 1-D array of real values.
    data_y: array shaped (\*, N, \*)
        A N-D array of real values. The length of y along the interpolation axis must be equal to the length of x.

    kwargs
    ----------
    kind: str | int
       Specifies the kind of interpolation as a string or as an integer specifying the order of the
       spline interpolator to use.
    axis: int
       Specifies the axis of y along which to interpolate. Interpolation defaults to the last axis of y.
    copy: bool
        If True, the class makes internal copies of x and y. If False, references to x and y are used.
        The default is to copy.
    bounds_error: bool
        If True, a ValueError is raised any time interpolation is attempted on a value outside of the range of x
        (where extrapolation is necessary). If False, out of bounds values are assigned fill_value. By default,
        an error is raised unless fill_value="extrapolate".

    Return
    ----------
    Callable
        The interpolation function
    """
    if not (isinstance(data_x, dask.array.Array) and isinstance(data_y, dask.array.Array)):
        raise TypeError("Input data should be dask-array")
    if len(data_x) != len(data_y):
        raise ValueError(f"Array sizes must match, \n {interpolate.interp1d.__doc__}")
    return interpolate.interp1d(data_x, data_y, kind="linear", **kwargs)


def linear2d(
    data_x: dask.array.Array,
    data_y: dask.array.Array,
    data_z: dask.array.Array,
    **kwargs: Any,
) -> interpolate._interpolate.interp2d:
    """
    Used to compute linear interpolation over a 2-D grid.

    Parameters
    ----------
    data_x: array shaped (N,)
        data point coordinates, flattened before use if shape is multidimensional.
    data_y: array shaped (N, )
        data point coordinates, flattened before use if shape is multidimensional.
    data_z: array shaped (N,)
        The values of the function to interpolate at the data points, flattened before use if shape is multidimensional.

    kwargs
    ----------
    kind: str | int
        The kind of spline interpolation to use.
    copy: bool
        If True, the class makes internal copies of x, y and z. If False, references are used.
        The default is to copy.
    bounds_error: bool
        If True, a ValueError is raised any time interpolation is attempted on a value outside of the range of x
        (where extrapolation is necessary). If False, out of bounds values are assigned fill_value. By default,
        an error is raised unless fill_value="extrapolate".
    fill_value: Number (int | float | complex)
        If provided, the value to use for points outside of the interpolation domain.

    Return
    ----------
    Callable
        The interpolation function
    """
    if not (
        isinstance(data_x, dask.array.Array)
        and isinstance(data_y, dask.array.Array)
        and isinstance(data_z, dask.array.Array)
    ):
        raise TypeError("Input data should be dask-array")
    return interpolate.interp2d(data_x, data_y, data_z, kind="linear", **kwargs)


def cubic1d(data_x: dask.array.Array, data_y: dask.array.Array, **kwargs: Any) -> interpolate._interpolate.interp1d:
    """
    Used to Interpolate a 1-D function using cubic-interpolation method.

    Parameters
    ----------
    data_x: array shaped (N,)
        A 1-D array of real values.
    data_y: array shaped (\*, N, \*)
        A N-D array of real values. The length of y along the interpolation axis must be equal to the length of x.

    kwargs
    ----------
    kind: str | int
       Specifies the kind of interpolation as a string or as an integer specifying the order of the
       spline interpolator to use.
    axis: int
       Specifies the axis of y along which to interpolate. Interpolation defaults to the last axis of y.
    copy: bool
        If True, the class makes internal copies of x and y. If False, references to x and y are used.
        The default is to copy.
    bounds_error: bool
        If True, a ValueError is raised any time interpolation is attempted on a value outside of the range of x
        (where extrapolation is necessary). If False, out of bounds values are assigned fill_value. By default,
        an error is raised unless fill_value="extrapolate".

    Return
    ----------
    Callable
        The interpolation function
    """
    if not (isinstance(data_x, dask.array.Array) and isinstance(data_y, dask.array.Array)):
        raise TypeError("Input data should be dask-array")
    if len(data_x) != len(data_y):
        raise ValueError(f"Array sizes must match, \n {interpolate.interp1d.__doc__}")
    return interpolate.interp1d(data_x, data_y, kind="cubic", **kwargs)


def cubic2d(
    data_x: dask.array.Array,
    data_y: dask.array.Array,
    data_z: dask.array.Array,
    **kwargs: Any,
) -> interpolate._interpolate.interp2d:
    """
    Used to compute cubic interpolation over a 2-D grid.

    Parameters
    ----------
    data_x: array shaped (N,)
        data point coordinates, flattened before use if shape is multidimensional.
    data_y: array shaped (N, )
        data point coordinates, flattened before use if shape is multidimensional.
    data_z: array shaped (N,)
        The values of the function to interpolate at the data points, flattened before use if shape is multidimensional.

    kwargs
    ----------
    kind: str | int
        The kind of spline interpolation to use.
    copy: bool
        If True, the class makes internal copies of x, y and z. If False, references are used.
        The default is to copy.
    bounds_error: bool
        If True, a ValueError is raised any time interpolation is attempted on a value outside of the range of x
        (where extrapolation is necessary). If False, out of bounds values are assigned fill_value. By default,
        an error is raised unless fill_value="extrapolate".
    fill_value: Number (int | float | complex)
        If provided, the value to use for points outside of the interpolation domain.

    Return
    ----------
    Callable
        The interpolation function
    """
    if not (
        isinstance(data_x, dask.array.Array)
        and isinstance(data_y, dask.array.Array)
        and isinstance(data_z, dask.array.Array)
    ):
        raise TypeError("Input data should be dask-array")
    return interpolate.interp2d(data_x, data_y, data_z, kind="cubic", **kwargs)


def quadratic1d(data_x: dask.array.Array, data_y: dask.array.Array, **kwargs: Any) -> interpolate._interpolate.interp1d:
    """
    Used to Interpolate a 1-D function using quadratic-interpolation method.

    Parameters
    ----------
    data_x: array shaped (N,)
        A 1-D array of real values.
    data_y: array shaped (\*, N, \*)
        A N-D array of real values. The length of y along the interpolation axis must be equal to the length of x.

    kwargs
    ----------
    kind: str | int
       Specifies the kind of interpolation as a string or as an integer specifying the order of the
       spline interpolator to use.
    axis: int
       Specifies the axis of y along which to interpolate. Interpolation defaults to the last axis of y.
    copy: bool
        If True, the class makes internal copies of x and y. If False, references to x and y are used.
        The default is to copy.
    bounds_error: bool
        If True, a ValueError is raised any time interpolation is attempted on a value outside of the range of x
        (where extrapolation is necessary). If False, out of bounds values are assigned fill_value. By default,
        an error is raised unless fill_value="extrapolate".

    Return
    ----------
    Callable
        The interpolation function
    """
    if not (isinstance(data_x, dask.array.Array) and isinstance(data_y, dask.array.Array)):
        raise TypeError("Input data should be dask-array")
    return interpolate.interp1d(data_x, data_y, kind="quadratic", **kwargs)
