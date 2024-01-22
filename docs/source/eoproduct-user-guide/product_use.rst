HOW TO USE AN EOPRODUCT
=======================

.. spelling:word-list::

    meteo

.. jupyter-execute::
    :hide-output:
    :hide-code:

    import numpy as np
    import os
    from pathlib import Path
    from eopf.config import EOConfiguration

    test_data_folder = (Path(os.getcwd()) / "tests" / "data" ).absolute()
    print(test_data_folder)
    conf = EOConfiguration()
    conf.load_file(str(test_data_folder / "config" / "eopf.toml"))
    conf.register_requested_parameter("logging_folder", str(test_data_folder / "logging"))



.. hint::
    You can learn how to use an EOProduct by running the notebook
    `EOProduct creation example  <https://gitlab.eopf.copernicus.eu/cpm/cpm-notebooks/-/blob/main/eoproduct_creation.ipynb?ref_type=heads>`_

Open an external product
------------------------
An external product is a product not in EOProduct format. For example it is a S2 MSI L1C SAFE product.

For now, the store has to be manually selected and only :py:class:`~eopf.store.safe.EOSafeStore` is available for external SAFE products.

| **External product opening**

.. jupyter-execute::

    # The first thing to do is importing the Store
    from eopf.store.safe import EOSafeStore
    from eopf.product import EOProduct
    # Open a product
    input_product = "<somewhere>/S2A_MSIL1C_20220314T092031_N0400_R093_T35VPH_20220314T093837.SAFE"
    eoproduct_l1c = EOProduct("S2A_MSIL1C_20220314T092031_N0400_R093_T35VPH_20220314T093837", storage_driver=EOSafeStore, url=input_product)
    eoproduct_l1c


Open an EOProduct
------------------
The use of the "open" function from EOProduct instead of the one from the store enables EOProduct functionalities.
Indeed, EOProduct:open calls store open and then set up the attributes and the product type needed for the retrieval with the short_name.



Create an EOProduct from scratch
--------------------------------
Creating an EOProduct is very simple, just instantiate the :py:class:`~eopf.product.eo_product.EOProduct` class and add the groups and subgroups that form the structure of the product, then fill these groups with variables.

Let's create an example of an OLCI L1 product with the same top level structure shown before.

| **EOProduct instance**

.. jupyter-execute::

    # The first thing to do is importing the EOProduct module
    from eopf.product import EOProduct
    # Create an EOProduct
    # give a name to the EOProduct to be created , the only mondatory field.
    name = "S3OL1EFR_20221005T144345_0119_073_247_LN1_O_NR"
    olci_l1 = EOProduct(name = name)
    olci_l1

| **Adding Groups**

.. jupyter-execute::

    # Create a top level common structure by adding
    # measurements, coordinates, quality and conditions groups to our product
    olci_l1.add_group('measurements')
    olci_l1.add_group('coordinates')
    olci_l1.add_group('quality')
    #olci_l1.add_group('conditions')

    # Adding subgroups by providing paths
    # adding sub-groups image and orphans to the measurements group
    olci_l1.add_group('measurements/image')
    olci_l1.add_group('measurements/orphans')
    # addi sub-groups image_grid and tiepoint_grid to the coordinates group
    olci_l1.add_group('coordinates/image_grid')
    olci_l1.add_group('coordinates/tiepoint_grid')
    #adding a group with its subgroup at the same time by providing a path
    olci_l1.add_group('conditions/geometry')
    olci_l1

| **Fill groups with variables**

.. jupyter-execute::

    # Adding some variables to the image group
    import numpy as np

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
    oa01_radiance = olci_l1.add_variable("measurements/image/oa01_radiance", data = data, attrs = attrs,dims=dims)
    oa01_radiance


| **EOVariable chunking**

Dask uses chunks of data to split the workload among workers. The chunksize is then use to define the size of the chunks

.. hint::
    If no chunksize has been specified while creating the variable then the dask default one will be used.

.. jupyter-execute::

    # Set the variable's chunksize to be used while storing the product
    chunks = (200,1024)
    oa01_radiance.chunk(chunks)
    oa01_radiance


| **EOVariable coordinates**

The group coordinates is so called because all its variables can be associated to the other EOProduct variables as coordinates thus allowing a fast indexing and alignment based on the labels, this is done automatically by checking the dimension names

.. jupyter-execute::

    # Let's add some coordinate variables to be associated to our newly created oa01_radiance variable.
    import numpy as np
    nx, ny = (1024,1024)
    lon = np.linspace(0, 90, nx)
    lat = np.linspace(0, 70, ny)
    lon, lat = np.meshgrid(lon, lat)

    olci_l1.add_variable('coordinates/image_grid/latitude',data=lat,dims=('rows','columns')) # dimensions names are the same as for oa01_radiance
    olci_l1.add_variable('coordinates/image_grid/longitude',data=lon,dims=('rows','columns'))
    # check if lat/lon coordinates are now linked to the oa01_radiance variable
    print(f"oa01_radiance.coordinates :\n\t {oa01_radiance.coordinates_dict}" )
    # create a new variable with the same shape as oa01_radiance but with different dimensions names
    oa02_radiance = olci_l1.add_variable("measurements/image/oa02_radiance", data = data, attrs = attrs)
    print(f"\noa02_radiance.coordinates :\n\t {oa02_radiance.coordinates_dict}" )
    # check it by exploring the olci_l1 product tree
    olci_l1



.. jupyter-execute::

    #let's assign the right dimensions names to the oa02_radiance variable
    oa02_radiance.assign_dims(('rows','columns'))
    #check if lat/lon are now becoming coordinates of oa02_radiance
    print(f"oa02_radiance.coordinates :\n\t {oa02_radiance.coordinates_dict}" )

| **Adding/Retrieving EOVariables using short_names**
.. _product_use:


The EOPF-CPM framework has a mechanism based on short names that makes it easy to retrieve and write EOProduct variables.
This mechanism works thanks to the system of configuration files defining the EOProducts structures,
each EOProduct tagged with its STAC attribute "eopf:type" has its own structure with groups, subgroups and the variables definitions,
so the short names are introduced like keywords to facilitate referencing paths towards these variables.

.. jupyter-execute::

    from eopf.product import EOVariable
    # The OLCI L1 product is supported by EOPF-CPM,
    # so we can provide a product type and start using the short name facility.
    olci_l1.attrs["eopf:type"] = "S3_OL_1_EFR"
    # adding a new variable using short_names
    olci_l1['oa03_radiance'] = EOVariable('oa03_radiance' , data = data, dims = ('rows','columns'))
    olci_l1

| **Global Attributes**

An EOProduct can have attributes, exactly as for EOVariable and EOGroup, and they can easily be
defined in a similar way as the "eopf:type" attribute defined before via the attributes dictionary.

.. jupyter-execute::

    from eopf.product import EOVariable
    # The OLCI L1 product is supported by EOPF-CPM,
    olci_l1.attrs["eopf:type"] = "S3_OL_1_EFR"
    olci_l1.attrs["bbox"] = [52.455, 3.16201, 39.5462, 23.1664]
    olci_l1.attrs["id"] = olci_l1.name.split('.zarr')[0]
    olci_l1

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

| **EOProduct writing**

Depending on the store the '_FillValue','add_offset','scale_factor','valid_max' and 'valid_min' will be applied
using the :py:function:`~eopf.product.utils.apply_mask_and_scale`. Zarr store and NetCdf stores does it,
SafeStorr is depending on the mapping
(see https://cfconventions.org/Data/cf-conventions/cf-conventions-1.10/cf-conventions.html)

.. jupyter-execute::

    # The first thing to do is importing the desired Store
    from eopf.store.zarr import EOZarrStore
    # write an EOProduct in zarr format
    try:
        # Associate a store to the eoproduct
        with olci_l1.open(storage_driver=EOZarrStore, url="test.zarr", mode=eopf.common.constants.OpeningMode.CREATE):
            # Actually write the product to the store
            olci_l1.write()
            # the product will be automatically closed as it is a context manager
            # but you can manually do olci_l1.close()
    except Exception as e:
        print(f"Can't write {e}")


.. _Common data model: https://docs.unidata.ucar.edu/netcdf-c/current/netcdf_data_model.html
.. _SDE JupyterHub environment: https://jhub.eopf.copernicus.eu/hub/user-redirect/lab/tree/shared/cpm/notebooks/eoproduct.ipynb
.. _CDM: https://docs.unidata.ucar.edu/netcdf-java/5.3/userguide/common_data_model_overview.html
