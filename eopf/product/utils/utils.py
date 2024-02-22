import collections
import datetime
from numbers import Number
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Dict,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    Union,
)

import dask.array as da
import numpy as np
import xarray

from eopf.common import date_utils
from eopf.product.eo_object import EOObject
from eopf.product.eo_variable import EOVariable

RESTRICTED_ATTRS = ["_ARRAY_DIMENSIONS"]

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.eo_group import EOGroup


def convert_to_native(obj: Any) -> Any:
    """Convert an object to native python data types if possible,
    otherwise return the the obj as it is

    Parameters
    ----------
    obj: Any
        an object

    Returns
    ----------
    Any
        either the obj converted to native Python data type,
        or the obj as received
    """
    # check dict
    if isinstance(obj, dict):
        res = {}
        for k, v in obj.items():
            res[k] = convert_to_native(v)
        return res

    # check if list or tuple or register_requested_parameter
    if isinstance(obj, (list, tuple, set)):
        return type(obj)(map(convert_to_native, obj))

    # check numpy
    if isinstance(obj, np.ndarray):
        return [convert_to_native(i) for i in obj.tolist()]

    # check numpy bool_
    if isinstance(obj, np.bool_):
        return bool(obj)

    # check np int
    if isinstance(obj, (*get_managed_numpy_dtype("int"), int)) and not isinstance(obj, bool):
        return int(obj)

    # check np float
    if isinstance(obj, (*get_managed_numpy_dtype("float"), float)):
        return float(obj)

    # check str or datetime-like string
    if isinstance(obj, str):
        return str(obj)

    # check datetime
    if isinstance(obj, datetime.datetime):
        return date_utils.convert_to_unix_time(obj)

    if isinstance(obj, bytes):
        return obj.decode()

    # if no conversion can be done
    return obj


def reverse_conv(data_type: Any, obj: Any) -> Any:
    """Converts the obj to the data_type

    Parameters
    ----------
    data_type: Any
        the data type to be converted to
    obj: Any
        an object

    Returns
    ----------
    Any
    """
    for dtype in get_managed_numpy_dtype():
        if np.dtype(data_type) == np.dtype(dtype):
            return dtype(obj)
    return obj


def decode_all_attrs(attrs_map: Mapping[str, Any]) -> dict[str, Any]:
    """For each attribute try to decode it if it is a json,
    otherwise return the attr as it is

    Parameters
    ----------
    attrs: Mapping[str, Any]
        mapping of attributes or a json dumps of an attribute

    Returns
    ----------
    dict[str, Any]
        the attributes
    """
    return {key: decode_attr(value) for key, value in attrs_map.items()}


def decode_attr(attr: Any) -> Any:
    """Try to decode an attribute as json if possible,
    otherwise return the attr as it is

    Parameters
    ----------
    attrs: Any
        an attribute or a json dump of an attribute

    Returns
    ----------
    Any
        the attribute
    """
    from json import JSONDecodeError, loads

    try:
        new_attrs = loads(attr)
    except (JSONDecodeError, TypeError):
        return attr
    return new_attrs


def encode_all_attrs(attrs_map: Mapping[str, Any], data_type: Any) -> dict[str, Any]:
    """Encode all attribute in json as needed,
    otherwise return the attr as it is

    Parameters
    ----------
    attrs: Any
        an attribute

    Returns
    ----------
    Any
        either the attributes as json or the attributes as received
    """
    conv_attr = dict()
    for attr, attr_value in attrs_map.items():
        attr_value = encode_attr(attr_value)
        if attr not in RESTRICTED_ATTRS:
            conv_attr[attr] = attr_value
    return conv_attr


def encode_attr(attr: Any) -> Any:
    """Encode an attribute as json if needed,
    otherwise return the attr as it is

    Parameters
    ----------
    attrs: Any
        an attribute

    Returns
    ----------
    Any
        either the attributes as json or the attributes as received
    """
    from json import dumps

    attr = convert_to_native(attr)
    if isinstance(attr, str) or isinstance(attr, Number):
        return attr
    if isinstance(attr, xarray.DataArray):
        return attr.to_numpy()
    return dumps(attr)


def get_managed_numpy_dtype(type_: Optional[str] = None) -> tuple[type, ...]:
    """Retrieve OS dependent dtype for numpy"""
    managed_type: dict[str, Sequence[str]] = {
        "uint": ("uint64", "uint32", "uint16", "uint8"),
    }
    managed_type["int"] = ("int64", "int32", "int16", "int8", *managed_type["uint"])
    managed_type["float"] = ("float64", "float32", "float16")
    if type_:
        types = managed_type.get(type_, tuple())
    else:
        types = [dtype for type_group in managed_type.values() for dtype in type_group]
    return tuple(getattr(np, attr) for attr in types if hasattr(np, attr))


def xarray_to_data_map_block(
    func: Callable[[Any], Any],
    data_array: xarray.DataArray,
    *args: Any,
    **kwargs: Any,
) -> da.Array:
    array = data_array.data
    if isinstance(array, da.Array):
        return da.map_blocks(func, array, *args, **kwargs)
    return func(array, *args, **kwargs)


def bbox_block(
    x_block: np.ndarray[Any, np.dtype[Any]],
    y_block: np.ndarray[Any, np.dtype[Any]],
    block_id: tuple[int, int],
    chunksize: tuple[int, int],
    region: tuple[int, int, int, int],
    is_geographic: bool,
    max_index: int = 99999999,
    min_index: int = -1,
) -> np.ndarray[Any, np.dtype[Any]]:
    """
    Determines min and max of pixel coordinates in a block for the geo-region.

    Parameters
    ----------
    x_block:
        x coordinates 2-D ndarray
    y_block:
        y coordinates 2-D ndarray
    block_id:
        (block_row, block_col) block position, to calculate the pixel offset
    chunksize:
        (chunksize_y, chunksize_x) block nominal size, to calculate the pixel offset
    region:
        geo box as tuple lon,lat,width,height
    is_geographic:
        whether x and y are lon and lat

    Returns
    -------
    3-D array of shape (4,1,1) with min_x, min_y, max_x, max_y, to be put in a mosaic by map_blocks
    """
    x_pos = np.tile(
        np.arange(x_block.data.shape[1]) + block_id[-1] * chunksize[1],  # type: ignore
        (x_block.shape[0], 1),
    )
    y_pos = np.tile(
        (np.arange(y_block.data.shape[0]) + block_id[-2] * chunksize[0]).reshape(  # type: ignore
            (x_block.shape[0], 1),
        ),
        (1, x_block.shape[1]),
    )
    if is_geographic:
        inside = (
            ((x_block - region[0]) % 360.0 <= 180.0)
            & ((x_block - (region[0] + region[2])) % 360.0 > 180.0)
            & (y_block >= region[1])
            & (y_block < region[1] + region[3])
        )
    else:
        inside = (
            (x_block >= region[0])
            & (x_block < region[0] + region[2])
            & (y_block >= region[1])
            & (y_block < region[1] + region[3])
        )
    if np.any(inside):
        i_min = np.min(x_pos[inside])
        i_max = np.max(x_pos[inside])
        j_min = np.min(y_pos[inside])
        j_max = np.max(y_pos[inside])
    else:
        i_min = j_min = max_index
        i_max = j_max = min_index
    return np.array([i_min, j_min, i_max, j_max]).reshape((4, 1, 1))


def transformation_astype(eo_obj: EOObject, parameter: str) -> EOObject:
    """Apply a specific dtype to a scaled variable

    Parameters
    ----------
    eo_obj: EOObject

    parameter: str
        A string representation of numpy dtype
    """
    from eopf.product import EOVariable

    try:
        scale_dtype = np.dtype(parameter)
    except KeyError:
        KeyError("Unknown dtype")

    if isinstance(eo_obj, EOVariable):
        eov = EOVariable(
            name=eo_obj.name,
            data=eo_obj.data.astype(scale_dtype),
            attrs=eo_obj.attrs,
            dims=eo_obj.dims,
            parent=eo_obj.parent,
        )
        return eov
    else:
        return eo_obj


def transformation_expand_dims(eo_obj: EOObject, parameter: Dict[str, Any]) -> EOObject:
    """Expand dims of EOVariables data

    Parameters
    ----------
    eo_obj: EOObject

    parameter: Union[int, Tuple[int]]
        A list or tuple of data dimensions
    """
    if not isinstance(eo_obj, EOVariable):
        raise TypeError("Only eovariable accepted")
    if "axis" not in parameter or "dimensions" not in parameter:
        raise KeyError("Missing parameters")
    eov = EOVariable(
        name=eo_obj.name,
        data=da.expand_dims(eo_obj.data, axis=tuple(parameter["axis"])),
        attrs=eo_obj.attrs,
        dims=parameter["dimensions"],
        parent=eo_obj.parent,
    )
    return eov


def transformation_squeeze(eo_obj: EOObject, parameter: Dict[str, Any]) -> EOObject:
    """Squeeze EOVariables data such that dims of value 1 are removed

    Parameters
    ----------
    eo_obj: EOVariable

    parameter: Union[int, Tuple[int]]
        A list or tuple of data dimensions
    """
    if not isinstance(eo_obj, EOVariable):
        raise TypeError("Only eovariable accepted")
    if "axis" not in parameter or "dimensions" not in parameter:
        raise KeyError("Missing parameters")
    if "mask_apply" in eo_obj.kwargs and "scale_apply" in eo_obj.kwargs:
        eov = EOVariable(
            name=eo_obj.name,
            data=da.squeeze(eo_obj.data, axis=tuple(parameter["axis"])),
            attrs=eo_obj.attrs,
            dims=parameter["dimensions"],
            parent=eo_obj.parent,
            mask_apply=eo_obj.kwargs["mask_apply"],
            scale_apply=eo_obj.kwargs["scale_apply"],
        )
    else:
        eov = EOVariable(
            name=eo_obj.name,
            data=da.squeeze(eo_obj.data, axis=tuple(parameter["axis"])),
            attrs=eo_obj.attrs,
            dims=parameter["dimensions"],
            parent=eo_obj.parent,
        )
    return eov


def transformation_transpose(eo_obj: EOObject, parameter: Union[List[int], Tuple[int]]) -> EOObject:
    """Transpose EOVariables data such that raster dims are the last one in the list of dims

    Parameters
    ----------
    eo_obj: EOObject

    parameter: Union[List[int], Tuple[int]]
        A list or tuple of data dimensions
    """
    if not isinstance(eo_obj, EOVariable):
        raise TypeError("Only eovariable accepted")
    if "mask_apply" in eo_obj.kwargs and "scale_apply" in eo_obj.kwargs:
        eov = EOVariable(
            name=eo_obj.name,
            data=da.transpose(eo_obj.data, axes=parameter),
            dims=eo_obj.dims,
            attrs=eo_obj.attrs,
            parent=eo_obj.parent,
            mask_apply=eo_obj.kwargs["mask_apply"],
            scale_apply=eo_obj.kwargs["scale_apply"],
        )
    else:
        eov = EOVariable(
            name=eo_obj.name,
            data=da.transpose(eo_obj.data, axes=parameter),
            dims=eo_obj.dims,
            attrs=eo_obj.attrs,
            parent=eo_obj.parent,
        )
    return eov


def transformation_dimensions(eo_obj: EOObject, parameter: Any) -> EOObject:
    """Replace the object dimension with the list of dimensions parameter"""
    eo_obj.assign_dims(parameter)
    return eo_obj


def transformation_attributes(eo_obj: EOObject, parameter: Any) -> EOObject:
    """Update the object attributes with the dictionary of attribute parameter"""
    eo_obj.update_attrs(parameter)
    return eo_obj


def transformation_sub_array(eo_obj: EOObject, parameter: Any) -> EOObject:
    """Index the array according to the parameter. If the parameter is a single index, the dimension is removed."""
    if not isinstance(eo_obj, EOVariable):
        raise TypeError("Only eovariable accepted")
    return eo_obj.isel(parameter)


def _block_pack_bit(array: np.ndarray[Any, Any], *args: Any, **kwargs: Any) -> np.ndarray[Any, Any]:
    result = np.packbits(array, *args, **kwargs)
    return result.squeeze(axis=kwargs["axis"])


def transformation_pack_bits(eo_obj: EOObject, parameter: Any) -> EOObject:
    """Pack bit the parameter dimension of eo_obj."""

    if not isinstance(eo_obj, EOVariable):
        raise TypeError("Only eovariable accepted")
    attrs = eo_obj.attrs
    dims = list(eo_obj.dims)
    if isinstance(parameter, str):
        dim_key = parameter
        dim_index = dims.index(parameter)
    else:
        dim_key = dims[parameter]
        dim_index = parameter

    kwargs = {"axis": dim_index, "drop_axis": dim_index, "bitorder": "little"}
    # drop_axis is used by dask to estimate the new shape.
    # axis and bitorder are packbits parameters.
    data = xarray_to_data_map_block(_block_pack_bit, eo_obj._data, **kwargs)
    dims.remove(dim_key)
    return EOVariable(data=data, dims=tuple(dims), attrs=attrs)


def copy_variable(source: EOVariable, target: "EOGroup", name: Optional[str] = None) -> EOVariable:
    """
    Copies a variable into a group of a different product without duplicating data or attributes.

    Parameters
    ----------
    source: EOVariable
        the variable to copy, part of a source EOProduct
    target: EOGroup
        the group to place the new EOVariable into, part of a target EOProduct
    Returns
    -------
    EOVariable
        the variable of the target product just added
    """

    return target.add_variable(
        name or source.name,
        EOVariable(name or source.name, source.data, attrs=source.attrs, dims=source.dims),  # avoids data dupli.
        new_eo=False,
    )


def copy_group(source: "EOGroup", target: "EOGroup", name: Optional[str] = None) -> "EOGroup":
    """
    Copies a group into a different product, without duplicating the data or attributes.

    Parameters
    ----------
    source: EOGroup
        the group to copy, part of a source EOProduct
    target: EOGroup
        the product or group to place the new EOGroup into, part of a target EOProduct
    name: str
        optional name of the target group, overwrites source.name as group name for target if provided
    Returns
    -------
    EOGroup
        the group of the target product just added
    """

    group = target.add_group(name or source.name, copy_attrs(source.attrs), source.dims)
    for n, g in source.groups:
        copy_group(g, group, n)
    for n, v in source.variables:
        copy_variable(v, group, n)
    return group


def copy_attrs(source: Any) -> Any:
    """
    Deep-copies an attribute tree (but not the leaves) and returns the copy.

    Parameters
    ----------
    source: Any
        either a dict or a list or a leaf of the attribute tree
    Returns
    -------
    Any
        a copy of the dict or just a reference to the value.
    """
    if isinstance(source, collections.abc.Mapping):
        target = dict()
        for k in source:
            target[k] = copy_attrs(source[k])
        return target
    elif isinstance(source, list):
        return [copy_attrs(i) for i in source]
    else:
        return source
