import copy
from typing import TYPE_CHECKING, Any, Optional, Union

import dask.array as da
import numpy as np

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product import EOVariable


def mask_scalled(var: "EOVariable") -> "EOVariable":
    """Mask invalid data on already scalled variable."""
    from eopf.product import EOVariable

    mask_info = EOVarScaleMaskConfig(var, True)
    var_data = _mask(var.data, mask_info)
    return EOVariable(data=var_data, dims=var.dims, attrs=copy.deepcopy(var.attrs))


def scale_and_mask(var: "EOVariable") -> "EOVariable":
    """Mask invalid data then apply scale and offset."""
    from eopf.product import EOVariable

    mask_info = EOVarScaleMaskConfig(var)
    var_data = _mask(var.data, mask_info)

    if mask_info.scale:  # for these 0 is also ignored
        var_data *= mask_info.scale
    if mask_info.offset:
        var_data += mask_info.offset
    return EOVariable(data=var_data, dims=var.dims, attrs=copy.deepcopy(var.attrs))


def unscale_and_fill(var: "EOVariable") -> "EOVariable":
    """Unapply scale and offset then fill masked data.
    If filling is needed, and no configuration (fill_value, optional : valid_min/max) is present in the attributes,
    a generic one is generated according to the data type.

    """
    from eopf.product import EOVariable

    mask_info = EOVarScaleMaskConfig(var)
    var_data = var.data.copy()  # no-op, numpy compatibility as dask in-place does a copy while numpy one don't.
    if mask_info.offset:  # for these 0 is also ignored
        var_data -= mask_info.offset
    if mask_info.scale:
        # cant set dtype in divide kwarg as dask don't support unsafe cast.
        aux = da.divide(var_data, mask_info.scale)
        if np.any(aux > 2147483647):
            var_data = aux.astype(np.longlong)
        else:
            var_data = aux.astype(np.intc)

    attrs = copy.deepcopy(var.attrs)
    is_masked = var.is_masked  # should we always act as if it was masked instead?
    if is_masked:
        # if the data is a masked array we must fill.
        var = EOVariable(data=var_data, dims=var.dims, attrs=attrs)  # don't want border effects
        mask_info = EOVarScaleMaskConfig(var)  # want to modify the lastest var from in place op.
        mask_info.fill_config_generation()
        var_data = da.ma.filled(var_data, fill_value=mask_info.fill_value)
        attrs = var.attrs
    return EOVariable(data=var_data, dims=var.dims, attrs=attrs)


def _mask(var_data: da.Array, mask_info: "EOVarScaleMaskConfig") -> da.Array:
    """Estimate mask and apply it to var_data."""
    mask = False  # true for indexes out of bounds
    if mask_info.valid_min is not None:  # For these one we consider 0 as a valid valid_min/max
        mask = da.logical_or(mask, var_data < mask_info.valid_min)
    if mask_info.valid_max is not None:
        mask = da.logical_or(mask, var_data > mask_info.valid_max)
    # Special cases for fill_value that are incompatible with the valid_min/max exclusion.
    try:
        is_nan_fill_value = np.isnan(mask_info.fill_value)
    except TypeError:
        is_nan_fill_value = False  # isnan not suported on this dtype -> dtype don't conta.
    if is_nan_fill_value:
        mask = da.logical_or(mask, da.isnan(var_data))  # The == would return false with NaN
    if np.issubdtype(type, np.character):
        mask = da.logical_or(mask, var_data == mask_info.fill_value)

    if mask is not False:
        var_data = da.ma.masked_array(var_data, mask, fill_value=mask_info.fill_value)
    else:
        var_data = da.asarray(var_data, dtype=var_data.dtype)  # force data array kind to dask array
    return var_data


class EOVarScaleMaskConfig:
    FILL_ATTR = "_FillValue"
    MIN_ATTR = "valid_min"
    MAX_ATTR = "valid_max"
    OFFSET_ATTR = "add_offset"
    RANGE_ATTR = "valid_range"
    SCALE_ATTR = "scale_factor"

    def __init__(self, eovar: "EOVariable", scale_attrs: bool = False) -> None:
        self._eovar = eovar
        self._scale_attrs = scale_attrs

    @property
    def fill_value(self) -> Any:
        if self.FILL_ATTR not in self._eovar.attrs:
            return None
        fill_value = self._eovar.attrs[self.FILL_ATTR]
        if np.issubdtype(self._eovar.dtype, np.number) and isinstance(fill_value, str):
            # isinstance(self._eovar.dtype, np.number) fail on some dtype (float64)
            fill_value = self._to_number(fill_value)
        return fill_value

    @fill_value.setter
    def fill_value(self, value: Any) -> None:
        self._eovar.attrs[self.FILL_ATTR] = value

    def fill_config_generation(self) -> None:
        """If missing set the attrs necessary for filling then writing data.
        Note that we consider a fill_value without valid_min/valid_max as having implicit
        valid_min/valid_max that make it invalid, while it should be valid according to netcdf standard.
        You can use the coresponding type limits as vali_min/max to bypass this and having an filled array without
        validity limits.
        """
        # if self.fill_value is not None:
        #    return
        # Default is to use type min-max as valid min and max.
        # except for the default fillvalue :
        # the smallest : signed integer
        # the biggest : unsigned integer and float
        # '\x00' : string
        type = self._eovar.dtype
        # isinstance(self._eovar.dtype, np.number) fail on some dtype (ex : float64)
        if np.issubdtype(type, np.character):  # abstract type parent of both str_ and unicode
            if self.fill_value is None:
                self.fill_value = "\x00"

        if np.issubdtype(type, np.signedinteger):  # abstract type parent of signed integer of any size
            if self.fill_value is None:
                self.fill_value = np.iinfo(type).min
            if self.valid_min is None:
                self.valid_min = self.fill_value + 1

        if np.issubdtype(type, np.unsignedinteger):  # abstract type parent of unsigned integer of any size
            if self.fill_value is None:
                self.fill_value = np.iinfo(type).max
            if self.valid_max is None:
                self.valid_max = self.fill_value - 1

        if np.issubdtype(type, np.inexact):  # abstract type parent of unsigned integer of all floats and complex
            type_info = np.finfo(type)  # type: ignore[arg-type]
            if self.fill_value is None:
                self.fill_value = type_info.max
            if self.valid_max is None:
                # get the closest float strictly inferior to fill_value
                # this method has mediocre results on integer.
                self.valid_max = np.nextafter(self.fill_value, type_info.min)

    @property
    def offset(self) -> Any:
        if self.OFFSET_ATTR in self._eovar.attrs:
            return self._eovar.attrs[self.OFFSET_ATTR]
        return None

    @offset.setter
    def offset(self, value: Any) -> None:
        self._eovar.attrs[self.OFFSET_ATTR] = value

    @staticmethod
    def restricted_attributes() -> tuple[str, ...]:
        return (
            EOVarScaleMaskConfig.FILL_ATTR,
            EOVarScaleMaskConfig.MIN_ATTR,
            EOVarScaleMaskConfig.MAX_ATTR,
            EOVarScaleMaskConfig.OFFSET_ATTR,
            EOVarScaleMaskConfig.RANGE_ATTR,
            EOVarScaleMaskConfig.SCALE_ATTR,
        )

    @property
    def scale(self) -> Any:
        if self.SCALE_ATTR in self._eovar.attrs:
            return self._eovar.attrs[self.SCALE_ATTR]
        return None

    @scale.setter
    def scale(self, value: Any) -> None:
        self._eovar.attrs[self.SCALE_ATTR] = value

    @property
    def valid_min(self) -> Optional[Union[int, float]]:
        if self.MIN_ATTR in self._eovar.attrs:
            min = self._eovar.attrs[self.MIN_ATTR]
        else:
            min = self._get_valid_range(0)
        return self._scale_attr(self._to_number(min))

    @valid_min.setter
    def valid_min(self, value: Any) -> None:
        if self.MIN_ATTR not in self._eovar.attrs:
            if self.RANGE_ATTR in self._eovar.attrs:
                self._set_valid_range(0, value)
        self._eovar.attrs[self.MIN_ATTR] = value

    @property
    def valid_max(self) -> Optional[Union[int, float]]:
        if self.MAX_ATTR in self._eovar.attrs:
            max = self._eovar.attrs[self.MAX_ATTR]
        else:
            max = self._get_valid_range(1)
        return self._scale_attr(self._to_number(max))

    @valid_max.setter
    def valid_max(self, value: Any) -> None:
        if self.MAX_ATTR not in self._eovar.attrs:
            if self.RANGE_ATTR in self._eovar.attrs:
                self._set_valid_range(1, value)
        self._eovar.attrs[self.MAX_ATTR] = value

    def _get_valid_range(self, index: int) -> Optional[Any]:
        if self.RANGE_ATTR not in self._eovar.attrs:
            return None
        valid_range = self._eovar.attrs[self.RANGE_ATTR]
        if valid_range is not None and len(valid_range) > 0:
            # can be a numpy array so a simple if not valid_range don't work
            return None
        if isinstance(valid_range, str):  # a string like "[0.0, 100.0]"
            clean_range = valid_range.translate({ord(c): None for c in "[ ]"})
            valid_range = clean_range.split(",")
        return valid_range[index]

    def _set_valid_range(self, index: int, value: Any) -> None:
        valid_range = self._eovar.attrs[self.RANGE_ATTR]
        if isinstance(valid_range, str):  # a string like "[0.0, 100.0]"
            range_list = [self._get_valid_range(i) for i in range(2)]
            range_list[index] = value
            self._eovar.attrs[self.RANGE_ATTR] = f"[{range_list[0]}, {range_list[1]}]"
        else:
            valid_range[index] = value

    @staticmethod
    def _to_number(string: Optional[str]) -> Union[int, float, None]:
        if string is None:
            return None
        try:
            return int(string)
        except ValueError:
            return float(string)

    def _scale_attr(self, val: Union[int, float, None]) -> Union[int, float, None]:
        """If we need to work on already scaled variables, we need to scale the valiid_min/max."""
        if not val or not self._scale_attrs:
            return val
        if self.scale:
            val *= self.scale
        if self.offset:
            val += self.offset
        return val
