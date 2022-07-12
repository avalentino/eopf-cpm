from typing import Any, List

import dask
import numpy
import scipy.signal

from eopf.numerical.utils import rechunk_array


def low_pass_filter(order: int, signal: List[Any], **kwargs: Any) -> Any:
    # according to output kwarg, output can be numerator/denominator, pole-zero or second order sections
    return scipy.signal.butter(order, signal, btype="lowpass", **kwargs)


def high_pass_filter(order: int, signal: List[Any], **kwargs: Any) -> Any:
    return scipy.signal.butter(order, signal, btype="highpass", **kwargs)


def bandpass_filter(order: int, signal: List[Any], **kwargs: Any) -> Any:
    return scipy.signal.butter(order, signal, btype="bandpass", **kwargs)


def bandstop_filter(order: int, signal: List[Any], **kwargs: Any) -> Any:
    return scipy.signal.butter(order, signal, btype="bandstop", **kwargs)


def fir_filter(taps: int, bands: List[Any], desired: List[Any], **kwargs: Any) -> numpy.ndarray[Any, Any]:
    return scipy.signal.remez(taps, bands, desired, **kwargs)


def iir_filter(order: int, signal: Any, **kwargs: Any) -> numpy.ndarray[Any, Any]:
    if len(signal.shape) > 1:
        raise TypeError("only size-1 arrays can be converted to Python scalars")
    return scipy.signal.iirfilter(order, signal, **kwargs)


def apply_fir_filter(
    input_signal_1: numpy.ndarray[Any, Any], input_signal_2: dask.array, **kwargs: Any
) -> numpy.ndarray[Any, Any]:
    # input_signal_1 is (may be) output of a kernel function, and should be an numpy array, not chunked
    # input_signal_2 is EOVariable, therefore data is chunked and should be normalized.
    # check on which axis filter is performed. and check chunking on that axis (rechunk if needed only on that axis.)

    axis = kwargs.get("axes", 0)  # default set to 0 or None? axes not axis !! fftconvolve docs
    if hasattr(input_signal_1, "chunks") and hasattr(input_signal_2, "chunks"):
        if len(input_signal_1[axis].chunks) > 1:
            input_signal_1 = rechunk_array(input_signal_1, axis=axis)
        if len(input_signal_2[axis].chunks) > 1:
            input_signal_2 = rechunk_array(input_signal_2, axis=axis)
        return scipy.signal.fftconvolve(input_signal_1, input_signal_2, **kwargs)
    # WIP
    # return chunked_oaconvolve_filter(input_signal_1, input_signal_2, **kwargs)
    return scipy.signal.fftconvolve(input_signal_1, input_signal_2, **kwargs)


def apply_iir_filter(numerator: List[Any], denominator: List[Any], input_array: dask.array, **kwargs: Any) -> Any:

    # check chunking on input_array only, numerator, denominator are output of filter (ndarrays)
    axis = kwargs.get("axis", None)
    if hasattr(input_array, "chunks"):
        if len(input_array.chunks) > 1:
            input_array = rechunk_array(input_array, axis=axis)
    return scipy.signal.filtfilt(numerator, denominator, input_array, **kwargs)


def chunked_oaconvolve_filter(in1: Any, in2: Any, mode: str = "full", axes: int = None) -> Any:
    # custom filter optimized for chunked data.
    # to be implemented
    pass
