.. _scale_mask:

Scaling and masking Data
===============================

What are scaling and masking ?
------------------------------

When we write a DataArray on disk, the data arrays could be packed/compressed/encoded (in a specific way according to the format you want to use)
in order to limit disk space usage. Then, when you want to load your product in memory (as a DataTree), you have to
apply a ``masking and scaling`` process in order to recover the original unpacked/decompressed/decoded data. Here are some definitions:

- **Packed Data:** Refers to the data array as it is stored on disk in a file, which may be in a packed/compressed/encoded representation
  to save space. Usually, the packed data type is an integer.

- **Unpacked Data:** Refers to the data array after it has been read from disk, i.e. ZARR file, and unpacked/decompressed/decoded into its original form.
  Usually, the unpacked data is a floating point number.

- **Scaling:** involves converting packed data values to their corresponding unpacked (decoded) values by applying an offset and scale factor.
  Scaling factors are used to convert the packed integer or floating-point values stored in the file to their actual physical units or meaningful values.
  For example, if the data is stored as packed integers with a scale factor of 0.1, unpacking would involve multiplying the packed integer values by 0.1 to obtain the real original values for this data.

- **Masking:** involves applying a mask to the unpacked data to identify and handle missing, invalid or out of range values.
  Masks are often specified using variable attributes such as fill_value, valid_min, and valid_max. These attributes are used to fill/set
  values that are considered missing, out of range or invalid.

.. note::

    The order of operations when unpacking data is masking followed by scaling. This ensures that masked data is not scaled as it is considered invalid.
    Moreover, this is the order of operations carried by Xarray.

How to handle scaling and masking ?
-----------------------------------

CPM no longer provides any scaling and masking code.

When reading from a Safe product the scaling and masking necessary attributes will be set to DataArray according to the mapping:

- ``_FillValue`` : used for masking invalid or missing values under DataArray.attrs (Xarray specific attributes).
- ``fill_value`` : used for masking invalid or missing values under DataArray.attrs (Zarr specific attributes).
- ``valid_min`` : used for masking values that are strictly smaller than it, values of the packed data.
- ``valid_max`` : used for masking values that are strictly bigger than it, values of the packed data.
- ``scale_factor`` : scaling factor to apply/un-apply.
- ``add_offset`` : used for offsetting/un-offsetting after/before applying the scale factor.

.. note::

    Since Zarr V3 and Xarray specifications regarding missing data, i.e., fill value, do not align, the safe_reader will add both attributes:
    ``_FillValue`` and ``fill_value``. For more details see `issue <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1179>`_ .
