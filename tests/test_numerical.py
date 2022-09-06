import dask
import numpy
import pytest
import scipy
from pytest_lazyfixture import lazy_fixture

from eopf.numerical.fitting import polynomial_fitting, polynomial_fitting_parralell
from eopf.numerical.fourier import fft, fft2d, ifft, ifft2d
from eopf.numerical.interpolate import linear1d, nearest1d
from eopf.numerical.utils import rechunk_array, wrap_numerical
from eopf.product.core import EOProduct
from eopf.product.store import EOSafeStore


@pytest.mark.unit
@pytest.mark.parametrize(
    "legacy_product_path, numerical_func",
    [
        (lazy_fixture("S3_OL_1_EFR_ZIP"), [fft, ifft, fft2d, ifft2d]),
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
            transform_fft = transform(variable.data)
            # Verify that output is rechunked.
            assert len(transform_fft[0].chunks[0]) == 1
            assert len(variable.data[0].chunks[0]) != len(transform_fft[0].chunks[0])
            # Verify data types of variable and FFT transform
            assert variable.data.dtype != transform_fft.dtype
            assert transform_fft.dtype == numpy.complex128
            with pytest.raises(TypeError):
                conv_data = numpy.asarray(variable.data)
                transform(conv_data)


@pytest.mark.unit
@pytest.mark.parametrize(
    "legacy_product_path, unidiminterpolation",
    [(lazy_fixture("S3_OL_1_EFR_ZIP"), [nearest1d, linear1d])],
)
def test_interpolation(legacy_product_path, unidiminterpolation):
    product = EOProduct("S3_OLCI", storage=EOSafeStore(legacy_product_path))
    with product.open():
        product.load()
        variable_1 = product[product.short_names["oa04_radiance"]].data[0]
        variable_2 = product[product.short_names["oa05_radiance"]].data[0]
        for function in unidiminterpolation:
            interpolate_func = function(variable_1, variable_2)
            assert variable_1.shape[0] == len(interpolate_func.x)
            assert variable_2.shape[0], len(interpolate_func.y)
            import random

            random_point = random.choice(interpolate_func.x)
            random_scalar = random.uniform(0, 1)

            while random_scalar + random_point > max(interpolate_func.y):
                random_point = random.choice(interpolate_func.x)
                random_scalar = random.uniform(0, 1)

            print(random_scalar, random_point, max(interpolate_func.y))
            assert False
            val = interpolate_func(random_point + random_scalar)
            assert val > min(interpolate_func.x)
            assert val < max(interpolate_func.x)


def test_filtering():
    # To be added real example from Aresys for L0.
    ...


@pytest.mark.unit
@pytest.mark.parametrize(
    "legacy_product_path",
    [
        (lazy_fixture("S3_OL_1_EFR_ZIP")),
    ],
)
def test_fitting(legacy_product_path):
    degree = 2
    product = EOProduct("S3_OLCI", storage=EOSafeStore(legacy_product_path))
    with product.open():
        product.load()
        variable_1 = product[product.short_names["oa01_radiance"]]
        variable_2 = product[product.short_names["oa02_radiance"]]
        # Test polyfit with multidimensional chunked arrays
        fit = polynomial_fitting(variable_1.data[0], variable_2.data[0], degree).compute()
        assert len(variable_1.data[0].chunks) == len(variable_2.data[0].chunks)
        chunk_size = len(variable_1.data[0].chunks[0])
        # polyfit produce a pair of coordinates (shaped degree+1) for each chunk
        assert len(fit) == (degree + 1) * chunk_size  # min, med*n, max per each chunk
        assert isinstance(fit, numpy.ndarray)  # fitting coefficients should be a numpy array
        # Parallell fitting computes average of each coefficient
        # Output lenght should be as desribed, degree + 1
        computed_chunked_fit = polynomial_fitting_parralell(variable_1.data[0], variable_2.data[0], degree)
        assert len(computed_chunked_fit[0]) == degree + 1


@pytest.mark.unit
@pytest.mark.parametrize(
    "legacy_product_path",
    [
        (lazy_fixture("S3_OL_1_EFR_ZIP")),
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
            func(variable1)
            assert True
        # Wrap numerical catch ValueError, rechunk data and try again
        numerical_out = wrap_numerical(func, variable1)
        assert numerical_out.chunks[0] != variable1.chunks[0]


@pytest.mark.unit
@pytest.mark.parametrize(
    "legacy_product_path",
    [
        (lazy_fixture("S3_OL_1_EFR_ZIP")),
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
