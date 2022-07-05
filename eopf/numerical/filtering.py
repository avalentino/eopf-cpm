import scipy.signal
import numpy
from typing import Any

def low_pass_filter(order: int, signal: list, **kwargs: Any) -> numpy.ndarray:
    # wrap 
    # return scipy.signal.butter(order, signal, btype="lowpass", **kwargs)
    ...

def high_pass_filter(order: int, signal: list, **kwargs: Any) -> numpy.ndarray:
    # wrap 
    # return scipy.signal.butter(order, signal, btype="highpass", **kwargs)
    ...

def bandpass_filter(order: int, signal: list, **kwargs: Any) -> numpy.ndarray:
    # wrap 
    # return scipy.signal.butter(order, signal, btype="bandpass", **kwargs)
    ...

def bandstop_filter(order: int, signal: list, **kwargs: Any) -> numpy.ndarray:
    # wrap 
    # return scipy.signal.butter(order, signal, btype="bandstop", **kwargs)
    ...

def fir_filter(taps: int, bands: list, desired: list, **kwargs: Any) -> None:
    # return scipy.signal.firls(taps, bands, desired, **kwargs)
    pass

def iir_filter(order: int, signal: list, **kwargs: Any) -> None:
    # return scipy.signal.iirfilter(order, signal, **kwargs)
    pass