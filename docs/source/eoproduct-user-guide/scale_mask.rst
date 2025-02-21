.. _scale_mask:

Scaling and masking EOVariables
===============================

What are scaling and masking ?
------------------------------

When we write an EOProduct on disk, the data arrays will be packed/compressed (in a specific way according to the format you want to use)
in order to limit disk space usage. Then, when you want to load your product in memory (as an EOProduct), you have to
apply a ``masking and scaling`` process in order to recover the original unpacked data. Here are some definitions:

- **Packed Data:** Refers to the data array as it is stored in the ZARR file, which may be in a packed/compressed representation
  to save space.

- **Unpacked Data:** Refers to the data array after it has been read from the ZARR file and decoded into its original form.

- **Scaling:** when loading a product in memory, scaling involves converting packed data values to their corresponding unpacked (decoded)
  values by applying scaling factors. Scaling factors are used to convert the packed integer or floating-point values stored in the file to
  their actual physical units or meaningful values. For example, if the data is stored as packed integers with a scale factor of 0.1,
  unpacking would involve multiplying the packed integer values by 0.1 to obtain the real original values for this data.

- **Masking:** Masking involves applying a mask to the unpacked data to identify and handle missing or invalid values.
  Masks are often specified using variable attributes such as fill_value, valid_min, and valid_max. These attributes are used to fill/set
  values that are considered missing or invalid, and they are typically applied after scaling in order to identify and handle such values in
  the unpacked data.

The order of operations when unpacking data is masking followed by scaling. This ensures that masked data is not scaled as it is considered invalid.
Moreover, this is the order of operations carried by Xarray with which EOPF-CPM is compatible in reading and writing data.

How to handle scaling and masking ?
-----------------------------------

eopf-cpm provide a mechanism that allow users to apply a scaling (i.e., scaling and offsetting) and masking on a EOVariable.

* :py:func:`~eopf.product.eo_variable.EOVariable.scale` function that performs scaling
* :py:func:`~eopf.product.eo_variable.EOVariable.unscale` function that perform unscaling
* :py:func:`~eopf.product.eo_variable.EOVariable.mask` function that performs masking

Scale and mask configuration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Scale and mask configuration is handled through the variable attributes, they are all optional but might be linked together :

- ``_FillValue`` : used for masking invalid or missing values under EOVariable._data.attrs (Xarray specific attributes).
- ``fill_value`` : used for masking invalid or missing values under EOVariable._attrs (EOVariable specific attributes).
- ``valid_min`` : used for masking values that are less than it, values of the packed data.
- ``valid_max`` : used for masking values that are bigger than it, values of the packed data.
- ``scale_factor`` : scaling factor to apply/unapply.
- ``add_offset`` : used for offsetting/unoffsetting after/before applying the scale factor.
- ``eopf_target_dtype`` : used to specify the decoded/unpacked data type
- ``dtype`` : used to specify the encoded/packed data type
- ``eopf_is_scaled`` : present under EOVariable.attrs if scalling was already applied on the EOVariable
- ``eopf_is_masked`` : present under EOVariable.attrs if masking was already applied on the EOVariable

The scaling is applied automatically on the EOVariable if one of the ``scale_factor``, ``add_offset`` or ``eopf_target_dtype`` attributes are present in the ``EOVariable._data.attrs`` (Xarray attrs).
Masking is   applied automatically on the EOVariable if one of ``valid_min``, ``valid_max``, ``fill_value`` or ``_FillValue``  attributes are present in the ``EOVariable._attrs`` or if ``_FillValue is under EOVariable._data.atrs (Xarray attrs).
Note that if the ``_FillValue`` is not provided as a parameter or available in EOVariable attributes a default value is computed via ``numpy.ma.default_fill_value`` for the specific data type of the EOVariable.
Scaling/unscaling and masking can also be applied manually by the user, via calling the above mentioned methods

The coordinates are also scaled (or un-scaled) based on their ``scale_factor`` and ``add_offset`` attributes, if either is present.
The coordinates are also masked as per their ``fill_value``, ``valid_min`` and ``valid_max`` attributes, if attributes are present. If not, the fill_value is automatically set to numpy default fill value for coordinate data type.
Masking is applied on all coordinates except index coordinates, at EOVariable masking.

One can check if an EOVariable is masked or scaled via the following functions:
- ``is_masked`` : return True if ``eopf_is_scaled`` is among EOVariable._attrs else False
- ``is_scaled`` : return True if ``eopf_is_masked` is among EOVariable._attrs else False

Default behavior
~~~~~~~~~~~~~~~~~

Default behavior for EOVariable is to encode and mask data when such attributes are present.
However, the user has the capability to change the default behavior in two ways:

- via the "EOConfiguration", where one can globally turn on or off the scaling and masking via ``product__mask_and_scale``, this parameter being on by default.
- via mappings, where the user can individually add or remove scaling and masking attributes.
- via ``mask_and_scale`` parameter passed to EOPF Stores, i.e. ``EOSafeStore``, ``EOZarrStore``.
- via ``mask_and_scale`` parameter passed to ``convert`` function from ``eopf.store.convert``.
- via the ``scale_apply`` and ``mask_apply`` parameter of scaling and masking functions, needs code changes.

Default behaviour for masking is provide an array with masked values replaced by ``numpy.nan``.
However, the user has the capability to change the default and obtain ``numpy.MaskedArray``, with data and mask fields, via:
- via the "EOConfiguration", where one can globally turn on or off the scaling and masking via ``product__create_mask``, this parameter is off by default.
- via the ``create_mask`` parameter of the EOVariable ``mask`` function.

Usage scenarios
~~~~~~~~~~~~~~~~~

- A user wants to convert legacy products and store the products as decoded/unpacked, nothing to do.
- A user wants to convert legacy products and store the products as encoded/packed. Set the ``mask_and_scale`` in the "EOConfiguration" to false.
- A user wants to open a legacy product as EOProduct as decoded/unpacked, make some operations over selected variables, and then write the EOProduct to disk as encoded/packed.
    - set ``mask_and_scale`` under "EOConfiguration" to false
    - open legacy product with "EOSafeStore"
    - call ``mask`` and ``scale`` on the selected EOVariables
    - apply user operations
    - call  ``unscale`` on the selected EOVariables
    - write the EOProduct with the "EOZarrStore", or any other store



Usage examples
~~~~~~~~~~~~~~~~~

.. jupyter-execute::

    import numpy as np
    import dask.array as da
    import xarray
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

    url = "docs/source/_data/S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3"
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

    url = "docs/source/_data/S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3/"
    url_zarr = "docs/source/_data/S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002_new.zarr/"

    # convert from a legacy product to zarr format with passing the parameter for mask and scale
    convert(url, url_zarr, mask_and_scale=False)

Example for EOZarrStore:

.. jupyter-execute::

    from eopf.store.zarr import EOZarrStore

    url_zarr = "docs/source/_data/S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.zarr/"
    zs = EOZarrStore(url_zarr, mask_and_scale=True)

    product = zs.load()

    # checking if a variable from the product is masked
    product.measurements.gifapar.is_masked

.. jupyter-execute::

    # checking if a variable from the product is scaled
    product.measurements.gifapar.is_scaled



.. |br| raw:: html

      <br>
