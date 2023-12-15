import copy
from typing import TYPE_CHECKING, Any, Optional, Union

import dask.array as da
import numpy as np

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product import EOVariable

from warnings import warn

from eopf.exceptions.errors import MaskingError, ScalingError
from eopf.exceptions.warnings import MaskingWarning, ScalingWarning


def is_masked(eovar: "EOVariable") -> bool:
    """
    Determine if an EOVariable data is masked

    Parameters
    ----------
    eovar : EOVariable
        EOVariable to mask

    Returns
    -------
    bool
    """

    try:
        if type(eovar.data._meta) is np.ma.core.MaskedArray:
            return True
        else:
            return False
    except Exception as e:
        warn(f"Determining if data is masked: {e}", MaskingWarning)
        return False


def mask(
    data: da.Array,
    valid_min: np.number,
    valid_max: np.number,
    Fill_Value: np.number,
) -> da.Array:
    """
    Mask a dask array

    Parameters
    ----------
    data : da.Array
        dask array to mask
    valid_min : np.number
        valid minimum value
    valid_max : np.number
        valid maximum value
    Fill_Value : np.number
        fill value

    Returns
    -------
    da.Array
    """

    try:
        mask = False
        mask = da.logical_or(mask, data < valid_min)
        mask = da.logical_or(mask, data > valid_max)

        return da.ma.masked_array(data, mask, fill_value=Fill_Value)
    except Exception as e:
        raise MaskingError(f"{e}")


def mask_eovar(
    eovar: "EOVariable",
    valid_min: Optional[np.number] = None,
    valid_max: Optional[np.number] = None,
    Fill_Value: Optional[np.number] = None,
    mask_apply: Optional[bool] = None,
) -> "EOVariable":
    """
    Mask and EOVariable

    Parameters
    ----------
    eovar : EOVariable
        EOVariable to mask
    valid_min : Optional[np.number]
        valid minimum value
    valid_max : Optional[np.number]
        valid maximum value
    Fill_Value : Optional[np.number]
        fill value
    mask_apply : Optional[bool]
        turn masking on or off

    Returns
    -------
    EOVariable
    """

    from eopf.config.conf import EOPFConfiguration
    from eopf.product.eo_variable import EOVariable

    breakpoint()

    if mask_apply is not None:
        mask_apply = mask_apply
    else:
        eopf_config = EOPFConfiguration()
        mask_apply = eopf_config.get_or_throw("product_mask_apply")

    if not mask_apply:
        # no masking applied
        return eovar

    # an already masked eovar will not be remasked
    if is_masked(eovar):
        warn("Masking not applied: the EOVar is already masked", MaskingWarning)
        return eovar

    # non numeric data types will not be masked
    if not np.issubdtype(eovar.dtype, np.number):
        warn("Masking not applied: the EOVar dtype is non numeric", MaskingWarning)
        return eovar

    # check for the presence of valid_min and valid_max in eop.attrs
    # if they are present the eovar shall be masked
    valid_min_in_attrs = False
    if "valid_min" in eovar.attrs:
        valid_min_in_attrs = True
    valid_max_in_attrs = False
    if "valid_max" in eovar.attrs:
        valid_max_in_attrs = True

    if valid_min_in_attrs:
        if not valid_max_in_attrs:
            raise MaskingError("Masking missing mandatory parameter: valid_max")
        else:
            # continue with masking
            valid_min = eovar.attrs["valid_min"]
            valid_max = eovar.attrs["valid_max"]
    else:
        # valid_min not in attrs
        if valid_max_in_attrs:
            raise MaskingError("Masking missing mandatory parameter: valid_min")
        else:
            # no masking applied
            return eovar

    # force valid min and max to be the same dtype as the data
    valid_min = valid_min.astype(eovar.dtype)
    valid_max = valid_min.astype(eovar.dtype)

    # get/determine fill value
    if Fill_Value is not None:
        fill_value = Fill_Value
    elif "Fill_Value" in eovar.attrs:
        fill_value = eovar.attrs["Fill_Value"]
    else:
        # numpy default fill values are considered if not fill value is given
        fill_value = np.ma.default_fill_value(eovar)

    if fill_value <= valid_max or fill_value >= valid_min:
        raise MaskingError("Fill_Value needs to be outside the valid range [valid_min, valid_max]")

    # fill value can not be NaN
    if np.isnan(fill_value):
        raise MaskingError("Fill_Value can not be NaN")

    # mask the data
    masked_data = mask(eovar.data, valid_min=valid_min, valid_max=valid_max, Fill_Value=fill_value)

    # update masked attrs
    updated_attrs = eovar.attrs
    updated_attrs["valid_min"] = valid_min
    updated_attrs["valid_max"] = valid_max
    updated_attrs["Fill_Value"] = fill_value

    return EOVariable(data=masked_data, parent=eovar.parent, dims=eovar.dims, attrs=updated_attrs)


def is_scaled(eovar: "EOVariable") -> bool:
    """
    Determine if an EOVariable data is scaled

    Parameters
    ----------
    eovar : EOVariable
        EOVariable to scale

    Returns
    -------
    bool
    """

    if "scale_factor" in eovar._attrs or "add_offset" in eovar.attrs:
        return True
    else:
        return False


def scale_array(
    data: da.Array,
    scale_factor: Optional[np.number],
    add_offset: Optional[np.number],
    target_dtype: Optional[np.dtype],
) -> da.Array:

    try:
        # apply scale factor if present
        if scale_factor is not None:  # for these 0 is also ignored
            data = da.multiply(data, scale_factor)

        # apply offset if present
        if add_offset is not None:
            data = da.add(data, add_offset)

        # make sure the scaled data has the target_dtype if present
        if target_dtype is not None:
            data = data.astype(target_dtype)

        return data
    except Exception as e:
        raise ScalingError(f"{e}")


def scale_val(
    val: np.number,
    scale_factor: Optional[np.number],
    add_offset: Optional[np.number],
    target_dtype: np.dtype,
) -> da.Array:

    try:
        # apply scale factor if present
        if scale_factor is not None:  # for these 0 is also ignored
            val = np.multiply(val, scale_factor)

        # apply offset if present
        if add_offset is not None:
            val = np.add(val, add_offset)

        # make sure the scaled val has the target_dtype if present
        if target_dtype is not None:
            val = val.astype(target_dtype)

        return val
    except Exception as e:
        raise ScalingError(f"{e}")


def scale_eovar(
    eovar: "EOVariable",
    scale_factor: Optional[np.number] = None,
    add_offset: Optional[np.number] = None,
    scale_apply: Optional[bool] = None,
    target_dtype: Optional[np.dtype] = None,
) -> "EOVariable":

    from eopf.config.conf import EOPFConfiguration
    from eopf.product.eo_variable import EOVariable

    if scale_apply is not None:
        pass
    else:
        eopf_config = EOPFConfiguration()
        scale_apply = eopf_config.get_or_throw("product_scale_apply")

    if not scale_apply:
        # no scalling applied
        return eovar

    # an already scaled eovar will not be rescaled
    if is_scaled(eovar):
        warn("Scalling not applied: the EOVar is already scaled", ScalingWarning)
        return eovar

    # non numeric data types will not be scaled
    if not np.issubdtype(eovar.dtype, np.number):
        warn("Scalling not applied: the EOVar dtype is non numeric", ScalingWarning)
        return eovar

    # determine scale factor
    if scale_factor is not None:
        pass
    elif "scale_factor" in eovar.attrs:
        scale_factor = eovar.attrs["scale_factor"]
    else:
        scale_factor = np.dtype(eovar.data).type(1)

    # determine offset
    if add_offset is not None:
        pass
    elif "add_offset" in eovar.attrs:
        add_offset = eovar.attrs["add_offset"]
    else:
        add_offset = np.dtype(eovar.data).type(0)

    # determine target_dtype
    if target_dtype is not None:
        pass
    elif "scaled_dtype" in eovar._attrs:
        target_dtype = eovar.attrs["scaled_dtype"]
    else:
        target_dtype = np.dtype(scale_factor)

    # no need for scalling if scale_factor and add_offset are not defined
    if scale_factor == 1 and add_offset == 0:
        return eovar

    # scale the data
    scaled_data = scale_array(eovar.data, scale_factor=scale_factor, add_offset=add_offset)

    # update scaled attrs
    updated_attrs = eovar.attrs
    updated_attrs["scale_factor"] = scale_factor
    updated_attrs["add_offset"] = add_offset
    updated_attrs["dtype"] = np.dtype(scale_factor).name
    if "valid_min" in updated_attrs:
        updated_attrs["valid_min"] = scale_val(
            val=updated_attrs["valid_min"],
            scale_factor=scale_factor,
            add_offset=add_offset,
            target_dtype=target_dtype,
        )
    if "valid_max" in updated_attrs:
        updated_attrs["valid_max"] = scale_val(
            val=updated_attrs["valid_max"],
            scale_factor=scale_factor,
            add_offset=add_offset,
            target_dtype=target_dtype,
        )

    updated_private_attrs = eovar._attrs
    updated_private_attrs["scaled_dtype"] = target_dtype

    return EOVariable(data=scaled_data, parent=eovar.parent, dims=eovar.dims, attrs=updated_attrs)


def unscale_array(
    data: da.Array,
    scale_factor: Optional[np.number],
    add_offset: Optional[np.number],
    target_dtype: Optional[np.dtype],
) -> da.Array:

    try:
        # unapply offset if present
        if add_offset is not None:
            data = da.subtract(data, add_offset)

        # unapply scale factor if present
        if scale_factor is not None:  # for these 0 is also ignored
            data = da.divide(data, scale_factor)

        # make sure the unscaled data has the target_dtype if present
        if target_dtype is not None:
            data = data.astype(target_dtype)

        return data
    except Exception as e:
        raise ScalingError(f"{e}")


def unscale_val(
    val: np.number,
    scale_factor: Optional[np.number],
    add_offset: Optional[np.number],
    target_dtype: np.dtype,
) -> da.Array:

    try:
        # apply offset if present
        if add_offset is not None:
            val = np.subtract(val, add_offset)

        # apply scale factor if present
        if scale_factor is not None:  # for these 0 is also ignored
            val = np.devide(val, scale_factor)

        # make sure the unscaled val has the target_dtype if present
        if target_dtype is not None:
            val = val.astype(target_dtype)

        return val
    except Exception as e:
        raise ScalingError(f"{e}")


def unscale_eovar(
    eovar: "EOVariable",
    scale_factor: Optional[np.number] = None,
    add_offset: Optional[np.number] = None,
    scale_apply: Optional[bool] = None,
    target_dtype: Optional[np.dtype] = None,
) -> "EOVariable":

    from eopf.config.conf import EOPFConfiguration
    from eopf.product.eo_variable import EOVariable

    if scale_apply is not None:
        pass
    else:
        eopf_config = EOPFConfiguration()
        scale_apply = eopf_config.get_or_throw("product_scale_apply")

    if not scale_apply:
        # no unscalling applied
        return eovar

    # an already masked eovar will not be remasked
    if not is_scaled(eovar):
        warn("Unscalling not applied: the EOVar is already unscalled", MaskingWarning)
        return eovar

    # non numeric data types will not be scaled
    if not np.issubdtype(eovar.dtype, np.number):
        warn("Masking not applied: the EOVar dtype is non numeric", MaskingWarning)
        return eovar

    # determine scale factor
    if scale_factor is not None:
        pass
    elif "scale_factor" in eovar.attrs:
        scale_factor = eovar.attrs["scale_factor"]
    else:
        scale_factor = 1

    # determine offset
    if add_offset is not None:
        pass
    elif "add_offset" in eovar.attrs:
        add_offset = eovar.attrs["add_offset"]
    else:
        add_offset = 0

    # determine target_dtype
    if target_dtype is not None:
        pass
    else:
        target_dtype = eovar.attrs["dtype"]

    # no need for scalling if scale_factor and add_offset are not defined
    if scale_factor == 1 and add_offset == 0:
        return eovar

    # scale the data
    unscaled_data = unscale_array(
        eovar.data,
        scale_factor=scale_factor,
        add_offset=add_offset,
        target_dtype=target_dtype,
    )

    if "valid_min" in eovar.attrs:
        eovar.attrs["valid_min"] = unscale_val(
            val=eovar.attrs["valid_min"],
            scale_factor=scale_factor,
            add_offset=add_offset,
            target_dtype=target_dtype,
        )
    if "valid_max" in eovar.attrs:
        eovar.attrs["valid_max"] = unscale_val(
            val=eovar.attrs["valid_max"],
            scale_factor=scale_factor,
            add_offset=add_offset,
            target_dtype=target_dtype,
        )

    return EOVariable(data=unscaled_data, parent=eovar.parent, dims=eovar.dims, attrs=eovar.attrs)


def mask_scaled(var: "EOVariable", scale_and_mask: bool = True) -> "EOVariable":
    """Mask invalid data on already scaled variable."""

    return apply_mask_and_scale(var, default_scaled=True, scale_and_mask=scale_and_mask)


def apply_mask_and_scale(var: "EOVariable", default_scaled: bool = False, scale_and_mask: bool = True) -> "EOVariable":
    """

    Parameters
    ----------
    var : var to scale
    default_scaled : if the var doesn't have the scaled_and_masked attributes, take this
    scale_and_mask : Effectively scale and mask the eovar

    Returns
    -------
    var modified
    """

    from eopf.product import EOVariable

    if np.issubdtype(var.dtype, np.string_):
        return var
    mask_info = EOVarScaleMaskConfig(var, default_scaled)
    if not scale_and_mask:
        mask_info.is_scaled = mask_info.is_scaled
        return var

    var_data = mask_array(var.data, mask_info)
    new_attrs = copy.deepcopy(var.attrs)
    if not mask_info.is_scaled:
        var_data = scale_array(var_data, mask_info)
    if mask_info.target_dtype:
        var_data = var_data.astype(np.dtype(mask_info.target_dtype))
    output_var = EOVariable(data=var_data, dims=var.dims, attrs=new_attrs)
    mask_output = EOVarScaleMaskConfig(output_var, default_scaled)
    if not mask_info.is_scaled:
        mask_output.target_dtype = var.data.dtype.name
        mask_output.is_scaled = True
    mask_output.apply_io_attrs_private_to_eovar()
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
            var_data = da.divide(var_data, mask_info.scale)
    attrs = copy.deepcopy(var.attrs)
    is_masked = var.is_masked  # should we always act as if it was masked instead?
    if is_masked:
        # if the data is a masked array we must fill.
        var = EOVariable(data=var_data, dims=var.dims, attrs=attrs)  # don't want border effects
        mask_info = EOVarScaleMaskConfig(var)  # want to modify the lastest var from in place op.
        mask_info.fill_config_generation()
        var_data = da.ma.filled(var_data, fill_value=mask_info.fill_value)
        attrs = var.attrs
    if mask_info.target_dtype:
        var_data = var_data.astype(np.dtype(mask_info.target_dtype))
    output_var = EOVariable(data=var_data, dims=var.dims, attrs=attrs)
    mask_output = EOVarScaleMaskConfig(output_var)
    mask_output.is_scaled = False
    mask_output.target_dtype = var.data.dtype.name
    mask_output.apply_io_attrs_public_to_eovar()
    if trim_private:
        mask_output.remove_privates_attrs_to_eovar()
    return output_var


def mask_array(var_data: da.Array, mask_info: "EOVarScaleMaskConfig") -> da.Array:
    """if valid_min or valid max is given but no fill values send exception"""
    if (mask_info.valid_min is not None or mask_info.valid_max is not None) and mask_info.fill_value is None:
        raise Exception("Can't have a valid_min/valid_max without a fill value")
    """Estimate mask and apply it to var_data."""
    mask = False  # true for indexes out of bounds
    if mask_info.valid_min is not None:  # For these one we consider 0 as a valid valid_min/max
        mask = da.logical_or(mask, var_data < mask_info.valid_min)
    if mask_info.valid_max is not None:
        mask = da.logical_or(mask, var_data > mask_info.valid_max)
    # Special cases for fill_value that are incompatible with the valid_min/max exclusion.
    if mask_info.fill_value is not None:
        try:
            is_nan_fill_value = np.isnan(mask_info.fill_value)
        except TypeError:
            is_nan_fill_value = False  # isnan not suported on this dtype -> dtype don't conta.
        if is_nan_fill_value:
            mask = da.logical_or(mask, da.isnan(var_data))  # The == would return false with NaN
        # TODO: investigate why was if np.issubdtype(type, np.character) ?:
        else:
            mask = da.logical_or(mask, var_data == mask_info.fill_value)

    if mask is not False:
        var_data = da.ma.masked_array(var_data, mask, fill_value=mask_info.fill_value, dtype=var_data.dtype)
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
    TARGET_TYPE_ATTR = "target_dtype"
    IS_MASKED_SCALED_ATTR = "masked_and_scaled"
    HIDDEN_IO_ATTRS = "_io_config"
    HIDING_ATTRS = [FILL_ATTR, MIN_ATTR, MAX_ATTR, OFFSET_ATTR, RANGE_ATTR, SCALE_ATTR, TARGET_TYPE_ATTR]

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
        """
        This function alter the eovar attrs
        Parameters
        ----------
        key
        item

        Returns
        -------

        """
        if key in [self.IS_MASKED_SCALED_ATTR, self.TARGET_TYPE_ATTR]:
            if self.HIDDEN_IO_ATTRS not in self._eovar.attrs:
                self._eovar.attrs[self.HIDDEN_IO_ATTRS] = dict()
            self._eovar.attrs[self.HIDDEN_IO_ATTRS][key] = item
        else:
            self._eovar.attrs[key] = item

    def remove_privates_attrs_to_eovar(self) -> dict[str, Any]:
        """
        This function alter the eovar attrs
        Returns
        -------

        """
        if self.HIDDEN_IO_ATTRS not in self._eovar.attrs:
            return dict()
        return self._eovar.attrs.pop(self.HIDDEN_IO_ATTRS)

    def apply_io_attrs_private_to_eovar(self) -> None:
        """
        This function alter the eovar attrs
        Returns
        -------

        """
        if self.HIDDEN_IO_ATTRS not in self._eovar.attrs:
            self._eovar.attrs[self.HIDDEN_IO_ATTRS] = dict()
        for attr in self.HIDING_ATTRS:
            if attr in self._eovar.attrs:
                self._eovar.attrs[self.HIDDEN_IO_ATTRS][attr] = self._eovar.attrs.pop(attr)

    def apply_io_attrs_public_to_eovar(self) -> None:
        """
        This function alter the eovar attrs
        Returns
        -------

        """
        for attr in self.HIDING_ATTRS:
            if attr in self._eovar.attrs[self.HIDDEN_IO_ATTRS]:
                self._eovar.attrs[attr] = self._eovar.attrs[self.HIDDEN_IO_ATTRS].pop(attr)

    @property
    def target_dtype(self) -> Any:

        if not self.is_scaled:
            return self._eovar.dtype
        return np.dtype(self[self.TARGET_TYPE_ATTR])

    @target_dtype.setter
    def target_dtype(self, value: Any) -> Any:
        self[self.TARGET_TYPE_ATTR] = value

    @property
    def fill_value(self) -> Any:
        if self.FILL_ATTR not in self:
            return None
        fill_value = self[self.FILL_ATTR]
        if np.issubdtype(self.target_dtype, np.number) and isinstance(fill_value, str):
            # isinstance(target_dtype, np.number) fail on some dtype (float64)
            fill_value = self._to_int_else_float_number(fill_value)
        return self._scale_attr(fill_value)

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
        target_type = self.target_dtype
        # isinstance(self._eovar.dtype, np.number) fail on some dtype (ex : float64)
        if np.issubdtype(target_type, np.character):  # abstract type parent of both str_ and unicode
            if self.fill_value is None:
                self.fill_value = "\x00"

        if np.issubdtype(target_type, np.signedinteger):  # abstract type parent of signed integer of any size
            if self.fill_value is None:
                self.fill_value = np.iinfo(target_type).min
            if self.valid_min is None:
                self.valid_min = self.fill_value + 1

        if np.issubdtype(target_type, np.unsignedinteger):  # abstract type parent of unsigned integer of any size
            if self.fill_value is None:
                self.fill_value = np.iinfo(target_type).max
            if self.valid_max is None:
                self.valid_max = self.fill_value - 1

        if np.issubdtype(target_type, np.inexact):  # abstract type parent of unsigned integer of all floats and complex
            type_info = np.finfo(target_type)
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

    @property
    def valid_min(self) -> Optional[Union[int, float]]:
        min_out: Union[None, int, float, str]
        if self._prefer_minmax(self.MIN_ATTR):
            min_out = self[self.MIN_ATTR]
        else:
            min_out = self._get_valid_range(0)
        return self._scale_attr(self._to_int_else_float_number(min_out))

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
        max_out: Union[None, int, float, str]
        if self._prefer_minmax(self.MAX_ATTR):
            max_out = self[self.MAX_ATTR]
        else:
            max_out = self._get_valid_range(1)
        return self._scale_attr(self._to_int_else_float_number(max_out))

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
    def _to_int_else_float_number(string: Union[int, float, str, None]) -> Union[int, float, None]:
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
