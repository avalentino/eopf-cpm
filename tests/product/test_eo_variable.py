#
# Copyright (C) 2025 ESA
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
import operator
from copy import copy, deepcopy

import dask.array as da
import numpy as np
import pytest
import xarray
from hypothesis import given
from hypothesis import strategies as st
from hypothesis.extra import numpy as xps
from pytest_lazyfixture import lazy_fixture

from eopf.common.constants import EOV_IS_SCALED
from eopf.exceptions.errors import EOVariableInvalidDimensionsError
from eopf.product import EOVariable
from tests.utils import assert_eovariable_equal, realize_strategy


@st.composite
def eovariable_strategie(draw, name="", data=None, dims=tuple(), with_input=True):
    var_data = draw(realize_strategy(data))
    var_dims = draw(realize_strategy(dims))

    variable = EOVariable(name, data=var_data, dims=var_dims)
    if not with_input:
        return variable

    if not var_dims:
        if hasattr(var_data, "shape"):
            shape = var_data.shape
        else:
            shape = np.array(var_data).shape
        var_dims = tuple(f"dim_{i}" for i in range(len(shape)))

    return variable, var_data, var_dims


@pytest.mark.unit
@given(
    variable=st.one_of(
        eovariable_strategie(data=xps.arrays(dtype="float64", shape=(2, 2))),
        eovariable_strategie(data=xps.arrays(dtype="float64", shape=(2, 2)), dims=("a", "b")),
    ),
)
def test_data_access(dask_context, variable):
    variable, data, _ = variable
    assert np.array_equal(variable.data, data, equal_nan=True)


@pytest.mark.unit
@pytest.mark.parametrize("copy_func", [copy, deepcopy])
@given(
    variable=st.one_of(
        eovariable_strategie(data=xps.arrays(dtype="float64", shape=(2, 2))),
        eovariable_strategie(data=xps.arrays(dtype="float64", shape=(2, 2)), dims=("a", "b")),
    ),
)
def test_copy(dask_context, variable, copy_func):
    variable, data, _ = variable
    eo_var_cp = copy_func(variable)
    assert_eovariable_equal(variable, eo_var_cp)


@pytest.mark.unit
@given(
    variable=st.one_of(
        eovariable_strategie(data=xps.arrays(dtype="float64", shape=(2, 2))),
        eovariable_strategie(data=xps.arrays(dtype="float64", shape=(2, 2)), dims=("a", "b")),
    ),
)
def test_indexing(dask_context, variable):
    variable, data, dims = variable
    data = xarray.DataArray(data=data, dims=dims)

    assert np.array_equal(variable[dims[0]], data[dims[0]])


@pytest.mark.unit
@given(
    variable=st.one_of(
        eovariable_strategie(data=xps.arrays(dtype="float64", shape=(2, 2))),
        eovariable_strategie(data=xps.arrays(dtype="float64", shape=(2, 2)), dims=("a", "b")),
    ),
)
def test_selection(dask_context, variable):
    variable, data, dims = variable
    data = xarray.DataArray(data=data, dims=dims)
    assert np.array_equal(variable.isel(**{dims[0]: [0, 1]}), data.isel(**{dims[0]: [0, 1]}), equal_nan=True)


@pytest.mark.unit
@pytest.mark.parametrize(
    "data, dims, exception_type",
    [
        (np.array([[1, 2], [3, 4]]), "a", EOVariableInvalidDimensionsError),
        (np.array([[1, 2], [3, 4]]), ("a",), EOVariableInvalidDimensionsError),
        (np.array([[1, 2], [3, 4]]), ("a", "b", "c"), EOVariableInvalidDimensionsError),
        (None, "a", EOVariableInvalidDimensionsError),
        (None, ("a",), EOVariableInvalidDimensionsError),
        (None, ("a", "b"), EOVariableInvalidDimensionsError),
        (None, ("a", "b", "c"), EOVariableInvalidDimensionsError),
    ],
)
def test_set_dimensions(dask_context, data, dims, exception_type):
    with pytest.raises(exception_type):
        EOVariable("var", data=data, dims=dims)


@pytest.mark.unit
@pytest.mark.parametrize("new_dims", [("21", "34"), (22, 33)])
@given(
    variable=st.one_of(
        eovariable_strategie(data=xps.arrays(dtype="float64", shape=(2, 2))),
        eovariable_strategie(data=xps.arrays(dtype="float64", shape=(2, 2)), dims=("a", "b")),
    ),
)
def test_multiple_dims(dask_context, variable, new_dims):
    var, _, dims = variable
    assert var.dims == dims
    assert var.dims == var._data.dims
    with pytest.raises(EOVariableInvalidDimensionsError):
        var.assign_dims(("a",))
    with pytest.raises(EOVariableInvalidDimensionsError):
        var.assign_dims(("a", "b", "c"))
    var.assign_dims(new_dims)
    assert var.dims == var._data.dims
    assert var.dims == new_dims


@pytest.mark.unit
@given(
    variable=st.one_of(
        eovariable_strategie(data=xps.arrays(dtype="float64", shape=tuple())),
        eovariable_strategie(data=xps.arrays(dtype="float64", shape=tuple()), dims=tuple()),
    ),
)
def test_without_dims(dask_context, variable):
    var_empty, _, dims = variable
    assert var_empty.dims == dims
    assert var_empty.dims == var_empty._data.dims
    with pytest.raises(EOVariableInvalidDimensionsError):
        var_empty.assign_dims(("a",))
    var_empty.assign_dims(tuple())
    assert var_empty.dims == tuple()
    assert var_empty._data.dims == tuple()


@pytest.mark.unit
@pytest.mark.parametrize(
    "ops_name",
    [
        "__radd__",
        "__rsub__",
        "__rmul__",
        "__add__",
        "__sub__",
        "__mul__",
        "__mod__",
        "__truediv__",
        "__floordiv__",
        "__rtruediv__",
        "__rfloordiv__",
        "__le__",
        "__lt__",
        "__ge__",
        "__gt__",
        # "__eq__", -> Handled in EOVarEqualMixin
        # "__ne__",-> Handled in EOVarEqualMixin
        "__pow__",
        "__rpow__",
        "__rmod__",
    ],
)
@given(
    a=eovariable_strategie(data=xps.arrays(dtype="float64", shape=(3, 3, 3)), with_input=False),
    b=eovariable_strategie(data=xps.arrays(dtype="float64", shape=(3, 3, 3)), with_input=False),
)
def test_binary_ops_eovar_mixin(dask_context, a, b, ops_name):

    if (ops_name == "__eq__") or (ops_name == "__ne__"):
        ops_eo = getattr(a, ops_name)(b)
        assert isinstance(ops_eo, bool)
        if ops_name == "__eq__":
            ops_xr = getattr(a._data, ops_name)(b._data).compute().all()
        else:
            ops_xr = getattr(a._data, ops_name)(b._data).compute().any()
    else:
        ops_eo = getattr(a, ops_name)(b).compute()
        assert isinstance(ops_eo, EOVariable)
        ops_xr = getattr(a._data, ops_name)(b._data).compute()

    assert np.array_equal(ops_eo, ops_xr, equal_nan=True)


@pytest.mark.unit
@pytest.mark.parametrize(
    "ops_name",
    [
        "__radd__",
        "__rsub__",
        "__rmul__",
        "__add__",
        "__sub__",
        "__mul__",
        "__mod__",
        "__truediv__",
        "__floordiv__",
        "__rtruediv__",
        "__rfloordiv__",
        "__le__",
        "__lt__",
        "__ge__",
        "__gt__",
        "__pow__",
        "__rpow__",
        "__rmod__",
    ],
)
@given(
    a=eovariable_strategie(
        data=xps.arrays(
            dtype="float64",
            shape=(3, 3, 3),
            elements=st.integers(min_value=-100, max_value=100) | st.floats(min_value=-100, max_value=100),
        ),
        with_input=False,
    ),
    b=st.one_of(st.integers(min_value=-10, max_value=10)),
)
def test_binary_ops_scalar_mixin(dask_context, a, b, ops_name):
    ops_eo = getattr(a, ops_name)(b).compute()
    assert isinstance(ops_eo, EOVariable)
    ops_xr = getattr(a._data, ops_name)(b).compute()
    assert np.array_equal(ops_eo, ops_xr, equal_nan=True)
    ops_eo = getattr(a, ops_name)(1.2).compute()
    assert isinstance(ops_eo, EOVariable)
    ops_xr = getattr(a._data, ops_name)(1.2).compute()
    assert np.array_equal(ops_eo, ops_xr, equal_nan=True)


@pytest.mark.unit
@given(
    a=eovariable_strategie(
        data=xps.arrays(
            dtype="float64",
            shape=(3, 3, 3),
            elements=st.integers(min_value=-100, max_value=100) | st.floats(min_value=-100, max_value=100),
        ),
        with_input=False,
    ),
)
@pytest.mark.parametrize(
    "b",
    [
        1,
        2.3,
    ],
)
def test_binary_heterogen_ufunc(dask_context, a, b):
    import dask.array as da

    float_result = da.divide(a, b).compute()
    int_result = da.divide(a, b).astype(np.intc).compute()
    for int_result, float_result in zip(
        np.ndarray.flatten(int_result.data.data),
        np.ndarray.flatten(float_result.data.data),
    ):
        assert int_result == int(float_result)


@pytest.mark.unit
@pytest.mark.parametrize("ops_name", ["__and__", "__or__", "__xor__", "__rand__", "__ror__", "__rxor__"])
@given(
    a=eovariable_strategie(data=xps.arrays(dtype="bool", shape=(3, 3, 3), elements=st.booleans()), with_input=False),
    b=eovariable_strategie(data=xps.arrays(dtype="bool", shape=(3, 3, 3), elements=st.booleans()), with_input=False),
)
def test_boolean_ops_mixin(dask_context, a, b, ops_name):
    ops_eo = getattr(a, ops_name)(b).compute()
    assert isinstance(ops_eo, EOVariable)
    ops_xr = getattr(a._data, ops_name)(b._data).compute()
    assert np.array_equal(ops_eo, ops_xr)


@pytest.mark.unit
@pytest.mark.parametrize(
    "ops_name",
    [
        "__iadd__",
        "__isub__",
        "__imul__",
        "__ipow__",
        "__itruediv__",
        "__ifloordiv__",
        "__imod__",
    ],
)
@given(
    a=eovariable_strategie(data=xps.arrays(dtype="float64", shape=(3, 3, 3)), with_input=False),
    b=eovariable_strategie(data=xps.arrays(dtype="float64", shape=(3, 3, 3)), with_input=False),
)
def test_inplace(dask_context, a, b, ops_name):
    new_a = a._data.copy()
    getattr(a, ops_name)(b).compute()
    assert isinstance(a, EOVariable)
    getattr(new_a, ops_name)(b._data).compute()
    assert np.array_equal(a, new_a, equal_nan=True)
    assert new_a is not a._data


@pytest.mark.unit
@pytest.mark.parametrize(
    "ops_name",
    [
        "__iadd__",
        "__isub__",
        "__imul__",
        "__ipow__",
        "__itruediv__",
        "__ifloordiv__",
        "__imod__",
    ],
)
@given(
    a=eovariable_strategie(data=xps.arrays(dtype="float64", shape=(3, 3, 3)), with_input=False),
    b=eovariable_strategie(data=xps.arrays(dtype="float64", shape=(3, 3, 3)), with_input=False),
)
def test_ops_inplace(dask_context, a, b, ops_name):
    new_a = a._data.copy()
    getattr(a, ops_name)(b).compute()

    assert isinstance(a, EOVariable)
    getattr(new_a, ops_name)(b._data).compute()
    assert np.array_equal(a, new_a, equal_nan=True)
    assert new_a is not a._data


@pytest.mark.unit
@pytest.mark.parametrize(
    "ops_name",
    [
        "__ixor__",
        "__ior__",
        "__iand__",
    ],
)
@given(
    a=eovariable_strategie(data=xps.arrays(dtype="bool", shape=(3, 3, 3)), with_input=False),
    b=eovariable_strategie(data=xps.arrays(dtype="bool", shape=(3, 3, 3)), with_input=False),
)
def test_bool_ops_inplace(dask_context, a, b, ops_name):
    new_a = a._data.copy()
    getattr(a, ops_name)(b).compute()
    assert isinstance(a, EOVariable)
    getattr(new_a, ops_name)(b._data).compute()
    assert np.array_equal(a, new_a, equal_nan=True)
    assert new_a is not a._data


@pytest.mark.unit
@pytest.mark.parametrize(
    "func",
    [
        pytest.param(operator.neg, id="negate"),
        pytest.param(operator.pos, id="pos"),
        pytest.param(operator.abs, id="abs"),
        pytest.param(operator.invert, id="invert"),
        pytest.param(np.round, id="round"),
        pytest.param(np.conj, id="conj"),
        pytest.param(np.conjugate, id="conjugate"),
    ],
)
@given(
    a=eovariable_strategie(
        data=xps.arrays(dtype="int64", shape=(3, 3), elements={"allow_nan": False}),
        with_input=False,
    ),
)
def test_unary_ops(dask_context, a, func):
    ops_eo = func(a).compute()
    assert isinstance(ops_eo, EOVariable)
    ops_xr = func(a._data).compute()
    assert np.array_equal(ops_eo, ops_xr, equal_nan=True)


@pytest.mark.unit
@pytest.mark.parametrize(
    "func",
    [
        pytest.param(np.argsort, id="argsort"),
    ],
)
@given(
    a=eovariable_strategie(
        data=xps.arrays(dtype="int64", shape=(3, 3), elements={"allow_nan": False}),
        with_input=False,
    ),
)
def test_unary_ops_failed(dask_context, a, func):
    with pytest.raises(NotImplementedError, match="'argsort' is not yet a valid method on dask arrays"):
        func(a).compute()
    with pytest.raises(NotImplementedError, match="'argsort' is not yet a valid method on dask arrays"):
        func(a._data).compute()


@pytest.mark.unit
@pytest.mark.parametrize(
    "conv",
    [
        float,
        complex,
        int,
        bool,
    ],
)
@given(
    a=eovariable_strategie(
        data=xps.arrays(dtype="int64", shape=(1,), elements={"allow_nan": False}),
        with_input=False,
    ),
)
def test_conversion_1d(dask_context, a, conv):
    conv_a = conv(a)
    assert isinstance(conv_a, conv)
    assert np.array_equal(conv_a, conv(a._data))


@pytest.mark.unit
@pytest.mark.parametrize(
    "conv, exc",
    [
        (float, TypeError),
        (complex, TypeError),
        (int, TypeError),
        (bool, ValueError),
    ],
)
@given(
    a=eovariable_strategie(
        data=xps.arrays(dtype="int64", shape=(3, 3), elements={"allow_nan": False}),
        with_input=False,
    ),
)
def test_conversion_failed(dask_context, a, conv, exc):
    with pytest.raises(exc):
        conv(a)
    with pytest.raises(exc):
        conv(a._data)


@pytest.fixture
def indexable_eovar():
    return EOVariable("a_name", data=np.random.sample(size=(20, 20)))


@pytest.mark.unit
@pytest.mark.parametrize(
    "variable, region, reference",
    [
        (lazy_fixture("indexable_eovar"), (0, 0, 10, 10), lazy_fixture("indexable_eovar")),
        (lazy_fixture("indexable_eovar"), (3, 3, 10, 17), lazy_fixture("indexable_eovar")),
        (
            lazy_fixture("indexable_eovar"),
            (3, 1, 10, 17),
            lazy_fixture("indexable_eovar"),
        ),
        (lazy_fixture("indexable_eovar"), (3, 1, 10, 17), lazy_fixture("indexable_eovar")),
        (
            lazy_fixture("indexable_eovar"),
            (3, 1, 10, 17),
            lazy_fixture("indexable_eovar"),
        ),
    ],
)
def test_indexing_and_filtering(
    variable: EOVariable,
    region: tuple[int, int, int, int],
    reference: str,
):
    x = variable.subset(region, reference=reference)
    assert isinstance(x, EOVariable)
    start_x, end_x = region[0], region[0] + region[2]
    start_y, end_y = region[1], region[1] + region[3]

    assert all(size in (region[2], region[3]) for size in x.sizes.values())
    if len(x.dims) == 2:
        assert np.array_equal(
            variable[start_x:end_x, start_y:end_y],
            x,
        )
    else:
        if x.dims[0] == region[2]:
            assert np.array_equal(variable[start_x:end_x], x)
        else:
            assert np.array_equal(variable[start_y:end_y], x)




@pytest.mark.unit
def test_chunk_variable(scaled_mask_eovar):
    assert scaled_mask_eovar.chunks == ((3, 3, 3, 3, 3, 3, 2), (3, 3, 3, 3, 3, 3, 2))
    assert scaled_mask_eovar.chunksizes == {"dim_0": (3, 3, 3, 3, 3, 3, 2), "dim_1": (3, 3, 3, 3, 3, 3, 2)}
    scaled_mask_eovar.chunk((1, 1))
    assert scaled_mask_eovar.chunks == (
        (1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
        (1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    )
    assert scaled_mask_eovar.chunksizes == {
        "dim_0": (1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
        "dim_1": (1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    }

@pytest.fixture
def scaled_mask_eovar():
    return (
        EOVariable(
            "a_name",
            data=da.random.random((20, 20), chunks=(3, 3)),
            attrs={"valid_min": 0.1, "valid_max": 0.8, "scale_factor": 0.5},
        )
        .mask(valid_min=0.1, valid_max=0.8)
        .scale(scale_factor=0.5)
    )


@pytest.mark.unit
def test_scale_unscale_variable(scaled_mask_eovar):
    assert scaled_mask_eovar.is_scaled
    assert scaled_mask_eovar.is_masked
    original_data = deepcopy(scaled_mask_eovar.data.data)
    scaled_mask_eovar.unscale()
    assert scaled_mask_eovar.is_scaled is False
    scaled_mask_eovar.scale()
    assert scaled_mask_eovar.is_scaled is True
    assert np.allclose(original_data, scaled_mask_eovar.data.data, equal_nan=True, rtol=0.01)


@pytest.mark.unit
def test_scale_coordinates_scale_apply_to_unscaled():
    """
    Check that when an EOVariable was not previously scaled,
    the 'scale' method call with scale_apply=True,
    will scale the coordinates with the
    'scale_factor' and 'add_offset' defined as per coordinates attributes.

    """

    # Build the EOVariable
    # Create a 10x10 Dask array filled with ones
    array_ones = da.ones((10, 10), chunks=(10, 10))

    # Define the coordinates for rows and columns
    rows = da.arange(10, chunks=(10,))
    columns = da.arange(10, chunks=(10,))

    # Create a DataArray with coordinates for "rows" and "columns"
    data_array = xarray.DataArray(array_ones, coords={"rows": rows, "columns": columns}, dims=["rows", "columns"])
    data_array.name = ""
    data_array.attrs["scale_factor"] = 0.1

    # Define the new coordinate array
    long_vals = da.linspace(-180000000, 180000000, 10, chunks=(10,))
    longitude_2d = da.meshgrid(rows, long_vals)[1]  # the input coordinate data

    # Create a masked array for longitude (meta)
    longitude_meta = np.ma.masked_array(longitude_2d, mask=False)

    # the "scale_factor" for coordinates
    coords_scale_factor = 1e-06
    coords_add_offset = 2.0

    # Add "longitude" coordinate to the DataArray
    data_array = data_array.assign_coords(longitude=(("rows", "columns"), longitude_2d))
    data_array.coords["longitude"].attrs = {
        "fill_value": -2147483648,
        "scale_factor": coords_scale_factor,
        "add_offset": coords_add_offset,
        "valid_max": 180000000,
        "valid_min": -180000000,
        "meta": longitude_meta,
    }

    # Create the EOVariable
    eov_test = EOVariable(
        "eov_test_name",
        data=data_array,
        attrs={"valid_min": 0.0, "valid_max": 10.0, "scale_factor": 0.1},
    )

    # Check before the call of EOVariable scale method
    # ------------------------------------------------
    # Check that coordinate "longitude" has attribute "scale_factor" equal to coords_scale_factor
    # and attribute "add_offset" equal to coords_add_offset
    assert hasattr(eov_test.coords["longitude"], "scale_factor")
    assert eov_test.coords["longitude"].attrs["scale_factor"] == coords_scale_factor
    assert hasattr(eov_test.coords["longitude"], "add_offset")
    assert eov_test.coords["longitude"].attrs["add_offset"] == coords_add_offset
    # Check data in "longitude" coordinate is as longitude_2d
    assert (longitude_2d.compute() == eov_test.coords["longitude"].compute()).all()
    # Check EOVariable is marked as scaled
    assert hasattr(eov_test.data, "scale_factor")

    # Call the EOVariable scale method with scale_apply=True
    # --------------------------------
    eov_test.scale(scale_apply=True)

    # Check after the call of EOVariable scale method
    # ------------------------------------
    # The EOVariable is marked as scaled; scale_factor attribute was removed from data.attrs
    assert not hasattr(eov_test.data, "scale_factor")

    # Check coordinates scale_factor and add_offset
    assert hasattr(eov_test.coords["longitude"], "scale_factor")
    assert eov_test.coords["longitude"].attrs["scale_factor"] == coords_scale_factor
    assert hasattr(eov_test.coords["longitude"], "add_offset")
    assert eov_test.coords["longitude"].attrs["add_offset"] == coords_add_offset
    # Coordinates are scaled: output value = scale_factor * input value + coords_add_offset
    longitude_2d = longitude_2d * coords_scale_factor + coords_add_offset
    assert (longitude_2d.compute() == eov_test.coords["longitude"].compute()).all()


@pytest.mark.unit
@pytest.mark.parametrize(
    ("scale_apply"),
    [
        (True,),
        (False,),
    ],
)
def test_scale_coordinates_scale_apply_to_scaled(scale_apply):
    """
    Check that when EOVariable was previously scaled,
    the 'scale' method call with scale_apply=True/False,
    will not scale the coordinates (no scaling, already scaled).

    """
    # Build the EOVariable
    # Create a 10x10 Dask array filled with ones
    array_ones = da.ones((10, 10), chunks=(10, 10))

    # Define the coordinates for rows and columns
    rows = da.arange(10, chunks=(10,))
    columns = da.arange(10, chunks=(10,))

    # Create a DataArray with coordinates for "rows" and "columns"
    data_array = xarray.DataArray(array_ones, coords={"rows": rows, "columns": columns}, dims=["rows", "columns"])
    data_array.name = ""
    # data_array.attrs has no "scale_factor" - data is already scaled

    # Define the new coordinate array
    coords_scale_factor = 1e-06  # the "scale_factor" for coordinates
    long_vals = da.linspace(-180000000, 180000000, 10, chunks=(10,))
    longitude_2d = da.meshgrid(rows, long_vals)[1] * coords_scale_factor  # the input coordinate data

    # Create a masked array for longitude (meta)
    longitude_meta = np.ma.masked_array(longitude_2d, mask=False)

    # Add "longitude" coordinate to the DataArray
    data_array = data_array.assign_coords(longitude=(("rows", "columns"), longitude_2d))
    data_array.coords["longitude"].attrs = {
        "fill_value": -2147483648,
        "scale_factor": coords_scale_factor,
        "valid_max": 180000000,
        "valid_min": -180000000,
        "meta": longitude_meta,
    }

    # Create the EOVariable
    eov_test = EOVariable(
        "eov_test_name",
        data=data_array,
        attrs={"valid_min": 0.0, "valid_max": 10.0, "scale_factor": 0.1},
    )

    # Check before the call of EOVariable scale method
    # ------------------------------------------------
    # Check that coordinate "longitude" has attribute "scale_factor" equal to coords_scale_factor
    assert hasattr(eov_test.coords["longitude"], "scale_factor")
    assert eov_test.coords["longitude"].attrs["scale_factor"] == coords_scale_factor
    # Check data in "longitude" coordinate is as longitude_2d
    assert (longitude_2d.compute() == eov_test.coords["longitude"].compute()).all()
    # Check EOVariable is marked as scaled
    assert not hasattr(eov_test.data, "scale_factor")

    # Call the EOVariable scale method with scale_apply=True / False
    # --------------------------------
    eov_test.scale(scale_apply=scale_apply)

    # Check after the call of EOVariable scale method
    # ------------------------------------
    # The EOVariable remains marked as not scaled
    assert not hasattr(eov_test.data, "scale_factor")
    assert eov_test.attrs[EOV_IS_SCALED] is True

    # Check coordinates scale_factor
    assert hasattr(eov_test.coords["longitude"], "scale_factor")
    assert eov_test.coords["longitude"].attrs[EOV_IS_SCALED] is True
    assert eov_test.coords["longitude"].attrs["scale_factor"] == coords_scale_factor
    # Coordinates are scaled: output value = input value
    assert (longitude_2d.compute() != eov_test.coords["longitude"].compute()).all()


@pytest.mark.unit
def test_scale_coordinates_no_scale_apply_to_unscaled():
    """
    Check that when EOVariable was not previously scaled,
    the 'scale' method call with scale_apply=False,
    will not scale the coordinates.

    """

    # Build the EOVariable
    # Create a 10x10 Dask array filled with ones
    array_ones = da.ones((10, 10), chunks=(10, 10))

    # Define the coordinates for rows and columns
    rows = da.arange(10, chunks=(10,))
    columns = da.arange(10, chunks=(10,))

    # Create a DataArray with coordinates for "rows" and "columns"
    data_array = xarray.DataArray(array_ones, coords={"rows": rows, "columns": columns}, dims=["rows", "columns"])
    data_array.name = ""
    data_array.attrs["scale_factor"] = 0.1

    # Define the new coordinate array
    long_vals = da.linspace(-180000000, 180000000, 10, chunks=(10,))
    longitude_2d = da.meshgrid(rows, long_vals)[1]  # the input coordinate data

    # Create a masked array for longitude (meta)
    longitude_meta = np.ma.masked_array(longitude_2d, mask=False)

    # the "scale_factor" for coordinates
    coords_scale_factor = 1e-06
    coords_add_offset = 2.0

    # Add "longitude" coordinate to the DataArray
    data_array = data_array.assign_coords(longitude=(("rows", "columns"), longitude_2d))
    data_array.coords["longitude"].attrs = {
        "fill_value": -2147483648,
        "scale_factor": coords_scale_factor,
        "add_offset": coords_add_offset,
        "valid_max": 180000000,
        "valid_min": -180000000,
        "meta": longitude_meta,
    }

    # Create the EOVariable
    eov_test = EOVariable(
        "eov_test_name",
        data=data_array,
        attrs={"valid_min": 0.0, "valid_max": 10.0, "scale_factor": 0.1},
    )

    # Check before the call of EOVariable scale method
    # ------------------------------------------------
    # Check that coordinate "longitude" has attribute "scale_factor" equal to coords_scale_factor
    # and attribute "add_offset" equal to coords_add_offset
    assert hasattr(eov_test.coords["longitude"], "scale_factor")
    assert eov_test.coords["longitude"].attrs["scale_factor"] == coords_scale_factor
    assert hasattr(eov_test.coords["longitude"], "add_offset")
    assert eov_test.coords["longitude"].attrs["add_offset"] == coords_add_offset
    # Check data in "longitude" coordinate is as longitude_2d
    assert (longitude_2d.compute() == eov_test.coords["longitude"].compute()).all()
    # Check EOVariable is marked as scaled
    assert hasattr(eov_test.data, "scale_factor")

    # Call the EOVariable scale method with scale_apply=False
    # --------------------------------
    eov_test.scale(scale_apply=False)

    # Check after the call of EOVariable scale method
    # ------------------------------------
    # The EOVariable is marked as not scaled; scale_factor attribute is present in data.attrs
    assert hasattr(eov_test.data, "scale_factor")

    # Check coordinates scale_factor and add_offset
    assert hasattr(eov_test.coords["longitude"], "scale_factor")
    assert eov_test.coords["longitude"].attrs["scale_factor"] == coords_scale_factor
    assert hasattr(eov_test.coords["longitude"], "add_offset")
    assert eov_test.coords["longitude"].attrs["add_offset"] == coords_add_offset
    # Coordinates are not scaled: output value = input value
    assert (longitude_2d.compute() == eov_test.coords["longitude"].compute()).all()


@pytest.mark.unit
def test_scale_coordinates_unscale_apply_to_scaled():
    """
    Check that when EOVariable was previously scaled,
    the 'unscale' method call with scale_apply=True,
    will unscale the coordinates.

    """
    # Build the EOVariable
    # Create a 10x10 Dask array filled with ones
    array_ones = da.ones((10, 10), chunks=(10, 10))

    # Define the coordinates for rows and columns
    rows = da.arange(10, chunks=(10,))
    columns = da.arange(10, chunks=(10,))

    # Create a DataArray with coordinates for "rows" and "columns"
    data_array = xarray.DataArray(array_ones, coords={"rows": rows, "columns": columns}, dims=["rows", "columns"])
    data_array.name = ""
    # data_array.attrs has no "scale_factor" - data is already scaled

    # Define the new coordinate array
    coords_scale_factor = 1e-06  # the "scale_factor" for coordinates
    coords_add_offset = 2.0  # the "add_offset" for coordinates
    long_vals = da.linspace(-180000000, 180000000, 10, chunks=(10,))
    longitude_2d_unscaled = da.meshgrid(rows, long_vals)[1]
    # the input coordinate data
    longitude_2d_scaled = da.meshgrid(rows, long_vals)[1] * coords_scale_factor + coords_add_offset

    # Create a masked array for longitude (meta)
    longitude_meta = np.ma.masked_array(longitude_2d_scaled, mask=False)

    # Add "longitude" coordinate to the DataArray
    data_array = data_array.assign_coords(longitude=(("rows", "columns"), longitude_2d_scaled))
    data_array.coords["longitude"].attrs = {
        "fill_value": -2147483648,
        "scale_factor": coords_scale_factor,
        "add_offset": coords_add_offset,
        "valid_max": 180000000,
        "valid_min": -180000000,
        "meta": longitude_meta,
    }

    # Create the EOVariable
    eov_test = EOVariable(
        "eov_test_name",
        data=data_array,
        attrs={"valid_min": 0.0, "valid_max": 10.0, "scale_factor": 0.1, EOV_IS_SCALED: True},
    )

    # Check before the call of EOVariable scale method
    # ------------------------------------------------
    # Check that coordinate "longitude" has attribute "scale_factor" equal to coords_scale_factor
    assert hasattr(eov_test.coords["longitude"], "scale_factor")
    assert eov_test.coords["longitude"].attrs["scale_factor"] == coords_scale_factor
    # Check data in "longitude" coordinate is as longitude_2d
    assert (longitude_2d_scaled.compute() == eov_test.coords["longitude"].compute()).all()
    # Check EOVariable is marked as scaled
    assert not hasattr(eov_test.data, "scale_factor")

    # Call the EOVariable unscale method with scale_apply=True
    # --------------------------------
    eov_test.unscale(scale_apply=True)

    # Check after the call of EOVariable scale method
    # ------------------------------------
    # The EOVariable marked as not scaled
    assert hasattr(eov_test.data, "scale_factor")

    # Check coordinates scale_factor
    assert hasattr(eov_test.coords["longitude"], "scale_factor")
    assert eov_test.coords["longitude"].attrs["scale_factor"] == coords_scale_factor
    # Coordinates are unscaled: output value = unscaled input value
    assert (longitude_2d_unscaled.compute() == eov_test.coords["longitude"].compute()).all()


@pytest.mark.unit
def test_scale_coordinates_unscale_not_apply_to_scaled():
    """
    Check that when EOVariable was previously scaled,
    the 'unscale' method call with scale_apply=False,
    will not unscale the coordinates.

    """

    # Build the EOVariable
    # Create a 10x10 Dask array filled with ones
    array_ones = da.ones((10, 10), chunks=(10, 10))

    # Define the coordinates for rows and columns
    rows = da.arange(10, chunks=(10,))
    columns = da.arange(10, chunks=(10,))

    # Create a DataArray with coordinates for "rows" and "columns"
    data_array = xarray.DataArray(array_ones, coords={"rows": rows, "columns": columns}, dims=["rows", "columns"])
    data_array.name = ""
    # data_array.attrs has no "scale_factor" - data is already scaled

    # Define the new coordinate array
    coords_scale_factor = 1e-06  # the "scale_factor" for coordinates
    coords_add_offset = 2.0  # the "add_offset" for coordinates
    long_vals = da.linspace(-180000000, 180000000, 10, chunks=(10,))
    # the input coordinate data
    longitude_2d_scaled = da.meshgrid(rows, long_vals)[1] * coords_scale_factor + coords_add_offset

    # Create a masked array for longitude (meta)
    longitude_meta = np.ma.masked_array(longitude_2d_scaled, mask=False)

    # Add "longitude" coordinate to the DataArray
    data_array = data_array.assign_coords(longitude=(("rows", "columns"), longitude_2d_scaled))
    data_array.coords["longitude"].attrs = {
        "fill_value": -2147483648,
        "scale_factor": coords_scale_factor,
        "add_offset": coords_add_offset,
        "valid_max": 180000000,
        "valid_min": -180000000,
        "meta": longitude_meta,
    }

    # Create the EOVariable
    eov_test = EOVariable(
        "eov_test_name",
        data=data_array,
        attrs={"valid_min": 0.0, "valid_max": 10.0, "scale_factor": 0.1},
    )

    # Check before the call of EOVariable scale method
    # ------------------------------------------------
    # Check that coordinate "longitude" has attribute "scale_factor" equal to coords_scale_factor
    assert hasattr(eov_test.coords["longitude"], "scale_factor")
    assert eov_test.coords["longitude"].attrs["scale_factor"] == coords_scale_factor
    # Check data in "longitude" coordinate is as longitude_2d
    assert (longitude_2d_scaled.compute() == eov_test.coords["longitude"].compute()).all()
    # Check EOVariable is marked as scaled
    assert not hasattr(eov_test.data, "scale_factor")

    # Call the EOVariable unscale method with scale_apply=True
    # --------------------------------
    eov_test.unscale(scale_apply=False)

    # Check after the call of EOVariable scale method
    # ------------------------------------
    # The EOVariable marked as scaled
    assert not hasattr(eov_test.data, "scale_factor")

    # Check coordinates scale_factor
    assert hasattr(eov_test.coords["longitude"], "scale_factor")
    assert eov_test.coords["longitude"].attrs["scale_factor"] == coords_scale_factor
    # Coordinates remain scaled: output value = scaled input value
    assert (longitude_2d_scaled.compute() == eov_test.coords["longitude"].compute()).all()


@pytest.mark.unit
def test_scale_coordinates_mask_apply_to_unmasked():
    """
    Check that when an EOVariable was not previously masked,
    the 'mask' method call with mask_apply=True,
    will mask the coordinates as per coordinates attributes.

    """

    # Build the EOVariable
    # Create a 10x10 Dask array filled with ones
    array_ones = da.ones((10, 10), chunks=(10, 10))

    # Define the coordinates for rows and columns
    rows = da.arange(10, chunks=(10,))
    columns = da.arange(10, chunks=(10,))

    # Create a DataArray with coordinates for "rows" and "columns"
    data_array = xarray.DataArray(array_ones, coords={"rows": rows, "columns": columns}, dims=["rows", "columns"])
    data_array.name = ""
    data_array.attrs["fill_value"] = 65535

    # Define the new coordinate array
    long_vals = da.linspace(-180000001, 180000001, 10, chunks=(10,))
    longitude_2d = da.meshgrid(rows, long_vals)[1]  # the input coordinate data
    # first line in input data = -180000001
    # last line in input data = 180000001
    # Create a masked array for longitude (meta)
    longitude_meta = np.ma.masked_array(longitude_2d, mask=False)

    # Add "longitude" coordinate to the DataArray
    data_array = data_array.assign_coords(longitude=(("rows", "columns"), longitude_2d))
    data_array.coords["longitude"].attrs = {
        "fill_value": -2147483648,
        "scale_factor": 1e-06,
        "add_offset": 0.0,
        "valid_max": 180000000,
        "valid_min": -180000000,
        "meta": longitude_meta,
    }

    # Create the EOVariable
    eov_test = EOVariable(
        "eov_test_name",
        data=data_array,
        attrs={"fill_value": 65535, "valid_min": 0.0, "valid_max": 10.0, "scale_factor": 0.1},
    )

    # Check before the call of EOVariable mask method
    # ------------------------------------------------
    assert not da.isnan(eov_test.coords["longitude"].compute()[0]).data.all()
    assert not da.isnan(eov_test.coords["longitude"].compute()[9]).data.all()

    # Call the EOVariable scale method with mask_apply=True
    # --------------------------------
    eov_test.mask(mask_apply=True)

    # Check after the call of EOVariable mask method
    # first line and last line are outside of "valid_max": 180000000 and "valid_min": -180000000
    # therefore set to nan
    # ----------------------------------------------
    assert da.isnan(eov_test.coords["longitude"].compute()[0]).data.all()
    assert da.isnan(eov_test.coords["longitude"].compute()[9]).data.all()


@pytest.mark.unit
def test_eovariables_eq():
    """
    Check EOVariable equal.

    """

    # Build the EOVariable
    # Create a 10x10 Dask array filled with ones
    array_ones = da.ones((10, 10), chunks=(10, 10))

    # Define the coordinates for rows and columns
    rows = da.arange(10, chunks=(10,))
    columns = da.arange(10, chunks=(10,))

    # Create a DataArray with coordinates for "rows" and "columns"
    data_array = xarray.DataArray(array_ones, coords={"rows": rows, "columns": columns}, dims=["rows", "columns"])
    data_array.name = ""
    data_array.attrs["scale_factor"] = 0.1

    # Define the new coordinate array
    long_vals = da.linspace(-180000000, 180000000, 10, chunks=(10,))
    longitude_2d = da.meshgrid(rows, long_vals)[1]  # the input coordinate data

    # Create a masked array for longitude (meta)
    longitude_meta = np.ma.masked_array(longitude_2d, mask=False)

    # the "scale_factor" for coordinates
    coords_scale_factor = 1e-06
    coords_add_offset = 2.0

    # Add "longitude" coordinate to the DataArray
    data_array = data_array.assign_coords(longitude=(("rows", "columns"), longitude_2d))
    data_array.coords["longitude"].attrs = {
        "fill_value": -2147483648,
        "scale_factor": coords_scale_factor,
        "add_offset": coords_add_offset,
        "valid_max": 180000000,
        "valid_min": -180000000,
        "meta": longitude_meta,
    }

    # Create the EOVariable
    eov_test = EOVariable(
        "eov_test_name",
        data=data_array,
        attrs={"valid_min": 0.0, "valid_max": 10.0, "scale_factor": 0.1},
    )

    eov_test2 = EOVariable(
        "eov_test_name",
        data=data_array,
        attrs={"valid_min": 0.0, "valid_max": 10.0, "scale_factor": 0.1},
    )

    assert eov_test == eov_test2


@pytest.mark.unit
def test_eovariable_datasize():
    # Build the EOVariable
    # Create a 10x10 Dask array filled with ones
    array_ones = da.ones((10, 10), chunks=(10, 10))

    # Define the coordinates for rows and columns
    rows = da.arange(10, chunks=(10,))
    columns = da.arange(10, chunks=(10,))

    # Create a DataArray with coordinates for "rows" and "columns"
    data_array = xarray.DataArray(array_ones, coords={"rows": rows, "columns": columns}, dims=["rows", "columns"])
    data_array.name = ""
    data_array.attrs["scale_factor"] = 0.1

    # Define the new coordinate array
    long_vals = da.linspace(-180000000, 180000000, 10, chunks=(10,))
    longitude_2d = da.meshgrid(rows, long_vals)[1]  # the input coordinate data

    # Create a masked array for longitude (meta)
    longitude_meta = np.ma.masked_array(longitude_2d, mask=False)

    # the "scale_factor" for coordinates
    coords_scale_factor = 1e-06
    coords_add_offset = 2.0

    # Add "longitude" coordinate to the DataArray
    data_array = data_array.assign_coords(longitude=(("rows", "columns"), longitude_2d))
    data_array.coords["longitude"].attrs = {
        "fill_value": -2147483648,
        "scale_factor": coords_scale_factor,
        "add_offset": coords_add_offset,
        "valid_max": 180000000,
        "valid_min": -180000000,
        "meta": longitude_meta,
    }

    # Create the EOVariable
    eov_test = EOVariable(
        "eov_test_name",
        data=data_array,
        attrs={"valid_min": 0.0, "valid_max": 10.0, "scale_factor": 0.1},
    )

    assert eov_test.datasize == 220 * 8
