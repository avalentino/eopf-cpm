from typing import Any, List

import numpy
import scipy.signal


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


def iir_filter(order: int, signal: List[Any], **kwargs: Any) -> numpy.ndarray[Any, Any]:
    return scipy.signal.iirfilter(order, signal, **kwargs)


def apply_fir_filter(input_signal_1: List[Any], input_signal_2: List[Any], **kwargs: Any) -> numpy.ndarray[Any, Any]:
    return scipy.signal.fftconvolve(input_signal_1, input_signal_2, **kwargs)


def apply_iir_filter(
    numerator: List[Any], denominator: List[Any], input_array: List[Any], **kwargs: Any
) -> numpy.ndarray[Any, Any]:
    return scipy.signal.filtfilt(numerator, denominator, input_array, **kwargs)
