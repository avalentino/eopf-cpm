from eopf.product.store import EOSafeStore
from eopf.product.core import EOProduct

from pytest_lazyfixture import lazy_fixture
import pytest
import numpy
import scipy
import dask
from eopf.numerical.fourier import fft, ifft, fft2d, ifft2d
from eopf.numerical.utils import rechunk_array, wrap_numerical

@pytest.mark.parametrize(
    "legacy_product_path, numerical_func",
    [
        (
            lazy_fixture("S3_OL_1_EFR"),
            [fft, ifft, fft2d, ifft2d]
        ),
    ],
)
def test_fourier_transform(legacy_product_path, numerical_func):
    product = EOProduct("S3_OLCI", storage=EOSafeStore(legacy_product_path))
    with product.open():
        product.load()
        # iterate over each transform function
        for transform in numerical_func:
            variable = product[product.short_names["oa03_radiance"]]
            # Verify that input variable shape and chunks differ
            assert variable.data.shape != variable.data.chunks
            assert len(variable.data[0].chunks[0]) > 1 and len(variable.data[1].chunks[0]) > 1
            transform_fft = transform(variable)
            # Verify that output is rechunked.
            assert len(transform_fft[0].chunks[0]) == 1
            assert len(variable.data[0].chunks[0]) != len(transform_fft[0].chunks[0])
            # Verify data types of variable and FFT transform
            assert variable.data.dtype != transform_fft.dtype
            assert transform_fft.dtype == numpy.complex128

def test_interpolation():
    pass

def test_filtering():
    pass

def test_fitting():
    pass

@pytest.mark.parametrize(
    "legacy_product_path",
    [
        (
            lazy_fixture("S3_OL_1_EFR")
        ),
    ],
)
def test_numerical_wrap(legacy_product_path):
    product = EOProduct("S3_OLCI", storage=EOSafeStore(legacy_product_path))
    with product.open():
        product.load()
        variable1 = product[product.short_names["oa03_radiance"]].data[0]
        variable2 = product[product.short_names["oa04_radiance"]].data[0]
        # Select numpy/scipy function to be wrapped.
        func = numpy.polyfit
        numerical_output = wrap_numerical(func, variable1, variable2, 2)
        numpy_output = func(variable1, variable2, 2)
        # Verify if output data is the same.
        assert numpy.array_equal(numerical_output, numpy_output)
        
        # Try to wrap a function that only works with unchunked data.
        func = dask.array.fft.fft_wrap(scipy.fft.fft)
        variable1 = product[product.short_names["oa03_radiance"]].data
        with pytest.raises(ValueError):
            # Function raise an ValueError since dask supports
            #  FFT only on single chunked data.
            dask_out = func(variable1)
            assert True
        # Wrap numerical catch ValueError, rechunk data and try again
        numerical_out = wrap_numerical(func, variable1)
        assert numerical_out.chunks[0] != variable1.chunks[0]

@pytest.mark.parametrize(
    "legacy_product_path",
    [
        (
            lazy_fixture("S3_OL_1_EFR")
        ),
    ],
)
def test_numerical_rechunking(legacy_product_path):
    product = EOProduct("S3_OLCI", storage=EOSafeStore(legacy_product_path))
    with product.open():
        product.load()
        variable = product[product.short_names["oa03_radiance"]].data
        # Rechunk on specified axis
        chunked_variable = rechunk_array(variable, axis=0)
        # Verify if variable is chunked on axis 0
        assert len(variable.chunks[0]) > 1
        # Verify if rechunked variable is not chunked on axis 0
        assert len(chunked_variable.chunks[0]) == 1
        # Compare axis 0 (rechunked) and 1 of input-output.
        assert variable.chunks[0] != chunked_variable.chunks[0]
        assert variable.chunks[1] == chunked_variable.chunks[1]
        # verify if data integrity is mentained.
        assert numpy.array_equal(variable, chunked_variable)
        # Rechunk on both axes
        chunked_variable = rechunk_array(variable)
        assert len(chunked_variable.chunks[0]) == 1 and len(chunked_variable.chunks[1]) == 1
        # Both axes rechunked, therefore input-output chunks are different
        assert variable.chunks[0] != chunked_variable.chunks[0]
        assert variable.chunks[1] != chunked_variable.chunks[1]
        # verify if data integrity is mentained.
        assert numpy.array_equal(variable, chunked_variable)