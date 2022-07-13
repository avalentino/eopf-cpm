from typing import Any, List

import dask
import numpy
import scipy.signal

from eopf.numerical.utils import rechunk_array


def low_pass_filter(order: int, signal: List[Any], **kwargs: Any) -> Any:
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
        The sampling frequncy of the digital system.
    Return
    ----------
    List
        (ndarray, ndarray) or (ndarray, ndarray, float) or ndarray depending on the output parameter.
    """
    # according to output kwarg, output can be numerator/denominator, pole-zero or second order sections
    return scipy.signal.butter(order, signal, btype="lowpass", **kwargs)


def high_pass_filter(order: int, signal: List[Any], **kwargs: Any) -> Any:
    """
    This function is used for creating a Nth-order highpass filtering kernel (analog or digital).
    Inputs/outputs are described above.
    """
    return scipy.signal.butter(order, signal, btype="highpass", **kwargs)


def bandpass_filter(order: int, signal: List[Any], **kwargs: Any) -> Any:
    """
    This function is used for creating a Nth-order bandpass filtering kernel (analog or digital).
    Inputs/outputs are described above.
    """
    return scipy.signal.butter(order, signal, btype="bandpass", **kwargs)


def bandstop_filter(order: int, signal: List[Any], **kwargs: Any) -> Any:
    """
    This function is used for creating a Nth-order bandstop filtering kernel (analog or digital).
    Inputs/outputs are described above.
    """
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


def iir_filter(order: int, signal: Any, **kwargs: Any) -> numpy.ndarray[Any, Any]:
    """
    This function is used in order to calculate the infinite impulse response filter (analog or digital).

    Parameters
    ----------
    order: int
        The order of the filter.
    signal: array_like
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
    if len(signal.shape) > 1:
        raise TypeError("only size-1 arrays can be converted to Python scalars")
    return scipy.signal.iirfilter(order, signal, **kwargs)


def apply_fir_filter(
    input_signal_1: numpy.ndarray[Any, Any], input_signal_2: dask.array, **kwargs: Any
) -> numpy.ndarray[Any, Any]:
    """
    This function is used in order to apply finite impulse response filter.
    Inputs must have same shape and chunking in order to apply fftconvolve.

    Parameters
    ----------
    input_signal_1: numpy.array
        First input, may be the output of kernel builded fitler.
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
            input_signal_1 = rechunk_array(input_signal_1, axis=axis)
        if len(input_signal_2[axis].chunks) > 1:
            input_signal_2 = rechunk_array(input_signal_2, axis=axis)
    return scipy.signal.fftconvolve(input_signal_1, input_signal_2, **kwargs)
    # WIP
    # if hasattr(input_signal_1, "chunks") and hasattr(input_signal_2, "chunks"):
    #   if len(input_signal_1.chunks) > 1 or len(input_signal_2.chunks) > 1:
    #       return chunked_oaconvolve_filter(input_signal_1, input_signal_2, **kwargs)
    # return scipy.signal.fftconvolve(input_signal_1, input_signal_2, **kwargs)


def apply_iir_filter(numerator: List[Any], denominator: List[Any], input_array: dask.array, **kwargs: Any) -> Any:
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
            input_array = rechunk_array(input_array, axis=axis)
    return scipy.signal.filtfilt(numerator, denominator, input_array, **kwargs)


def chunked_oaconvolve_filter(in1: dask.array, in2: dask.array, mode: str = "full", axes: int = None) -> Any:
    # custom filter optimized for chunked data.
    # to be implemented for dask.array instead of numpy.array
    import math

    import numpy as np
    from scipy.signal._signaltools import (
        _apply_conv_mode,
        _calc_oa_lens,
        _freq_domain_conv,
        _init_freq_conv_axes,
    )

    # Check how demanting is this operation
    in1 = numpy.asarray(in1)
    in2 = numpy.asarray(in2)

    #  Returns the inputs and axes in a standard form, eliminating redundant axes
    in1, in2, axes = _init_freq_conv_axes(in1, in2, mode, axes, sorted_axes=True)
    s1 = in1.shape
    s2 = in2.shape
    optimal_sizes = ((-1, -1, s1[i], s2[i]) if i not in axes else _calc_oa_lens(s1[i], s2[i]) for i in range(in1.ndim))
    block_size, overlaps, in1_step, in2_step = zip(*optimal_sizes)

    # Calculate this now since in1 is changed later
    shape_final = [None if i not in axes else s1[i] + s2[i] - 1 for i in range(in1.ndim)]

    nsteps1 = []
    nsteps2 = []
    pad_size1 = []
    pad_size2 = []
    for i in range(in1.ndim):
        if i not in axes:
            pad_size1 += [(0, 0)]
            pad_size2 += [(0, 0)]
            continue

        if s1[i] > in1_step[i]:
            curnstep1 = math.ceil((s1[i] + 1) / in1_step[i])
            if (block_size[i] - overlaps[i]) * curnstep1 < shape_final[i]:
                curnstep1 += 1

            curpad1 = curnstep1 * in1_step[i] - s1[i]
        else:
            curnstep1 = 1
            curpad1 = 0

        if s2[i] > in2_step[i]:
            curnstep2 = math.ceil((s2[i] + 1) / in2_step[i])
            if (block_size[i] - overlaps[i]) * curnstep2 < shape_final[i]:
                curnstep2 += 1

            curpad2 = curnstep2 * in2_step[i] - s2[i]
        else:
            curnstep2 = 1
            curpad2 = 0

        nsteps1 += [curnstep1]
        nsteps2 += [curnstep2]
        pad_size1 += [(0, curpad1)]
        pad_size2 += [(0, curpad2)]

    # Pad the array to a size that can be reshaped to the desired shape
    # if necessary.
    if not all(curpad == (0, 0) for curpad in pad_size1):
        in1 = np.pad(in1, pad_size1, mode="constant", constant_values=0)

    if not all(curpad == (0, 0) for curpad in pad_size2):
        in2 = np.pad(in2, pad_size2, mode="constant", constant_values=0)

    # Reshape the overlap-add parts to input block sizes.
    split_axes = [iax + i for i, iax in enumerate(axes)]
    fft_axes = [iax + 1 for iax in split_axes]

    # We need to put each new dimension before the corresponding dimension
    # being reshaped in order to get the data in the right layout at the end.
    reshape_size1 = list(in1_step)
    reshape_size2 = list(in2_step)
    for i, iax in enumerate(split_axes):
        reshape_size1.insert(iax, nsteps1[i])
        reshape_size2.insert(iax, nsteps2[i])

    in1 = in1.reshape(*reshape_size1)
    in2 = in2.reshape(*reshape_size2)

    # Do the convolution.
    fft_shape = [block_size[i] for i in axes]
    ret = _freq_domain_conv(in1, in2, fft_axes, fft_shape, calc_fast_len=False)

    # Do the overlap-add.
    for ax, ax_fft, ax_split in zip(axes, fft_axes, split_axes):
        overlap = overlaps[ax]
        if overlap is None:
            continue

        ret, overpart = np.split(ret, [-overlap], ax_fft)
        overpart = np.split(overpart, [-1], ax_split)[0]

        ret_overpart = np.split(ret, [overlap], ax_fft)[0]
        ret_overpart = np.split(ret_overpart, [1], ax_split)[1]
        ret_overpart += overpart

    # Reshape back to the correct dimensionality.
    shape_ret = [
        ret.shape[i] if i not in fft_axes else ret.shape[i] * ret.shape[i - 1]
        for i in range(ret.ndim)
        if i not in split_axes
    ]
    ret = ret.reshape(*shape_ret)

    # Slice to the correct size.
    slice_final = tuple([slice(islice) for islice in shape_final])
    ret = ret[slice_final]

    return _apply_conv_mode(ret, s1, s2, mode, axes)
