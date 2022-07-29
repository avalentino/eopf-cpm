import copy
from typing import TYPE_CHECKING, Any

import dask.array as da
import numpy as np

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product import EOVariable


def scale_and_mask(var: "EOVariable") -> "EOVariable":
    """Mask invalid data then apply scale and offset."""
    from eopf.product import EOVariable

    mask_info = EOVarScaleMaskConfig(var)
    var_data = var.data.copy()  # no-op, numpy compatibility as dask in-place does a copy while numpy one don't.

    mask = False  # true for indexes out of bounds
    if mask_info.valid_min is not None:  # For these one we consider 0 as a valid valid_min/max
        mask = da.logical_or(mask, var_data < mask_info.valid_min)
    if mask_info.valid_max is not None:
        mask = da.logical_or(mask, var_data > mask_info.valid_max)
    if mask is not False:
        var_data = da.ma.masked_array(var_data, mask, fill_value=mask_info.fill_value)
    else:
        var_data = da.asarray(var_data, dtype=var.dtype)  # force data array kind to dask array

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
        var_data = da.divide(var, mask_info.scale, dtype=np.intc)

    attrs = copy.deepcopy(var.attrs)
    is_masked = da.any(da.ma.getmaskarray(var_data)).compute()  # should we always act as if it was masked instead?
    if is_masked:
        # if the data is a masked array we must fill.
        var = EOVariable(data=var_data, dims=var.dims, attrs=attrs)  # don't want border effects
        mask_info = EOVarScaleMaskConfig(var)  # want to modify the lastest var from in place op.
        mask_info.fill_config_generation()
        var_data = da.ma.filled(var_data, fill_value=mask_info.fill_value)
        attrs = var.attrs
    return EOVariable(data=var_data, dims=var.dims, attrs=attrs)


class EOVarScaleMaskConfig:
    FILL_ATTR = "_FillValue"
    MIN_ATTR = "valid_min"
    MAX_ATTR = "valid_max"
    OFFSET_ATTR = "add_offset"
    RANGE_ATTR = "valid_range"
    SCALE_ATTR = "scale_factor"

    def __init__(self, eovar: "EOVariable") -> None:
        self._eovar = eovar

    @property
    def fill_value(self) -> Any:
        if self.FILL_ATTR in self._eovar.attrs:
            return self._eovar.attrs[self.FILL_ATTR]
        return None

    @fill_value.setter
    def fill_value(self, value: Any) -> None:
        self._eovar.attrs[self.FILL_ATTR] = value

    def fill_config_generation(self) -> None:
        """If missing set the attrs necessary for filling then writing data."""
        if self.fill_value is not None:
            return
        # Default is to use type min-max as valid min and max.
        # except for the default fillvalue :
        # the smallest : signed integer
        # the biggest : unsigned integer and float
        # '\x00' : string
        type = self._eovar.dtype
        if isinstance(type, np.character):  # abstract type parent of both str_ and unicode
            self.fill_value = "\x00"

        if isinstance(type, np.signedinteger):  # abstract type parent of signed integer of any size
            self.fill_value = np.iinfo(type).min
            if self.valid_min is None:
                self.valid_min = self.fill_value + 1

        if isinstance(type, np.unsignedinteger):  # abstract type parent of unsigned integer of any size
            self.fill_value = np.iinfo(type).max
            if self.valid_max is None:
                self.valid_max = self.fill_value - 1

        if isinstance(type, np.inexact):  # abstract type parent of unsigned integer of all floats and complex
            type_info = np.finfo(type)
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

    @property
    def scale(self) -> Any:
        if self.SCALE_ATTR in self._eovar.attrs:
            return self._eovar.attrs[self.SCALE_ATTR]
        return None

    @scale.setter
    def scale(self, value: Any) -> None:
        self._eovar.attrs[self.SCALE_ATTR] = value

    @property
    def valid_min(self) -> Any:
        if self.MIN_ATTR in self._eovar.attrs:
            return self._eovar.attrs[self.MIN_ATTR]
        if self.RANGE_ATTR in self._eovar.attrs:
            return self._eovar.attrs[self.RANGE_ATTR][0]
        return None

    @valid_min.setter
    def valid_min(self, value: Any) -> None:
        if self.MIN_ATTR not in self._eovar.attrs:
            if self.RANGE_ATTR in self._eovar.attrs:
                self._eovar.attrs[self.RANGE_ATTR][0] = value
        self._eovar.attrs[self.MIN_ATTR] = value

    @property
    def valid_max(self) -> Any:
        if self.MAX_ATTR in self._eovar.attrs:
            return self._eovar.attrs[self.MAX_ATTR]
        if self.RANGE_ATTR in self._eovar.attrs:
            return self._eovar.attrs[self.RANGE_ATTR][1]
        return None

    @valid_max.setter
    def valid_max(self, value: Any) -> None:
        if self.MAX_ATTR not in self._eovar.attrs:
            if self.RANGE_ATTR in self._eovar.attrs:
                self._eovar.attrs[self.RANGE_ATTR][1] = value
        self._eovar.attrs[self.MAX_ATTR] = value
