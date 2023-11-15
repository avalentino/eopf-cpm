How to handle scaling and masking on an EOProduct
==================================================

EOPF-CPM provide a mechanism that allow users to apply a scaling factor and mask an EOVariable.

* :py:func:`~eopf.product.utils.scale_mask_utils.apply_mask_and_scale` function that perform scaling and masking
* :py:func:`~eopf.product.utils.scale_mask_utils.unscale_and_fill` function that perform unscaling and value filling
* :py:class:`~eopf.product.utils.scale_mask_utils.EOVarScaleMaskConfig` Class that internally handle the scaling and mask config


Scale and mask configuration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Scale and mask configuration is handled through the variable attributes. They can also be found in an hidden subgroup : "_io_config" when scaling has been applied.
They are all optional but might be linked together :

* "_FillValue" : the fill value used for missing or invalid value after masking ( mandatory if valid_min or valid_max is set)
* "valid_min" : Min value for the masking. Will be cast to int and multiply by scale if the variable is considered scaled (see scale/unscale function doc)
* "valid_max" : Maximum value for the masking. Will be cast to int and multiply by scale if the variable is considered scaled (see scale/unscale function doc)
* "add_offset" : Offset to add/remove when applying scale
* "valid_range" : Replace Min/Max in a string like "[0.0, 100.0]"
* "scale_factor" : Scaling factor to apply
* "masked_and_scaled" : Bool to know if the variable is already mask and scaled
* "target_dtype" : Target dtype that will be applied on output of the scale/unscale

Note : when the scaling is applied all these attributes will be placed in an hidden subgroup : "_io_config". When unscaling they will be put directly in attrs

Default behaviour within store/accessors
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Default behaviour is to always provides decoded values as per the NetCDF convention.

However you can overload this behaviour when reading/writing a file/product by passing the scale_and_mask parameter to false on the store/accessor.

On writing if you don't want to encode a single variable you can set the "masked_and_scaled" attribute to False to this var.
