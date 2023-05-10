from typing import Any, List, Union

import dask.array
import numpy
import scipy.signal


def low_pass_filter(
    order: int, signal: Union[dask.array.Array, numpy.ndarray[Any, Any], List[Any]], **kwargs: Any
) -> Any:
    """
    This function is used for creating a Nth-order lowpass filtering kernel (analog or digital).

    Parameters
    ----------
    order: int
        The order of the filter.
    signal: dask.array / numpy.array
        The critical frequency or frequencies.

    kwargs
    ----------
    analog: bool
        When True, return an analog filter, otherwise digital.
    output: dict {"ba", "zpk", "sos"}
        Type of output: numerator/denominator ("ba"), pole-zero ("zpk"), or second-order sections ("sos").
        Default is "ba".
    fs: float
        The sampling frequency of the digital system.
    Return
    ----------
    List
        (ndarray, ndarray) or (ndarray, ndarray, float) or ndarray depending on the output parameter.
    """
    if type(signal) not in [dask.array.Array, numpy.array, list]:
        raise TypeError("Input signal data type must be an array-like")
    # according to output kwarg, output can be numerator/denominator, pole-zero or second order sections
    return scipy.signal.butter(order, signal, btype="lowpass", **kwargs)


def high_pass_filter(
    order: int, signal: Union[dask.array.Array, numpy.ndarray[Any, Any], List[Any]], **kwargs: Any
) -> Any:
    """
    This function is used for creating a Nth-order highpass filtering kernel (analog or digital).

    Parameters
    ----------
    order: int
        The order of the filter.
    signal: dask.array / numpy.array
        The critical frequency or frequencies.

    kwargs
    ----------
    analog: bool
        When True, return an analog filter, otherwise digital.
    output: dict {"ba", "zpk", "sos"}
        Type of output: numerator/denominator ("ba"), pole-zero ("zpk"), or second-order sections ("sos").
        Default is "ba".
    fs: float
        The sampling frequency of the digital system.
    Return
    ----------
    List
        (ndarray, ndarray) or (ndarray, ndarray, float) or ndarray depending on the output parameter.
    """
    if type(signal) not in [dask.array.Array, numpy.array, list]:
        raise TypeError("Input signal data type must be an array-like")
    return scipy.signal.butter(order, signal, btype="highpass", **kwargs)


def bandpass_filter(
    order: int, signal: Union[dask.array.Array, numpy.ndarray[Any, Any], List[Any]], **kwargs: Any
) -> Any:
    """
    This function is used for creating a Nth-order bandpass filtering kernel (analog or digital).

    Parameters
    ----------
    order: int
        The order of the filter.
    signal: dask.array / numpy.array
        The critical frequency or frequencies.

    kwargs
    ----------
    analog: bool
        When True, return an analog filter, otherwise digital.
    output: dict {"ba", "zpk", "sos"}
        Type of output: numerator/denominator ("ba"), pole-zero ("zpk"), or second-order sections ("sos").
        Default is "ba".
    fs: float
        The sampling frequency of the digital system.
    Return
    ----------
    List
        (ndarray, ndarray) or (ndarray, ndarray, float) or ndarray depending on the output parameter.
    """
    if type(signal) not in [dask.array.Array, numpy.array, list]:
        raise TypeError("Input signal data type must be an array-like")
    return scipy.signal.butter(order, signal, btype="bandpass", **kwargs)


def bandstop_filter(
    order: int, signal: Union[dask.array.Array, numpy.ndarray[Any, Any], List[Any]], **kwargs: Any
) -> Any:
    """
    This function is used for creating a Nth-order bandstop filtering kernel (analog or digital).

    Parameters
    ----------
    order: int
        The order of the filter.
    signal: dask.array / numpy.array
        The critical frequency or frequencies.

    kwargs
    ----------
    analog: bool
        When True, return an analog filter, otherwise digital.
    output: dict {"ba", "zpk", "sos"}
        Type of output: numerator/denominator ("ba"), pole-zero ("zpk"), or second-order sections ("sos").
        Default is "ba".
    fs: float
        The sampling frequency of the digital system.
    Return
    ----------
    List
        (ndarray, ndarray) or (ndarray, ndarray, float) or ndarray depending on the output parameter.
    """
    if type(signal) not in [dask.array.Array, numpy.array, list]:
        raise TypeError("Input signal data type must be an array-like")
    return scipy.signal.butter(order, signal, btype="bandstop", **kwargs)


def fir_filter(taps: int, bands: List[Any], desired: List[Any], **kwargs: Any) -> numpy.ndarray[Any, Any]:
    """
    This function is used in order to calculate the minimax optimal filter using the Remez exchange algorithm.

    Parameters
    ----------
    taps: int
        The desired number of taps in the filter. The number of taps is the number of terms in
        the filter, or the filter order plus one.
    bands: array_like
        A monotonic sequence containing the band edges. All elements must be non-negative and less
        than half the sampling frequency as given by fs.
    desired: array_like
        A sequence half the size of bands containing the desired gain in each of the specified bands

    kwargs
    ----------
    weight: array_like
        A relative weighting to give to each band region. The length of weight has to be half the length of bands.
    type: dict {"bandpass", "differentiator", "hilbert"}
        The type of filter
    maxiter: int
        Maximum number of iterations of the algorithm. Default is 25.
    grid_density: int
        Grid density. The dense grid used in remez is of size (numtaps + 1) * grid_density. Default is 16.
    fs: float
        The sampling frequency of the signal. Default is 1.
    Return
    ----------
    ndarray
        A rank-1 array containing the coefficients of the optimal (in a minimax sense) filter.
    """
    return scipy.signal.remez(taps, bands, desired, **kwargs)


def iir_filter(
    order: int, signal: Union[dask.array.Array, numpy.ndarray[Any, Any]], **kwargs: Any
) -> numpy.ndarray[Any, Any]:
    """
    This function is used in order to calculate the infinite impulse response filter (analog or digital).

    Parameters
    ----------
    order: int
        The order of the filter.
    signal: dask.array
        A scalar or length-2 sequence giving the critical frequencies.

    kwargs
    ----------
    rp: float
       For Chebyshev and elliptic filters, provides the maximum ripple in the passband. (dB)
    rs: float
       For Chebyshev and elliptic filters, provides the minimum attenuation in the stop band. (dB)
    btype: dict {"bandpass", "lowpass", "highpass", "bandstop"}
        The type of filter. Default is "bandpass".
    analog: bool
        When True, return an analog filter, otherwise a digital filter is returned.
    ftype: str {butter, cheby1m cheby2, ellip, bessel}
        The type of IIR filter to design
    output: dict {"ba", "zpk", "sos"}
        Output type.
    fs: float
        The sampling frequency of the digital system.

    Return
    ----------
    List
        (ndarray, ndarray) or (ndarray, ndarray, float) or ndarray depending on the output parameter.
    """
    if type(signal) not in [dask.array.Array, numpy.array]:
        raise TypeError("Input signal data type must be an array-like")

    if len(signal.shape) > 1:
        raise TypeError("only size-1 arrays can be converted to Python scalars")
    return scipy.signal.iirfilter(order, signal, **kwargs)


def apply_fir_filter(
    input_signal_1: numpy.ndarray[Any, Any],
    input_signal_2: Union[dask.array.Array, numpy.ndarray[Any, Any]],
    **kwargs: Any,
) -> numpy.ndarray[Any, Any]:
    """
    This function is used in order to apply finite impulse response filter.
    Inputs must have same shape and chunking in order to apply fftconvolve.

    Parameters
    ----------
    input_signal_1: numpy.array
        First input, may be the output of kernel built filter.
    input_signal_2: numpy.array / dask.array
        Second input, should have the same number of dimensions as input 1.

    kwargs
    ----------
    mode: str {"full", "valid", "same"}
       A string indicating the size of the output
    axes: int
       Axes over which to compute the convolution. The default is over all axes.

    Return
    ----------
    List
        An N-dimensional array containing a subset of the discrete linear convolution of in1 with in2.
    """
    # input_signal_2 is EOVariable.data, therefore data is chunked and should be normalized.
    # check on which axis filter is performed. and check chunking on that axis (rechunk if needed only on that axis.)
    axis = kwargs.get("axes", 0)  # default set to 0 or None? axes not axis !! fftconvolve docs
    if hasattr(input_signal_1, "chunks") and hasattr(input_signal_2, "chunks"):
        if len(input_signal_1[axis].chunks) > 1:
            # input_signal_1 = rechunk_array(input_signal_1, axis=axis)  # type: ignore
            input_signal_1 = input_signal_1.rechunk({axis: -1})  # type: ignore
        if len(input_signal_2[axis].chunks) > 1:
            # input_signal_2 = rechunk_array(input_signal_2, axis=axis)  # type: ignore
            input_signal_2 = input_signal_2.rechunk({axis: -1})  # type: ignore
    return scipy.signal.fftconvolve(input_signal_1, input_signal_2, **kwargs)
    # WIP
    # if hasattr(input_signal_1, "chunks") and hasattr(input_signal_2, "chunks"):
    #   if len(input_signal_1.chunks) > 1 or len(input_signal_2.chunks) > 1:
    #       return chunked_oaconvolve_filter(input_signal_1, input_signal_2, **kwargs)
    # return scipy.signal.fftconvolve(input_signal_1, input_signal_2, **kwargs)


def apply_iir_filter(
    numerator: numpy.ndarray[Any, Any],
    denominator: numpy.ndarray[Any, Any],
    input_array: dask.array.Array,
    **kwargs: Any,
) -> Any:
    """
    Apply a digital filter forward and backward to a signal

    Parameters
    ----------
    numerator: numpy.array
        The numerator coefficient vector of the filter.
    denominator: numpy.array / dask.array
        The denominator coefficient vector of the filter. If a[0] is not 1, then both a and b are normalized by a[0].
    input_array: dask.array
        The array of data to be filtered.

    kwargs
    ----------
    axis: str {"full", "valid", "same"}
       The axis of x to which the filter is applied. Default is -1.
    padtype: str
       Must be "odd", "even", "constant", or None. This determines the type of extension to use
       for the padded signal to which the filter is applied
    padlen: int
        The number of elements by which to extend x at both ends of axis before applying the filter.
    method: str
        Determines the method for handling the edges of the signal, either “pad” or “gust”.

    Return
    ----------
    ndarray
        The filtered output with the same shape as x.
    """
    # check chunking on input_array only, numerator, denominator are output of filter (ndarrays)
    axis = kwargs.get("axis", None)
    if hasattr(input_array, "chunks"):
        if len(input_array.chunks) > 1:
            # input_array = rechunk_array(input_array, axis=axis)
            input_array = input_array.rechunk({axis: -1})
    return scipy.signal.filtfilt(numerator, denominator, input_array, **kwargs)
