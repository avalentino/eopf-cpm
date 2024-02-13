.. _scale_mask:


What are scaling and masking ?
==============================

When reading and writting a product, we apply a ``scaling/descaling and masking`` process. Let's define theses features:

- **Scaling/descaling:**  scaling consists in casting some variables of an :py:class:`~eopf.product.eo_product.EOProduct` into integers 
  when it is written to disk storage , in order to limit the amount of memory consumed. When the product is loaded in memory,
  a descaling process will be applied to recover the original data.

- **Masking:** masking an array variable belonging to an :class:`~eopf.product.eo_product.EOProduct` consists in filling the no data
  values of this array with a default value. This filling will allow to have a continuous data that can then be split into chunks 
  for Dask computations. Masking is applied when you want to load a product written on disk in order to have a continuous data.


How to handle scaling and masking on an EOProduct
==================================================

eopf-cpm provide a mechanism that allow users to apply a scaling (i.e., scaling and offsetting) and masking on a EOVariable.

* :py:func:`~eopf.product.EOVariable.scale ` function that performs scaling
* :py:func:`~eopf.product.EOVariable.unscale` function that perform un-scaling
* :py:func:`~eopf.product.EOVariable.mask ` function that performs masking

Scale and mask configuration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Scale and mask configuration is handled through the variable attributes, they are all optional but might be linked together :

* "Fill_Value" : used for masking invalid or missing values. In case of scaling it shall also be scaled.
* "valid_min" : used for masking values that are less than it. In case of scaling it shall also be scaled.
* "valid_max" : used for masking values that are bigger than it. In case of scaling it shall also be scaled.
* "scale_factor" : scaling factor to apply/unapply
* "add_offset" : used for offsetting/unoffsetting after/before applying the scale factor.

The scaling will be applied automatically on the EOVariable if one of the "scale_factor" or "add_offset" attributes are present.
Masking will be applied automatically on the EOVariable if one of "Fill_Value", "valid_min" or "valid_max" attributes are present.
Scaling/unscaling and masking can also be applied manually by the user, via calling the above mentioned methods.


Default behaviour
~~~~~~~~~~~~~~~~~

Default behaviour for EOVariable is to encode and mask data when such attributes are present.
Default behaviour for stores/accessors is to provide an encoded data upon reading and decoded upon writing.
However the user has the capability to change the default behaviour in two ways:
- via the "EOConfiguration", where one can globally turn on or off the scaling and masking via "product__mask_apply" and "product__scale_apply", on by default.
- via mappings, where the user can individually add or remove scaling and masking attributes.
- via the "scale_apply" and "mask_apply" parameter of scaling and masking functions, needs code changes.
