How to use an EOProduct ?
=========================

.. spelling:word-list::

    meteo


First let's import the necessary libraries:

.. jupyter-execute::


    import numpy as np
    import os
    from pathlib import Path
    from eopf.config import EOConfiguration
    from eopf.product import EOGroup, EOProduct, EOVariable
    from eopf.store.safe import EOSafeStore
    from eopf.common.constants import OpeningMode

    test_data_folder = (Path(os.getcwd()) / "tests" / "data" ).absolute()
    print(test_data_folder)
    conf = EOConfiguration()
    conf.load_file(str(test_data_folder / "config" / "eopf.toml"))
    conf.register_requested_parameter("logging_folder", str(test_data_folder / "logging"))

.. hint::

    You can have a first overview on how to use an EOProduct with the :ref:`start-with-code` section.

    You can also learn how to use an EOProduct by running the notebook
    `EOProduct creation example  <https://gitlab.eopf.copernicus.eu/cpm/cpm-notebooks/-/blob/main/eoproduct_creation.ipynb?ref_type=heads>`_


We present below the main uses of an EOProduct:


Open an external product
------------------------

An external product is a product that is not in EOProduct format. For example it can be a SAFE product
(e.g. S2 MSI L1C SAFE product). To open an external product, you need to use a store object that is used to extract data from
the product and create an EOProduct with these data. For now, the store has to be manually selected and only
:py:class:`~eopf.store.safe.EOSafeStore` is available for external SAFE products.

| **External product opening**

.. code-block:: python:

    # Open a product
    input_product = "<somewhere>/S2A_MSIL1C_20220314T092031_N0400_R093_T35VPH_20220314T093837.SAFE"
    eoproduct_l1c = EOSafeStore( url=input_product).open().load("S2A_MSIL1C_20220314T092031_N0400_R093_T35VPH_20220314T093837")
    eoproduct_l1c


Open an EOProduct
------------------
The use of the :py:meth:`~eopf.product.eo_product.EOProduct.open` function from EOProduct enables EOProduct functionalities.

.. code-block:: python

    # Set the name of the EOProduct
    input_product_id = 'S1A_S3_RAW__0SDV_20230103T171935_20230103T172005_046622_059673_0753'

    # Take a Safe product as example
    path_to_product = "/path/to/S1A_S3_RAW__0SDV_20230103T171935_20230103T172005_046622_059673_0753.SAFE"

   # Open the Safe product
   with EOSafeStore(url=path_to_product).open(mode=OpeningMode.OPEN).load(input_product_id) as input_product:
    # Use your product inside the "with" statement
    input_product

The method :py:meth:`~eopf.product.eo_product.EOProduct.open` from the EOProduct class calls the method ``open`` from the used EOStore and
then set up the attributes and the product type needed for the retrieval with the short_name.

Create an OLCI L1 EOProduct from scratch
----------------------------------------

Creating an EOProduct is very simple, just instantiate the :py:class:`~eopf.product.eo_product.EOProduct` class and add the groups and
subgroups that form the structure of the product, then fill these groups with variables.

Let's create an example of an OLCI L1 product with the same top-level structure shown before.

| **EOProduct instance**

.. jupyter-execute::

    # Create an EOProduct
    # give a name to the EOProduct to be created , the only mondatory field.
    name = "S3OL1EFR_20221005T144345_0119_073_247_LN1_O_NR"
    # Strict parameters will create the requested groups such as "measurements"
    olci_l1 = EOProduct(name = name, strict = True)
    olci_l1

| **Adding Groups**

.. jupyter-execute::

    # Create a top level group, this is most of the time not necessary, because when adding variables
    # intermediate needed groups will be created if not exists, only to this if you want a custom group
    olci_l1['quality'] = EOGroup()
    olci_l1

| **Fill groups with variables**

.. jupyter-execute::

    # Prepare the variable's attributes
    attrs = { 'Fill_Value': 65535,
            'add_offset': 0.0,
            'scale_factor': 0.013946459628641605,
            'valid_max': 65534,
            'valid_min': 0,
            'long_name': 'TOA radiance for OLCI acquisition band Oa01',
            'standard_name': 'toa_upwelling_spectral_radiance',
            'units': 'mW.m-2.sr-1.nm-1'
            }
    # Prepare the variable's data
    data = np.random.randint(0,65535,(1024,1024))
    #Variable's dimensions names
    dims = ("rows","columns")

    # Adding the variable to the measurements/image subgroup
    olci_l1["measurements/image/oa01_radiance"] = EOVariable("oa01_radiance", data = data, attrs = attrs,dims=dims)
    oa01_radiance = olci_l1["measurements/image/oa01_radiance"]
    oa01_radiance


| **EOVariable chunking**

Dask uses chunks of data to split the workload among workers. The chunksize is then use to define the size of the chunks

.. hint::
    If no chunksize has been specified while creating the variable then the Dask default one will be used.

.. jupyter-execute::

    # Set the variable's chunksize to be used while storing the product
    chunks = (200,1024)
    oa01_radiance.chunk(chunks)
    oa01_radiance


| **EOVariable coordinates**

EOVariable coordinates are directly tied to the underlying xarray dataset. You can manually assign the coordinates using assign_coords

.. jupyter-execute::

    # Let's add some coordinate variables to be associated to our newly created oa01_radiance variable.
    nx, ny = (1024,1024)
    lon = np.linspace(0, 90, nx)
    lat = np.linspace(0, 70, ny)
    lon, lat = np.meshgrid(lon, lat)

    # create a new variable with the same shape as oa01_radiance but with different dimensions names
    olci_l1["measurements/image/oa02_radiance"] = EOVariable("oa02_radiance", data = data, attrs = attrs)
    oa02_radiance = olci_l1["measurements/image/oa02_radiance"]
    # check it by exploring the olci_l1 product tree
    olci_l1


.. jupyter-execute::

    #let's assign the right dimensions names to the oa02_radiance variable
    oa02_radiance.assign_dims(('rows','columns'))



| **Adding/Retrieving EOVariables using short_names**

The eopf-cpm framework has a mechanism based on short names that allows to easily retrieve and write EOProduct variables.
Each EOProduct tagged with its STAC attribute "product:type" has its own structure with groups, subgroups and the variables definitions,
so the short names are introduced like keywords to facilitate referencing paths towards these variables.

.. jupyter-execute::

    # The OLCI L1 product is supported by eopf-cpm,
    # so we can provide a product type and start using the short name facility.
    olci_l1.attrs["product:type"] = "S3_OL_1_EFR"
    # adding a new variable using short_names
    olci_l1['measurements/image/oa03_radiance'] = EOVariable('oa03_radiance' , data = data, dims = ('rows','columns'))
    olci_l1

| **Setting EOProduct short_names**

EOProduct short_names can be set either by setting the product_type or via providing a custom dictionary.
Once the EOP.short_names are computed, we will also update the "short_name" attribute of each EOVariable

The product_type can be set at the creating of the EOProduct.

.. jupyter-execute::

    from eopf.product import EOProduct
    eop = EOProduct("ex_short_names", product_type="S03NATL0_")
    eop.short_names

The product_type can be set anytime after the creation of the EOProduct.

.. jupyter-execute::

    from eopf.product import EOProduct
    eop = EOProduct("ex_short_names")
    eop.short_names
    eop.product_type("S03NATL0_")
    eop.short_names

The user can provide a custom dictionary of short_names.

.. jupyter-execute::

    from eopf.product import EOProduct
    eop = EOProduct("ex_short_names")
    eop["group1/variable1"] = EOVariable("var1")
    eop["group2/variable2"] = EOVariable("var2")
    eop["group1/group3/variable3"] = EOVariable("var3")
    eop.tree()

At this point not short_names exist

.. jupyter-execute::

    eop.short_names

Set the short_names with custom dictionary

.. jupyter-execute::

    eop.short_names = {
        "v1": "group1/variable1",
        "v2": "group2/variable2",
        "v3": "group1/group3/variable3"
    }
    eop.short_names

User newly update short_names to access an EOVariable

.. jupyter-execute::

    eop.

The short_name attribute of each EOVariable is automatically updated/created when setting EOProduct short_names

.. jupyter-execute::

    eop.v1.attrs["short_name"]






| **Global Attributes**

An EOProduct can have attributes, exactly as for EOVariable and EOGroup, and they can easily be
defined in a similar way as the "product:type" attribute defined before via the attributes dictionary.

.. jupyter-execute::

    # The OLCI L1 product is supported by eopf-cpm,
    olci_l1.attrs["product:type"] = "S3_OL_1_EFR"
    olci_l1.attrs["bbox"] = [52.455, 3.16201, 39.5462, 23.1664]
    olci_l1.attrs["id"] = olci_l1.name.split('.zarr')[0]
    olci_l1

You can also retrieve the processing history in the attributes of the SAFE product using:

.. jupyter-execute::

    path_to_safe  = os.path.join(os.getcwd(), 'docs', \
    'source', '_data', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3')

    with EOSafeStore(url=path_to_safe).open(
        mode=OpeningMode.OPEN
    ) as st:
        new_eoproduct = st.load('S3B_OL_2_LFR_product')
        print(new_eoproduct.attrs['other_metadata']['history'])

Writing an EOProduct
--------------------
You can write an EOProduct in Zarr, NetCDF, CoG or in the SAFE original format. However there are some limitations :

+----------------------+------------------------------------------------------------------------------------------------------+
| Storage Format       | Known limitations                                                                                    |
+----------------------+------------------------------------------------------------------------------------------------------+
| Zarr                 | Output format will not be 100% compatible with zarr libraries as we use multiple folders hierarchy   |
+----------------------+------------------------------------------------------------------------------------------------------+
| NetCDF               | Netcdf doesn't have attributes so they are stored in a separate file                                 |
+----------------------+------------------------------------------------------------------------------------------------------+
| COG                  | TBD                                                                                                  |
+----------------------+------------------------------------------------------------------------------------------------------+
| SAFE original        | Best effort back-conversion, some format are not possible, might have missing information            |
+----------------------+------------------------------------------------------------------------------------------------------+

|br| **EOProduct writing:**

eopf-cpm provides the writing of your EOProduct on disk storage to a specific format (``netcdf``, ``cog``,...) by using the associated store
(``EONetCDFStore``, ``EOCoGStore``,...). When an EOProduct is written on disk storage, it will be compressed  in a certain way in order to
limit the amount of memory consumed (the compression can be different according to the format you want to use for writing your data).

Then, when you want to open/load again your written product, the latter will be decompressed, and a ``scaling and masking`` process
will be applied to recover the original uncompressed data. Please consult the :ref:`scale_mask` section to have more details on how
this process works.


To have an example of how to write your EOProduct, please consult section ``Write your new product on disk (zarr format)`` of the
:ref:`start-with-code` page.

.. _Common data model: https://docs.unidata.ucar.edu/netcdf-c/current/netcdf_data_model.html
.. _SDE JupyterHub environment: https://jhub.eopf.copernicus.eu/hub/user-redirect/lab/tree/shared/cpm/notebooks/eoproduct.ipynb
.. _CDM: https://docs.unidata.ucar.edu/netcdf-java/5.3/userguide/common_data_model_overview.html

.. |br| raw:: html

      <br>
