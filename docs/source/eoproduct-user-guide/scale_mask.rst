.. _scale_mask:

Scaling and masking EOVariables
===============================

What are scaling and masking ?
------------------------------

When we write an EOProduct on disk, the data arrays will be packed/compressed (in a specific way according to the format you want to use)
in order to limit disk space usage. Then, when you want to load your producty in memory (as an EOProduct), you have to
apply a ``scaling and masking`` process in order to recover the original unpacked data. Here are some definitions:

- **Packed Data:** Refers to the data array as it is stored in the ZARR file, which may be in a packed/compressed representation
  to save space.

- **Unpacked Data:** Refers to the data array after it has been read from the ZARR file and decoded into its original form.

- **Scaling:** when loading a prodcuct in memory, scaling involves converting packed data values to their corresponding unpacked (decoded)
  values by applying scaling factors. Scaling factors are used to convert the packed integer or floating-point values stored in the file to
  their actual physical units or meaningful values. For example, if the data is stored as packed integers with a scale factor of 0.1,
  unpacking would involve multiplying the packed integer values by 0.1 to obtain the real original values for this data.

- **Masking:** Masking involves applying a mask to the unpacked data to identify and handle missing or invalid values.
  Masks are often specified using variable attributes such as fill_value, valid_min, and valid_max. These attributes are used to fill/set
  values that are considered missing or invalid, and they are typically applied after scaling in order to identify and handle such values in
  the unpacked data.

The typical order of operations when unpacking data is scaling followed by masking. This ensures that the packed data are first converted back
to their original values using scaling factors before applying any masking to handle missing or invalid values.

How to handle scaling and masking ?
-----------------------------------

eopf-cpm provide a mechanism that allow users to apply a scaling (i.e., scaling and offsetting) and masking on a EOVariable.

* :py:func:`~eopf.product.eo_variable.EOVariable.scale` function that performs scaling
* :py:func:`~eopf.product.eo_variable.EOVariable.unscale` function that perform un-scaling
* :py:func:`~eopf.product.eo_variable.EOVariable.mask` function that performs masking

Scale and mask configuration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Scale and mask configuration is handled through the variable attributes, they are all optional but might be linked together :

- ``Fill_Value`` : used for masking invalid or missing values. In case of scaling it shall also be scaled.
- ``valid_min`` : used for masking values that are less than it. In case of scaling it shall also be scaled.
- ``valid_max`` : used for masking values that are bigger than it. In case of scaling it shall also be scaled.
- ``scale_factor`` : scaling factor to apply/unapply
- ``add_offset`` : used for offsetting/unoffsetting after/before applying the scale factor.

The scaling will be applied automatically on the EOVariable if one of the ``scale_factor`` or ``add_offset`` attributes are present.
Masking will be applied automatically on the EOVariable if one of ``Fill_Value``, ``valid_min`` or ``valid_max`` attributes are present.
Scaling/unscaling and masking can also be applied manually by the user, via calling the above mentioned methods.


Default behaviour
~~~~~~~~~~~~~~~~~

Default behaviour for EOVariable is to encode and mask data when such attributes are present.
Default behaviour for stores/accessors is to provide an encoded data upon reading and decoded upon writing.
However the user has the capability to change the default behaviour in two ways:

- via the "EOConfiguration", where one can globally turn on or off the scaling and masking via ``product__mask_apply`` and
  ``product__scale_apply``, on by default.
- via mappings, where the user can individually add or remove scaling and masking attributes.
- via the ``scale_apply`` and ``mask_apply`` parameter of scaling and masking functions, needs code changes.


.. |br| raw:: html

      <br>
