import copy
from typing import TYPE_CHECKING, Any, Optional, Union

import dask.array as da
import numpy as np

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product import EOVariable

from warnings import warn

from eopf.exceptions.errors import MaskingError
from eopf.exceptions.warnings import MaskingWarning


def mask_eovar(
    eovar: "EOVariable",
    mask_valid_min: Optional[np.number] = None,
    mask_valid_max: Optional[np.number] = None,
    mask_fill_value: Optional[np.number] = None,
    mask_apply: Optional[bool] = None,
) -> "EOVariable":
    if mask_apply is not None:
        apply_masking = mask_apply
    elif "mask_apply" in eovar.attrs:
        apply_masking = eovar.attrs["mask_apply"]
    else:
        pass

    if not mask_apply:
        # no masking done
        return eovar

    # an already masked eovar will not be remasked
    if ("is_masked" in eovar.attrs) and (eovar.attrs["is_masked"]):
        warn("Masking not applied: the EOVar is already masked", MaskingWarning)
        return eovar

    # non numeric data types will not be masked
    if np.issubdtype(eovar.dtype, np.number):
        warn("Masking not applied: the EOVar dtype is non numeric", MaskingWarning)
        return eovar

    if mask_valid_min is not None:
        valid_min = mask_valid_min
    elif "mask_valid_min" in eovar.attrs:
        valid_min = eovar.attrs["mask_valid_min"]
    else:
        # valid min is mandatory
        raise MaskingError("Masking missing mandatory parameter: mask_valid_min")

    if mask_valid_max is not None:
        valid_max = mask_valid_max
    elif "mask_valid_max" in eovar.attrs:
        valid_max = eovar.attrs["mask_valid_max"]
    else:
        # valid max is mandatory
        raise MaskingError("Masking missing mandatory parameter: mask_valid_max")

    if mask_fill_value is not None:
        fill_value = mask_fill_value
    elif "mask_fill_value" in eovar.attrs:
        fill_value = eovar.attrs["mask_fill_value"]
    else:
        # numpy default fill values are considered if not fill value is given
        fill_value = np.ma.default_fill_value(eovar)

    masked_data = mask(eovar.data, valid_min=valid_min, valid_max=valid_max, fill_value=fill_value)
    ret_attrs = eovar.attrs
    ret_attrs["is_masked"] = True
    ret_attrs["mask_valid_min"] = valid_min
    ret_attrs["mask_valid_max"] = valid_max
    ret_attrs["mask_apply"] = apply_masking

    return EOVariable(data=masked_data, parent=eovar.parent, attrs=ret_attrs)


def mask(
    data: da.Array,
    valid_min: np.number,
    valid_max: np.number,
    fill_value: np.number,
) -> da.Array:

    mask = False
    mask = da.logical_or(mask, data < valid_min)
    mask = da.logical_or(mask, data > valid_max)

    return da.ma.masked_array(data, mask, fill_value=fill_value)


def mask_scaled(var: "EOVariable", scale_and_mask: bool = True) -> "EOVariable":
    """Mask invalid data on already scaled variable."""

    return apply_mask_and_scale(var, default_scaled=True, scale_and_mask=scale_and_mask)


def apply_mask_and_scale(var: "EOVariable", default_scaled: bool = False, scale_and_mask: bool = True) -> "EOVariable":
    """Mask invalid data then apply scale and offset."""
    from eopf.product import EOVariable

    mask_info = EOVarScaleMaskConfig(var, default_scaled)
    if not scale_and_mask:
        mask_info.is_scaled = mask_info.is_scaled
        return var

    var_data = _mask(var.data, mask_info)

    if not mask_info.is_scaled:
        if mask_info.scale:  # for these 0 is also ignored
            var_data = da.multiply(var_data, mask_info.scale)
        if mask_info.offset:
            var_data = da.add(var_data, mask_info.offset)
    output_var = EOVariable(data=var_data, dims=var.dims, attrs=copy.deepcopy(var.attrs))
    mask_output = EOVarScaleMaskConfig(output_var, default_scaled)
    if not mask_info.is_scaled:
        mask_output.dtype = var.dtype
        mask_output.is_scaled = True
    mask_output.set_io_attrs_private()
    return output_var


def unscale_and_fill(var: "EOVariable", default_scaled: bool = True, trim_private: bool = False) -> "EOVariable":
    """Unapply scale and offset then fill masked data.
    If filling is needed, and no configuration (fill_value, optional : valid_min/max) is present in the attributes,
    a generic one is generated according to the data type.

    """
    from eopf.product import EOVariable

    mask_info = EOVarScaleMaskConfig(var, default_scaled)
    var_data = var.data.copy()  # no-op, numpy compatibility as dask in-place does a copy while numpy one don't.
    if mask_info.is_scaled:
        if mask_info.offset:  # for these 0 is also ignored
            var_data = da.subtract(var_data, mask_info.offset)
        if mask_info.scale:
            # cant set dtype in divide kwarg as dask don't support unsafe cast.
            aux = da.divide(var_data, mask_info.scale)
            var_data = aux.astype(mask_info.dtype)

    attrs = copy.deepcopy(var.attrs)
    is_masked = var.is_masked  # should we always act as if it was masked instead?
    if is_masked:
        # if the data is a masked array we must fill.
        var = EOVariable(data=var_data, dims=var.dims, attrs=attrs)  # don't want border effects
        mask_info = EOVarScaleMaskConfig(var)  # want to modify the lastest var from in place op.
        mask_info.fill_config_generation()
        var_data = da.ma.filled(var_data, fill_value=mask_info.fill_value)
        attrs = var.attrs
    output_var = EOVariable(data=var_data, dims=var.dims, attrs=attrs)
    mask_output = EOVarScaleMaskConfig(output_var)
    mask_output.is_scaled = False
    mask_output.set_io_attrs_public()
    if trim_private:
        mask_output.pop_privates_attrs()
    return output_var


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
    IS_MASKED_SCALED_ATTR = "masked_and_scaled"
    TARGET_TYPE_ATTR = "target_dtype"
    HIDDEN_IO_ATTRS = "_io_config"
    HIDING_ATTRS = [FILL_ATTR, MIN_ATTR, MAX_ATTR, OFFSET_ATTR, RANGE_ATTR, SCALE_ATTR]

    def __init__(self, eovar: "EOVariable", default_scaled: bool = True) -> None:
        self._eovar = eovar
        self._default_scaled = default_scaled

    def __contains__(self, item: str) -> bool:
        if item in self._eovar.attrs:
            return True
        if self.HIDDEN_IO_ATTRS not in self._eovar.attrs:
            return False
        return item in self._eovar.attrs[self.HIDDEN_IO_ATTRS]

    def __getitem__(self, key: str) -> Any:
        if key in self._eovar.attrs and key in self.HIDING_ATTRS:
            return self._eovar.attrs[key]
        else:
            return self._eovar.attrs[self.HIDDEN_IO_ATTRS][key]

    def __setitem__(self, key: str, item: Any) -> None:
        if key in [self.IS_MASKED_SCALED_ATTR, self.TARGET_TYPE_ATTR]:
            if self.HIDDEN_IO_ATTRS not in self._eovar.attrs:
                self._eovar.attrs[self.HIDDEN_IO_ATTRS] = dict()
            self._eovar.attrs[self.HIDDEN_IO_ATTRS][key] = item
        else:
            self._eovar.attrs[key] = item

    @property
    def dtype(self) -> Any:
        try:
            return np.dtype(self[self.TARGET_TYPE_ATTR])
        except KeyError:
            if not self.is_scaled:
                return self._eovar.dtype
            else:
                return np.intc

    @dtype.setter
    def dtype(self, value: Any) -> Any:
        self[self.TARGET_TYPE_ATTR] = value

    @property
    def fill_value(self) -> Any:
        if self.FILL_ATTR not in self:
            return None
        fill_value = self[self.FILL_ATTR]
        if np.issubdtype(self.dtype, np.number) and isinstance(fill_value, str):
            # isinstance(dtype, np.number) fail on some dtype (float64)
            fill_value = self._to_number(fill_value)
        return fill_value

    @fill_value.setter
    def fill_value(self, value: Any) -> None:
        self[self.FILL_ATTR] = value

    def fill_config_generation(self) -> None:
        """If missing set the attrs necessary for filling then writing data.
        Note that we consider a fill_value without valid_min/valid_max as having implicit
        valid_min/valid_max that make it invalid, while it should be valid according to netCDF standard.
        You can use the corresponding type limits as valid_min/max to bypass this and having an filled array without
        validity limits.
        """
        # if self.fill_value is not None:
        #    return
        # Default is to use type min-max as valid min and max.
        # except for the default fillvalue :
        # the smallest : signed integer
        # the biggest : unsigned integer and float
        # '\x00' : string
        type = self.dtype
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
            type_info = np.finfo(type)
            if self.fill_value is None:
                self.fill_value = type_info.max
            if self.valid_max is None:
                # get the closest float strictly inferior to fill_value
                # this method has mediocre results on integer.
                self.valid_max = np.nextafter(self.fill_value, type_info.min)

    @property
    def is_scaled(self) -> bool:
        if self.IS_MASKED_SCALED_ATTR not in self:
            return self._default_scaled
        return self[self.IS_MASKED_SCALED_ATTR]

    @is_scaled.setter
    def is_scaled(self, value: bool) -> None:
        self[self.IS_MASKED_SCALED_ATTR] = value

    @property
    def offset(self) -> Any:
        if self.OFFSET_ATTR in self:
            return self[self.OFFSET_ATTR]
        return None

    @offset.setter
    def offset(self, value: Any) -> None:
        self[self.OFFSET_ATTR] = value

    def pop_privates_attrs(self) -> dict[str, Any]:
        if self.HIDDEN_IO_ATTRS not in self._eovar.attrs:
            return dict()
        return self._eovar.attrs.pop(self.HIDDEN_IO_ATTRS)

    @staticmethod
    def restricted_attributes() -> tuple[str, ...]:
        return (
            EOVarScaleMaskConfig.FILL_ATTR,
            EOVarScaleMaskConfig.MIN_ATTR,
            EOVarScaleMaskConfig.MAX_ATTR,
            EOVarScaleMaskConfig.OFFSET_ATTR,
            EOVarScaleMaskConfig.RANGE_ATTR,
            EOVarScaleMaskConfig.SCALE_ATTR,
            EOVarScaleMaskConfig.IS_MASKED_SCALED_ATTR,
            EOVarScaleMaskConfig.TARGET_TYPE_ATTR,
            EOVarScaleMaskConfig.HIDDEN_IO_ATTRS,
        )

    @property
    def scale(self) -> Any:
        if self.SCALE_ATTR in self:
            return self[self.SCALE_ATTR]
        return None

    @scale.setter
    def scale(self, value: Any) -> None:
        self[self.SCALE_ATTR] = value

    def set_io_attrs_private(self) -> None:
        if self.HIDDEN_IO_ATTRS not in self._eovar.attrs:
            self._eovar.attrs[self.HIDDEN_IO_ATTRS] = dict()
        for attr in self.HIDING_ATTRS:
            if attr in self._eovar.attrs:
                self._eovar.attrs[self.HIDDEN_IO_ATTRS][attr] = self._eovar.attrs.pop(attr)

    def set_io_attrs_public(self) -> None:
        for attr in self.HIDING_ATTRS:
            if attr in self._eovar.attrs[self.HIDDEN_IO_ATTRS]:
                self._eovar.attrs[attr] = self._eovar.attrs[self.HIDDEN_IO_ATTRS].pop(attr)

    @property
    def target_type(self) -> Any:
        if self.SCALE_ATTR in self:
            return self[self.TARGET_TYPE_ATTR]

    @property
    def valid_min(self) -> Optional[Union[int, float]]:
        min: Union[None, int, float, str]
        if self._prefer_minmax(self.MIN_ATTR):
            min = self[self.MIN_ATTR]
        else:
            min = self._get_valid_range(0)
        return self._scale_attr(self._to_number(min))

    @valid_min.setter
    def valid_min(self, value: Any) -> None:
        if self.MIN_ATTR not in self._eovar.attrs:
            if self.RANGE_ATTR in self._eovar.attrs:
                # we want to set it to a public min/max even if their is a private range.
                # we will merge them later
                self._set_valid_range(0, value)
        self[self.MIN_ATTR] = value

    @property
    def valid_max(self) -> Optional[Union[int, float]]:
        max: Union[None, int, float, str]
        if self._prefer_minmax(self.MAX_ATTR):
            max = self[self.MAX_ATTR]
        else:
            max = self._get_valid_range(1)
        return self._scale_attr(self._to_number(max))

    @valid_max.setter
    def valid_max(self, value: Any) -> None:
        if self.MAX_ATTR not in self._eovar.attrs:
            if self.RANGE_ATTR in self._eovar.attrs:
                # we want to set it to a public min/max even if their is a private range.
                # we will merge them later
                self._set_valid_range(1, value)
        self[self.MAX_ATTR] = value

    def _get_valid_range(self, index: int) -> Optional[Any]:
        if self.RANGE_ATTR not in self:
            return None
        valid_range = self[self.RANGE_ATTR]
        if valid_range is not None and len(valid_range) > 0:
            # can be a numpy array so a simple if not valid_range don't work
            return None
        if isinstance(valid_range, str):  # a string like "[0.0, 100.0]"
            clean_range = valid_range.translate({ord(c): None for c in "[ ]"})
            valid_range = clean_range.split(",")
        return valid_range[index]

    def _prefer_minmax(self, attr: str) -> bool:
        """Return if this variable prefer using the min/max attr instead of the range.

        We prefer public attrs to private then min/max to range.
        """
        if attr in self._eovar.attrs:
            return True
        if self.RANGE_ATTR in self._eovar.attrs:
            return False
        if attr in self:
            return True
        return False

    def _set_valid_range(self, index: int, value: Any) -> None:
        valid_range = self[self.RANGE_ATTR]
        if isinstance(valid_range, str):  # a string like "[0.0, 100.0]"
            range_list = [self._get_valid_range(i) for i in range(2)]
            range_list[index] = value
            self[self.RANGE_ATTR] = f"[{range_list[0]}, {range_list[1]}]"
        else:
            valid_range[index] = value
            self[self.RANGE_ATTR] = valid_range

    @staticmethod
    def _to_number(string: Union[int, float, str, None]) -> Union[int, float, None]:
        if string in [None, "-", "", " "]:
            return None
        try:
            return int(string)  # type: ignore
        except ValueError:
            return float(string)  # type: ignore

    def _scale_attr(self, val: Union[int, float, None]) -> Union[int, float, None]:
        """If we need to work on already scaled variables, we need to scale the valiid_min/max."""
        if not val or not self.is_scaled:
            return val
        if self.scale:
            val *= self.scale
        if self.offset:
            val += self.offset
        return val
