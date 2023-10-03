import numpy
import dask.array as da
from typing import Any, Mapping, Optional, Callable

import fsspec
import numpy as np
import pytest
from eopf.product.eo_variable import EOVariable
from numpy import uint16

from eopf.product.utils import (
    convert_to_native,
    reverse_conv,
    decode_all_attrs,
    decode_attr,
    encode_all_attrs,
    encode_attr,
    transformation_expand_dims,
    transformation_squeeze,
    transformation_transpose,
    transformation_attributes,
    transformation_dimensions,
    transformation_sub_array,
    transformation_pack_bits,
)


@pytest.mark.unit
@pytest.mark.parametrize(
    "obj, result",
    [([0, 1, 2], [0, 1, 2]), ((1, 2, 3), (1, 2, 3))],
)
def test_convert_to_native(obj, result):
    assert convert_to_native(obj) == result


@pytest.mark.unit
@pytest.mark.parametrize(
    "data_type, obj, result",
    [
        (uint16, 0, 0),
    ],
)
def test_reverse_conv(data_type: Any, obj: Any, result):
    assert reverse_conv(data_type, obj) == result


@pytest.mark.unit
@pytest.mark.parametrize(
    "attrs_map, result",
    [
        ({"truc": "machin"}, {"truc": "machin"}),
    ],
)
def test_decode_all_attrs(attrs_map: Mapping[str, Any], result):
    assert decode_all_attrs(attrs_map) == result


@pytest.mark.unit
@pytest.mark.parametrize(
    "attr, result",
    [
        ("machin", "machin"),
    ],
)
def test_decode_attr(attr: Any, result) -> Any:
    assert decode_attr(attr) == result


@pytest.mark.unit
@pytest.mark.parametrize(
    "attrs_map, data_type, result",
    [
        ({"truc": "machin"}, None, {"truc": "machin"}),
    ],
)
def test_encode_all_attrs(attrs_map: Mapping[str, Any], data_type: Any, result):
    assert encode_all_attrs(attrs_map, data_type) == result


@pytest.mark.unit
@pytest.mark.parametrize(
    "attr, result",
    [
        ("machin", "machin"),
    ],
)
def test_encode_attr(attr: Any, result) -> Any:
    assert encode_attr(attr) == result


@pytest.mark.unit
def test_xarray_to_data_map_block():
    # TODO
    pass


@pytest.mark.unit
def test_bbox_block():
    # TODO
    pass


@pytest.mark.unit
@pytest.mark.parametrize(
    "var, axis, dimensions",
    [
        (EOVariable("test", data=da.from_array(np.zeros((5, 5)))), [0], ("x", "y", "z")),
    ],
)
def test_transformation_expand_dims(var, axis, dimensions):
    transformed = transformation_expand_dims(var, {"axis": axis, "dimensions": dimensions})
    assert transformed.dims == dimensions
    assert len(transformed.data.shape) == len(var.data.shape) + 1


@pytest.mark.unit
@pytest.mark.parametrize(
    "var, axis, dimensions",
    [
        (EOVariable("test", data=da.from_array(np.zeros((5, 1)))), [1], ("x",)),
    ],
)
def test_transformation_squeeze(var, axis, dimensions):
    transformed = transformation_squeeze(var, {"axis": axis, "dimensions": dimensions})
    assert transformed.dims == dimensions
    assert len(transformed.data.shape) == len(var.data.shape) - 1


@pytest.mark.unit
@pytest.mark.parametrize(
    "var, axis, new_shape",
    [
        (EOVariable("test", data=da.from_array(np.zeros((1, 5)))), None, (5, 1)),
    ],
)
def test_transformation_transpose(var, axis, new_shape):
    transformed = transformation_transpose(var, axis)
    assert transformed.shape == new_shape


@pytest.mark.unit
@pytest.mark.parametrize(
    "var, dimensions",
    [
        (EOVariable("test", data=da.from_array(np.zeros((5, 5)))), ("x", "y")),
    ],
)
def test_transformation_dimensions(var, dimensions):
    transformed = transformation_dimensions(var, dimensions)
    assert transformed.dims == dimensions


@pytest.mark.unit
@pytest.mark.parametrize(
    "var, attrs",
    [
        (EOVariable("test", data=da.from_array(np.zeros((5, 5)))), {"machin": "truc"}),
    ],
)
def test_transformation_attributes(var, attrs):
    transformed = transformation_attributes(var, attrs)
    for key, values in attrs.items():
        assert transformed.attrs[key] == values


@pytest.mark.unit
@pytest.mark.parametrize(
    "var, selector, result",
    [
        (EOVariable("test", data=da.from_array(np.zeros((5, 5)))), {"dim_0": 0}, ("dim_1",)),
    ],
)
def test_transformation_sub_array(var, selector, result):
    transformed = transformation_sub_array(var, selector)
    assert transformed.dims == result


@pytest.mark.unit
@pytest.mark.parametrize(
    "var, axis",
    [
        (EOVariable("test", data=da.from_array(np.zeros((5, 5), dtype=bool))), "dim_1"),
    ],
)
def test_transformation_pack_bits(var, axis):
    print(var.dims)
    transformed = transformation_pack_bits(var, axis)
    assert len(transformed.data.shape) == len(var.data.shape) - 1
