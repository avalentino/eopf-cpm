import collections
from typing import Any, Dict, Hashable, List, Optional, Tuple, Union

import numpy as np
from dask import array as da

from eopf import EOGroup, EOVariable
from eopf.product.eo_object import EOObject
from eopf.product.utils.utils import xarray_to_data_map_block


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
        raise KeyError("Unknown dtype")

    if eo_obj.parent is not None and not isinstance(eo_obj.parent, EOGroup):
        raise TypeError("Only eogroup accepted as parent")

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
    if eo_obj.parent is not None and not isinstance(eo_obj.parent, EOGroup):
        raise TypeError("Only eogroup accepted as parent")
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
    if eo_obj.parent is not None and not isinstance(eo_obj.parent, EOGroup):
        raise TypeError("Only eogroup accepted as parent")

    eov = EOVariable(
        name=eo_obj.name,
        data=da.squeeze(eo_obj.data, axis=tuple(parameter["axis"])),
        attrs=eo_obj.attrs,
        dims=parameter["dimensions"],
        parent=eo_obj.parent,
        **eo_obj._kwargs,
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
    if eo_obj.parent is not None and not isinstance(eo_obj.parent, EOGroup):
        raise TypeError("Only eogroup accepted as parent")

    eov = EOVariable(
        name=eo_obj.name,
        data=da.transpose(eo_obj.data, axes=parameter),
        dims=eo_obj.dims,
        attrs=eo_obj.attrs,
        parent=eo_obj.parent,
        **eo_obj._kwargs,
    )
    return eov


def transformation_dimensions(eo_obj: EOObject, parameter: Any) -> EOObject:
    """Replace the object dimension with the list of dimensions parameter"""
    if isinstance(parameter, str):
        parameter = parameter.split(" ")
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


def transformation_rechunk(eo_obj: EOObject, parameter: dict[str, Any]) -> "EOObject":
    """Pack bit the parameter dimension of eo_obj."""

    if not isinstance(eo_obj, EOVariable):
        return eo_obj

    chunk_size_by_dim: dict[Hashable, int] = dict()
    for dim, size in eo_obj.sizes.items():
        if dim in parameter:
            chunk_size_by_dim[dim] = parameter[str(dim)]

    return eo_obj.chunk(chunk_size_by_dim)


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
    var_copy = EOVariable(name or source.name, source.data, attrs=source.attrs, dims=source.dims)  # avoids data dupli.
    target[name or source.name] = var_copy

    return var_copy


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
    group_copy = EOGroup(name or source.name, attrs=copy_attrs(source.attrs), dims=source.dims)
    target[name or source.name] = group_copy
    for n, g in source.groups:
        copy_group(g, group_copy, n)
    for n, v in source.variables:
        copy_variable(v, group_copy, n)
    return group_copy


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
