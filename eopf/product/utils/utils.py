import datetime
import re
from numbers import Number
from typing import TYPE_CHECKING, Any, Callable, Mapping, Optional, Sequence

import dask.array as da
import fsspec
import numpy as np
import xarray

from eopf.common import date_utils

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.eo_variable import EOVariable


def conv(obj: Any) -> Any:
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
        return {k: conv(v) for k, v in obj.items()}

    # check if list or tuple or set
    if isinstance(obj, (list, tuple, set)):
        return type(obj)(map(conv, obj))

    # check numpy
    if isinstance(obj, np.ndarray):
        return [conv(i) for i in obj.tolist()]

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
    from eopf.product.utils import EOVarScaleMaskConfig

    for attr, attr_value in attrs_map.items():
        if attr not in EOVarScaleMaskConfig.restricted_attributes():
            attr_value = encode_attr(attr_value)
        elif attr == EOVarScaleMaskConfig.FILL_ATTR and type(attr_value) is not data_type:
            attr_value = reverse_conv(data_type, attr_value)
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

    attr = conv(attr)
    if isinstance(attr, str) or isinstance(attr, Number):
        return attr
    if isinstance(attr, xarray.DataArray):
        return attr.to_numpy()
    return dumps(attr)


def fs_match_path(pattern: str, filesystem: fsspec.FSMap) -> str:
    """Find and return the first occurrence of a path matching
    a given pattern.

    If there is no match, pattern is return as it is.

    Parameters
    ----------
    pattern: str
        regex pattern to match
    filesystem    filesystem representation

    Returns
    -------
    str
        matching path if find, else `pattern`
    """
    filepath_regex = re.compile(pattern)
    for file_path in filesystem:
        if filepath_regex.fullmatch(file_path):
            return file_path
    return pattern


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


def nested_apply(nested_dict: Any, func: Callable[[Any], Any]) -> Any:
    """Apply a function to each element of nested_dict and return resulting dictionary."""
    if isinstance(nested_dict, Mapping):
        return {k: nested_apply(v, func) for k, v in nested_dict.items()}
    else:
        return func(nested_dict)


def regex_path_append(path1: Optional[str], path2: Optional[str]) -> Optional[str]:
    """Append two (valid) regex path.
    Can use os/eo path append as regex path syntax is different.
    """
    if path1 is not None:
        path1 = path1.removesuffix("/")
    if path2 is None:
        return path1
    path2 = path2.removeprefix("/")
    if path1 is None:
        return path2
    return f"{path1}/{path2}"


def xarray_to_data_map_block(
    func: Callable[[Any], Any], data_array: xarray.DataArray, *args: Any, **kwargs: Any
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
    3-D array of shape (4,1,1) with min_x, min_y, max_x, max_y, to be mosaicked by map_blocks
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


def dtype_convert(value: "EOVariable") -> "EOVariable":
    """
    NetCDF4 does not support many data types, this conversions have to be carried to supported data types

    Parameters
    ----------
    value: EOVariable

    Returns
    ---------
    EOVariable
    """
    from eopf.product import EOVariable

    # convert bool to uint8
    if value.dtype == np.dtype("bool"):
        return value.astype(np.uint8)
    # convert datetime to unix time float 32
    elif value.dtype == np.dtype("datetime64[us]"):
        return value.astype("datetime64[s]").astype(np.uint32)
    # convert complex numbers to real and imaginary parts
    elif value.dtype == np.dtype("complex64"):
        data_computed = value.data.compute()
        data = np.array([np.real(data_computed.data), np.imag(data_computed.data)])
        if hasattr(data_computed, "mask"):
            mask = np.resize(data_computed.mask, data.shape)
        else:
            mask = None
        attrs = value.attrs
        attrs["_ARRAY_DIMENSIONS"] += ("real_imag",)
        val = EOVariable(data=np.ma.masked_array(data=data, mask=mask), attrs=attrs)
        return val
    else:
        return value
