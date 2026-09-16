#
# Copyright 2026 CS - SOPRA STERIA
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
"""
dtree_transformers_utils.py

transformers utility functions

"""

import logging
from collections.abc import Callable, Hashable, Mapping
from copy import copy, deepcopy
from re import match
from typing import Any, cast
from warnings import warn

import lxml
import numpy as np
from lxml import etree
from xarray import DataArray, Dataset
from xarray.core.types import ErrorOptionsWithWarn

from eopf.common.constants import (
    ADD_OFFSET,
    DTYPE,
    FILL_VALUE,
    SCALE_FACTOR,
    TARGET_DTYPE,
    VALID_MAX,
    VALID_MIN,
    XARRAY_FILL_VALUE,
)
from eopf.common.type_utils import dask_array_module, require_dask


def _dask_dataframe_module(feature: str) -> Any:
    require_dask(feature)
    # Dask is an optional dependency, should not ask it everytime
    import dask.dataframe as dd

    return dd


# ---------------------------------------------------------------------------
# Type change
# ---------------------------------------------------------------------------
long_time_units_to_iso_units = {
    "hours": "h",
    "minutes": "m",
    "seconds": "s",
    "miliseconds": "ms",
    "microseconds": "us",
    "nanoseconds": "ns",
}


def transformation_astype_datetime64(da_in: DataArray | Dataset, parameter: str) -> DataArray | Dataset:
    LOGGER = logging.getLogger("eopf.product.utils")

    if not isinstance(da_in, DataArray):
        return da_in

    if len(da_in.data) == 0:
        # when there is no data, there is no point in appyling astype
        return da_in

    if isinstance(da_in.data[0], np.datetime64):
        # in some cases, the data might have been already converted to datetime64 by the reader
        return da_in

    if "units" not in da_in.attrs:
        msg = f"Can not convert to datetime {parameter} type, as units attrs is missing"
        LOGGER.warning(msg)
        return da_in

    eo_obj_units = da_in.attrs["units"]
    unit_time_reference_match = match("([a-z]+) since (.+)", eo_obj_units)

    if unit_time_reference_match is None:
        msg = f"Time units attr value: {eo_obj_units} is wrongly formatted"
        LOGGER.warning(msg)
        return da_in

    long_units = unit_time_reference_match[1]
    if long_units in long_time_units_to_iso_units:
        units = long_time_units_to_iso_units[long_units]
    else:
        msg = f"Non-standard time unit {long_units}, h/m/s/ms/us/ns supported"
        LOGGER.warning(msg)
        return da_in

    try:
        # interpret the time reference as nanoseconds
        # xarray by default converts to times to nanosecods, see issue below
        # https://github.com/pydata/xarray/issues/4427, 15.02.25

        if unit_time_reference_match[2].endswith("Z"):
            # datetime64 does not support timezones, hence we remove the UTC marker
            # in any case all times should be UTC
            reference_time = np.datetime64(unit_time_reference_match[2][:-1], "ns")
        else:
            reference_time = np.datetime64(unit_time_reference_match[2], "ns")
    except Exception as err:
        msg = f"Time reference: {unit_time_reference_match[2]} can not be interpreted as datetime64 due to {err}"
        LOGGER.warning(msg)
        return da_in

    # intepret eo_obj data as timedelta with respective units
    time_deltas = da_in.data.astype(f"<m8[{units}]")

    compiled_datetimes = time_deltas + reference_time
    # xarray does not like to pass units of datetime as attribute, see section CF time encoding from
    # https://docs.xarray.dev/en/stable/internals/time-coding.html, 15.02.25
    new_attrs = deepcopy(da_in.attrs)
    new_attrs.pop("units", None)

    # create
    return DataArray(
        data=compiled_datetimes,
        dims=da_in.dims,
        attrs=new_attrs,
        name=da_in.name,
    )


def transformation_astype(da_in: DataArray | Dataset, parameter: str) -> DataArray | Dataset:
    """Apply a specific dtype to a variable.

    Parameters
    ----------
    da_in: DataArray | Dataset
        Input object.

    parameter: str
        A string representation of numpy dtype.
    """
    if not isinstance(da_in, DataArray):
        return da_in

    try:
        target_dtype = np.dtype(parameter)
    except KeyError as e:
        raise KeyError("Unknown dtype") from e

    if np.issubdtype(target_dtype, np.datetime64):
        # xarray by default converts times to nanoseconds, see:
        # https://github.com/pydata/xarray/issues/4427
        return transformation_astype_datetime64(da_in, parameter)

    new_attrs = {**da_in.attrs, DTYPE: parameter}

    return DataArray(
        data=da_in.data.astype(target_dtype),
        dims=da_in.dims,
        attrs=new_attrs,
        name=da_in.name,
    )


# ---------------------------------------------------------------------------
# dim expand / squeeze / transpose
# ---------------------------------------------------------------------------


def transformation_expand_dims(da_in: DataArray | Dataset, parameter: dict[str, Any]) -> DataArray:
    """Expand DataArray dimensions according to mapping parameters."""
    if not isinstance(da_in, DataArray):
        raise TypeError("Only DataArray accepted")

    if "axis" not in parameter or "dimensions" not in parameter:
        raise KeyError("Missing parameters")
    da = dask_array_module("expand dims transformation")
    data = da.expand_dims(da_in.data, axis=tuple(parameter["axis"]))
    return DataArray(data, dims=tuple(parameter["dimensions"]), attrs=da_in.attrs)


def transformation_squeeze(da_in: DataArray | Dataset, parameter: dict[str, Any]) -> DataArray:
    """Squeeze DataArray dimensions according to mapping parameters."""
    if not isinstance(da_in, DataArray):
        raise TypeError("Only DataArray accepted")
    if "axis" not in parameter or "dimensions" not in parameter:
        raise KeyError("Missing parameters")
    da = dask_array_module("squeeze transformation")
    data = da.squeeze(da_in.data, axis=tuple(parameter["axis"]))
    return DataArray(data, dims=tuple(parameter["dimensions"]), attrs=da_in.attrs)


def transformation_transpose(da_in: DataArray | Dataset, parameter: list[int] | tuple[int]) -> DataArray:
    """Transpose a DataArray using the provided axis order."""
    if not isinstance(da_in, DataArray):
        raise TypeError("Only DataArray accepted")
    da = dask_array_module("transpose transformation")
    data = da.transpose(da_in.data, axes=parameter)
    return DataArray(name=da_in.name, data=data, dims=da_in.dims, attrs=da_in.attrs)


def transformation_dopplerTime(da_in: DataArray | Dataset, parameter: list[int] | tuple[int]) -> DataArray:
    """Transpose EOVariables data such that raster dims are the last one in the list of dims

    Parameters
    ----------
    da_in: DataArray

    parameter: Union[List[int], Tuple[int]]
        A list or tuple of data dimensions
    """
    if not isinstance(da_in, DataArray):
        raise TypeError("Only DataArray accepted")
    dd = _dask_dataframe_module("doppler time transformation")
    da = dask_array_module("doppler time transformation")

    input_data = da_in.data
    if not isinstance(input_data, da.Array):
        input_data = da.from_array(input_data)

    if len(input_data.shape) == 4:
        input_data = input_data.transpose(0, 1, 3, 2)

    new_shape = input_data.shape[:-1]

    # Flatten all dates and convert to dask dataframe
    x = input_data.ravel().reshape(-1, 26)
    df = dd.from_array(x.astype(str))

    # Each row consists of 26 columns each with one character of the date => join these characters
    df = df.astype(str).map_partitions(lambda pdf: pdf.apply("".join, axis=1), meta=(None, str))
    df = df.map(lambda s: None if set(s) == {"-"} else s, meta=(None, str))
    df = dd.to_datetime(df, format="%Y-%m-%d %H:%M:%S.%f", errors="coerce")

    new_data = df.to_dask_array(lengths=True).reshape(new_shape)
    dims = da_in.dims[:-1]
    return DataArray(new_data, dims=dims, attrs=da_in.attrs)


def transformation_dimensions(da_in: DataArray | Dataset, parameter: Any) -> DataArray | Dataset:
    """
    Replace DataArray dimension names positionally, supporting duplicate input dims.

    Examples
    --------
    ("bands", "bands") -> ("bands", "bands2")
    ("y", "x") -> ("x", "y")
    """
    if not isinstance(da_in, DataArray):
        return da_in
    # allow "x y z" → ["x", "y", "z"]
    if isinstance(parameter, str):
        parameter = parameter.split()
    new_dims = tuple(parameter)
    old_dims = tuple(da_in.dims)

    if len(old_dims) != len(new_dims):
        raise ValueError(f"Cannot reassign dims: {old_dims} -> {new_dims}")

    if old_dims == new_dims:
        return da_in

    can_use_swap_dims = _can_swap_dims(da_in, new_dims, old_dims)

    if can_use_swap_dims:
        swap_map = {old_dim: new_dim for old_dim, new_dim in zip(old_dims, new_dims) if old_dim != new_dim}
        return da_in.swap_dims(swap_map)

    return DataArray(
        data=da_in.data,
        dims=new_dims,
        attrs=da_in.attrs,
        name=da_in.name,
    )


def _can_swap_dims(da_in: DataArray, new_dims: tuple[Any], old_dims: tuple[Hashable, ...]) -> bool:
    # swap_dims is only meaningful if source dims are unique
    # and targets are existing coordinate names
    can_use_swap_dims = (
        len(set(old_dims)) == len(old_dims)
        and len(set(new_dims)) == len(new_dims)
        and all((new_dim == old_dim) or (new_dim in da_in.coords) for old_dim, new_dim in zip(old_dims, new_dims))
    )
    return can_use_swap_dims


# ---------------------------------------------------------------------------
# attribute update + dtype cast
# ---------------------------------------------------------------------------


def transformation_attributes(
    da_in: DataArray | Dataset,
    parameter: dict[str, Any],
) -> DataArray | Dataset:
    """Update DataArray attributes and optionally cast its dtype."""
    if not isinstance(da_in, DataArray):
        return da_in
    attrs = dict(da_in.attrs)

    if "dimensions" in parameter:
        warn("Remove 'dimensions' from attributes mapping", DeprecationWarning)
        parameter = dict(parameter)
        parameter.pop("dimensions")

    attrs.update({k: v for k, v in parameter.items() if k not in {DTYPE}})
    # Xarray uses CF compliant attribute _FillValue while Zarr uses fill_value
    # to use the automatic masing abbilities of Xarray we force the addition of
    # _FillValue wherever fill_value is present, see EOPF CPM issue 1179
    if "fill_value" in parameter.keys():
        if parameter["fill_value"] == "NaN":
            # xarray is not able to interpret string NaN as not a number
            # hence we have to force it
            parameter["fill_value"] = np.nan
        attrs.update({"_FillValue": parameter["fill_value"]})
    out = da_in.assign_attrs(attrs)

    if DTYPE in parameter:
        return cast(DataArray, transformation_astype(out, parameter[DTYPE]))
    return out


# ---------------------------------------------------------------------------
# basic indexing
# ---------------------------------------------------------------------------


def transformation_sub_array(da_in: DataArray | Dataset, parameter: dict[str, Any]) -> DataArray:
    """Select a sub-array using xarray indexer parameters."""
    if not isinstance(da_in, DataArray):
        raise TypeError("Only DataArray accepted")
    indexers: Mapping[Any, Any] = parameter.pop("indexers", {})
    drop: bool = parameter.pop("drop", False)
    missing_dims: ErrorOptionsWithWarn = parameter.pop("missing_dims", "raise")
    return da_in.isel(indexers=indexers, drop=drop, missing_dims=missing_dims, **parameter)


# ---------------------------------------------------------------------------
# bit packing
# ---------------------------------------------------------------------------


def _block_pack_bit(array: np.ndarray[Any, Any], *args: Any, **kwargs: Any) -> np.ndarray[Any, Any]:
    result = np.packbits(array, *args, **kwargs)
    return result.squeeze(axis=kwargs["axis"])


def transformation_pack_bits(da_in: DataArray | Dataset, parameter: Any) -> DataArray:
    """Pack bit the parameter dimension of eo_obj."""
    if not isinstance(da_in, DataArray):
        raise TypeError("Only DataArray accepted")
    if isinstance(parameter, str):
        axis = da_in.get_axis_num(parameter)
        dim_to_remove = parameter
    else:
        axis = parameter
        dim_to_remove = da_in.dims[axis]

    new_data = _xarray_to_data_map_block(
        _block_pack_bit,
        da_in,
        axis=axis,
        drop_axis=axis,
        bitorder="little",
    )

    new_dims = tuple(d for d in da_in.dims if d != dim_to_remove)
    return DataArray(new_data, dims=new_dims, attrs=da_in.attrs)


def _xarray_to_data_map_block(
    func: Callable[[Any], Any],
    data_array: DataArray,
    *args: Any,
    **kwargs: Any,
) -> Any:
    da = dask_array_module("pack bits transformation")
    array = data_array.data
    if isinstance(array, da.Array):
        return da.map_blocks(func, array, *args, **kwargs)
    else:
        npkwargs = copy(kwargs)
        npkwargs.pop("drop_axis", None)
        return func(array, *args, **npkwargs)


# ---------------------------------------------------------------------------
# rechunking
# ---------------------------------------------------------------------------


def transformation_rechunk(da_in: DataArray | Dataset, parameter: dict[str, Any]) -> DataArray | Dataset:
    if not isinstance(da_in, DataArray):
        return da_in
    chunks = {dim: parameter[str(dim)] for dim in da_in.dims if dim in parameter}
    return da_in.chunk(chunks)


# ---------------------------------------------------------------------------
# masc and scale (attributes update only)
# ---------------------------------------------------------------------------
def transformation_mask_and_scale_attributes(
    eo_obj: DataArray | Dataset,
    parameter: Any,
) -> DataArray | Dataset:
    """
    Add the mask/scale attributes to the data array. Do not apply it

    """
    if parameter is None:
        return eo_obj

    if not isinstance(eo_obj, DataArray):
        return eo_obj

    eo_obj = _transformation_mask_attributes(eo_obj, parameter)
    return _transformation_scale_attributes(eo_obj, parameter)


def _transformation_mask_attributes(eo_obj: DataArray | Dataset, parameter: Any) -> DataArray | Dataset:
    """
    Add the mask attributes to the data array. Do not apply it

    """
    if not isinstance(eo_obj, DataArray):
        return eo_obj

    # masking
    # retrieve masking parameters and update EOV attrs
    valid_min = parameter.get(VALID_MIN, None)
    valid_max = parameter.get(VALID_MAX, None)
    fill_value = parameter.get(FILL_VALUE, None)

    # do not apply masking but update EOV._data.attrs
    if valid_min is not None:
        eo_obj.attrs[VALID_MIN] = valid_min
    if valid_max is not None:
        eo_obj.attrs[VALID_MAX] = valid_max
    if fill_value is not None:
        eo_obj.attrs[XARRAY_FILL_VALUE] = fill_value

    return eo_obj


def _transformation_scale_attributes(eo_obj: DataArray | Dataset, parameter: Any) -> DataArray | Dataset:
    """
    Add the scale attributes to the data array. Do not apply it

    """
    if not isinstance(eo_obj, DataArray):
        return eo_obj

    # scaling
    # retrieve scaling parameters and update EOV attrs
    scale_factor = parameter.get(SCALE_FACTOR, None)
    add_offset = parameter.get(ADD_OFFSET, None)
    target_dtype = parameter.get(TARGET_DTYPE, None)

    # do not apply scalling but update EOV._data.attrs and EOV._attrs to allow future scaling
    if scale_factor is not None:
        eo_obj.attrs[SCALE_FACTOR] = scale_factor
    if add_offset is not None:
        eo_obj.attrs[ADD_OFFSET] = add_offset
    if target_dtype is not None:
        eo_obj.attrs[TARGET_DTYPE] = target_dtype

    return eo_obj


def transformation_apply_spacing(
    eo_obj: DataArray | Dataset,
    parameter: dict[str, Any],
) -> DataArray | Dataset:
    """
    scaling transform

    Parameters
    ----------
    eo_obj
    parameter

    Returns
    -------

    """
    if not isinstance(eo_obj, DataArray):
        raise TypeError("Only DataArray accepted")

    required_keys = ["basepath", "relpath", "spacing", "n_lines"]

    if not all(key in parameter for key in required_keys):
        raise KeyError("Missing parameters")

    # Open annotation file
    abspath = parameter["basepath"] / parameter["relpath"]
    with abspath.open("r") as fin:
        tree = etree.parse(fin)

    spacing_tag = tree.xpath("//" + parameter["spacing"])
    n_lines_tag = tree.xpath("//" + parameter["n_lines"])
    if (
        isinstance(spacing_tag, list)
        and isinstance(n_lines_tag, list)
        and isinstance(spacing_tag[0], lxml.etree._Element)
        and isinstance(n_lines_tag[0], lxml.etree._Element)
        and hasattr(spacing_tag[0], "text")
        and hasattr(n_lines_tag[0], "text")
    ):
        # Extract elements matching the XPath expressions
        spacing = np.float32(str(spacing_tag[0].text))
        n_lines = np.int16(str(n_lines_tag[0].text))
        coeff = spacing * (n_lines - 1)
        # Scale variable
        return eo_obj * coeff
    return eo_obj
