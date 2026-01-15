.. _scale_mask:

Scaling and masking EOVariables
===============================

What are scaling and masking ?
------------------------------

When we write an EOProduct on disk, the data arrays could be packed/compressed/encoded (in a specific way according to the format you want to use)
in order to limit disk space usage. Then, when you want to load your product in memory (as an EOProduct), you have to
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
    Moreover, this is the order of operations carried by Xarray with which EOPF-CPM is compatible in reading and writing data.

How to handle scaling and masking ?
-----------------------------------

eopf-cpm provide a mechanism that allow users to apply/unapply a scaling (i.e., scaling and offsetting) and masking on a EOVariable.

* :py:func:`~eopf.product.eo_variable.EOVariable.scale` function that performs scaling
* :py:func:`~eopf.product.eo_variable.EOVariable.unscale` function that perform unscaling
* :py:func:`~eopf.product.eo_variable.EOVariable.mask` function that performs masking

Scale and mask configuration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Scale and mask configuration is handled through the variable attributes, they are all optional but might be linked together :

- ``_FillValue`` : used for masking invalid or missing values under EOVariable._data.attrs (Xarray specific attributes).
- ``fill_value`` : used for masking invalid or missing values under EOVariable._attrs (EOVariable specific attributes).
- ``valid_min`` : used for masking values that are strictly smaller than it, values of the packed data.
- ``valid_max`` : used for masking values that are strictly bigger than it, values of the packed data.
- ``scale_factor`` : scaling factor to apply/un-apply.
- ``add_offset`` : used for offsetting/un-offsetting after/before applying the scale factor.
- ``eopf_target_dtype`` : used to specify the decoded/unpacked data type
- ``dtype`` : used to specify the encoded/packed data type
- ``eopf_is_scaled`` : present under EOVariable.attrs if scaling was already applied on the EOVariable
- ``eopf_is_masked`` : present under EOVariable.attrs if masking was already applied on the EOVariable

The scaling is applied automatically on the EOVariable if one of the ``scale_factor``, ``add_offset`` or ``eopf_target_dtype`` attributes are present in the ``EOVariable._data.attrs`` (Xarray attrs).
Masking is   applied automatically on the EOVariable if one of ``valid_min``, ``valid_max``, ``fill_value`` or ``_FillValue``  attributes are present in the ``EOVariable._attrs`` or if ``_FillValue is under EOVariable._data.atrs (Xarray attrs).
If the fill value is not provided as a parameter or available in EOVariable attributes a default value is computed via ``numpy.ma.default_fill_value`` for the specific data type of the EOVariable.
Scaling/unscaling and masking can also be applied manually by the user, via calling the above mentioned methods

The coordinates are also scaled (or un-scaled) based on their ``scale_factor`` and ``add_offset`` attributes, if either is present.
The coordinates are also masked as per their ``fill_value``, ``valid_min`` and ``valid_max`` attributes, if attributes are present. If not, the fill_value is automatically set to numpy default fill value for coordinate data type.
Masking is applied on all coordinates associated to an EOVariable except index coordinates, at EOVariable masking.

One can check if an EOVariable is masked or scaled via the following functions:
- ``is_masked`` : return True if ``eopf_is_scaled`` is among EOVariable.attrs else False
- ``is_scaled`` : return True if ``eopf_is_masked`` is among EOVariable.attrs else False

Default behavior
~~~~~~~~~~~~~~~~~

Default behavior for EOVariable is to encode and mask data when such attributes are present.
However, the user has the capability to change the default behavior in two ways:

- via the "EOConfiguration", where one can globally turn on or off the scaling and masking via ``product__mask_and_scale``, this parameter being on by default.
- via mappings, where the user can individually add or remove scaling and masking attributes.
- via ``mask_and_scale`` parameter passed to EOPF Stores, i.e. ``EOSafeStore``, ``EOZarrStore``.
- via ``mask_and_scale`` parameter passed in ``source_store_kwargs`` or ``target_store_kwargs`` to ``convert`` function from ``eopf.store.convert``.
- via the ``scale_apply`` and ``mask_apply`` parameter of scaling and masking functions, needs code changes.

Default behavior for ``convert`` is to produce encoded/packed data; no masking and scaling is carried. However, this can be changed via source/target store kwargs

Default behavior for masking is provide an array with masked values replaced by ``numpy.nan``.
However, the user has the capability to change the default and obtain ``numpy.MaskedArray``, with data and mask fields, via:
- via the "EOConfiguration", where one can globally turn on or off the scaling and masking via ``product__create_mask``, this parameter is off by default.
- via the ``create_mask`` parameter of the EOVariable ``mask`` function.

Usage scenarios
~~~~~~~~~~~~~~~~~

- A user wants to load a product (packed) as decoded/unpacked EOProduct, nothing to do (default behavior).
- A user wants to open a product (packed) as encoded/packed EOProduct. Set the ``mask_and_scale`` parameter of the EOStore producing the EOProduct to false
- A user wants to ``convert`` a legacy product (packed) and store the product as encoded/packed, nothing to do (default behavior).
- A user wants to ``convert`` a legacy product (packed) and store the product as decoded/un-packed. Set the ``mask_and_scale`` parameter to False..
- A user wants to open a product as decoded/unpacked EOProduct , make some operations over selected variables, and then write the EOProduct to disk as encoded/packed, nothing to do (default behavior).

.. note::

    The default Xarray behavior is to decode the data upon reading, that is ``decode_cf`` parameter is True if not specified otherwise.

.. note::

    Note that the EOZarrStore is not able to mask and scale an EOProduct for writing purposes, the input EOProduct would be
    Thus, if one wants to write a product as decoded/unpacked, the input EOProduct needs to be decoded/unpacked.

Usage examples
~~~~~~~~~~~~~~~~~

.. jupyter-execute::

    import numpy as np
    import dask.array as da
    import xarray
    import os
    from eopf.product import EOVariable

    # Create a 10x10 Dask array filled with ones
    array_ones = da.ones((2, 2), chunks=(2, 2))

    # Create a DataArray with coordinates for "rows" and "columns"
    rows = da.arange(2, chunks=(2,))
    columns = da.arange(2, chunks=(2,))
    data_array = xarray.DataArray(array_ones, coords={"rows": rows, "columns": columns}, dims=["rows", "columns"])
    data_array.name = ""
    data_array.attrs["scale_factor"] = 10
    data_array.attrs["add_offset"] = 1000
    data_array.attrs["_FillValue"] = 10

    # Define the new coordinate array
    long_vals = da.linspace(-180000000, 180000000, 2, chunks=(2,))
    longitude_2d = da.meshgrid(rows, long_vals)[1]  # the input coordinate data
    # Create a masked array for longitude (meta)
    longitude_meta = np.ma.masked_array(longitude_2d, mask=False)

    # Add "longitude" coordinate to the DataArray
    data_array = data_array.assign_coords(longitude=(("rows", "columns"), longitude_2d))
    data_array.coords["longitude"].attrs = {
        "fill_value": -2147483648,
        "scale_factor": 1e-06,
        "add_offset": 0.0,
        "valid_max": 180000000,
        "valid_min": -180000000,
        "meta": longitude_meta,
    }

    # create EOVariable
    eov = EOVariable(name="DummyEOVar", data=data_array, attrs={"valid_min":0, "valid_max":4, "fill_value":10, "scale_factor":10, "add_offset": 1000})
    eov

.. jupyter-execute::

    # check masking
    eov.is_masked

.. jupyter-execute::

    # check scaling
    eov.is_scaled

.. jupyter-execute::

    # mask and scale
    eov.mask()
    eov.scale()

    # observe the removal of attributes specific to mask and scale from EOVariable._data.attrs (Xarray specific attrs)
    eov

.. jupyter-execute::

    # data has been masked and scaled
    eov.data.compute()

    # check masking
    eov.is_masked

.. jupyter-execute::

    # check scaling
    eov.is_scaled

.. jupyter-execute::

    # check coordinate scaling
    eov.coords["longitude"].compute().data

.. jupyter-execute::

    # unscale
    eov.unscale()

    # observe the re-adding of scale specific attributes to EOVariable._data.attrs (Xarray specific attrs)
    eov

.. jupyter-execute::

    # data is only masked
    eov.data.compute()

    # check scaling
    eov.is_scaled

.. jupyter-execute::

    # check coordinate un-scaling
    eov.coords["longitude"].compute().data

Example for EOSafeStore:

.. jupyter-execute::

    from eopf.store.safe import EOSafeStore

    url = os.path.join(os.getcwd(),"docs/source/_data/S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3")
    ss = EOSafeStore(url, mask_and_scale=True)

    product = ss.load()

    # checking if a variable from the product is masked
    product.measurements.iwv.is_masked

.. jupyter-execute::

    # checking if a variable from the product is scaled
    product.measurements.iwv.is_scaled

In case for the specific variable there are no attributes for mask and scale, even though we apply the parameter as True, the scaling and masking will not be applied

.. jupyter-execute::

    product.quality.lqsf.is_masked

.. jupyter-execute::

    product.quality.lqsf.is_scaled

Example for convert function can be seen below.
Having the flag as False, it will not apply the masking and scaling when converting from SAFE to ZARR

.. jupyter-execute::

    from eopf.store.convert import convert

    url =  os.path.join(os.getcwd(),"docs/source/_data/S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3/")
    url_zarr =  os.path.join(os.getcwd(),"docs/source/_data/S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002_new.zarr/")

    # convert from a legacy product to zarr format with passing the parameter for mask and scale
    result = convert(url, url_zarr)

Example for EOZarrStore:

.. jupyter-execute::

    from eopf.store.zarr import EOZarrStore

    url_zarr = os.path.join(os.getcwd(),"docs/source/_data/S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.zarr/")
    zs = EOZarrStore(url_zarr, mask_and_scale=True)

    product = zs.load()

    # checking if a variable from the product is masked
    product.measurements.gifapar.is_masked

.. jupyter-execute::

    # checking if a variable from the product is scaled
    product.measurements.gifapar.is_scaled



.. |br| raw:: html

      <br>
