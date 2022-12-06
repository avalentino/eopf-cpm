
HOW TO USE AN EOPRODUCT
=======================

.. jupyter-execute::
    :hide-output:
    :hide-code:

    import numpy as np

The purpose of the EOProduct class is to provide a homogenous access interface 
to the Copernicus Sentinel-1, Sentinel-2, Sentinel-3 (Land) missions products. It’s  allows, in combination with other CPM components, to load, update and 
store in parallel Copernicus products from/to multiple storage systems (S3, POSIX …) and using different formats 
(Zarr, NetCDF4/HDF5, Cloud Optimized GeoTIFF, SAFE).

.. warning::
    The main format supported by products is the Zarr format, 
    for Netcdf/HDF5 and COG, it will depend on the nature of the product.


.. hint::
    You can run a detailed notebook on how to use the EOProduct in the `SDE jupyterhub environment`_


EOGroups Top level structure
----------------------------

:py:class:`~eopf.product.core.eo_product.EOProduct` is the new harmonized data model; it is a container of EOVariables structured in a hierarchy of EOGroups and sub-groups.

The following UML diagram shows the relationships between the three main components forming this new structure. 

.. figure:: ../_static/eopf_product_model.png
  :width: 600
  :align: center
  :alt: EProduct data model

  EOProduct data model

Thanks to this new structure, the re-engineered Sentinel level-0/1/2 products now share the same following top level structure:

.. figure:: ../_static/top_level_structure.png
  :width: 300
  :align: center
  :alt: Top level common structure

  Top-level EOGroups common to all Sentinel Level-0/1/2 EOProducts

Each EOGroup either contains product type-specific sub-groups or product type-specific variables.

*   The **coordinates** EOGroup contains coordinate variables, i.e. latitude, longitude, y, x, altitude, 
    time if they exist. Coordinate variables are variables that provide location information to other grid variables 
    for shared dimensions. There can be subgroups if there are grids of different dimensions, 
    in particular for an image grid and a tie-point grid.
*	The **measurements** EOGroup contains variables for the sensed data. There may be subgroups, in particular if there are primary measurements and orphans (e.g. data in the overlapping area of optical detectors where one is primary and the other is orphan), or if there are different grids. 
*	The **quality** EOGroup contains variables with flags and quality information that help to filter measurements. Again, there can be subgroups, e.g. in case of different grids.
*	The **conditions** EOGroup contains variables that describe measurement conditions. These conditions may be geometric (angles), meteorological (pressure, wind, etc.), and instrumental (detectors, clock, …). There may be subgroups (geometry, meteo, instrument) for the different conditions.
*	An EOProduct comes also with global **attributes** which are discovery metadata following the STAC standard. 


Create an EOProduct
-------------------
Creating an EOProduct is very simple, just instantiate the :py:class:`~eopf.product.core.eo_product.EOProduct` class and add the groups and subgroups that form the structure of the product, then fill these groups with variables.

Let's create an example of an OLCI L1 product with the same top level structure shown before.

    | **EOProduct instance**

    .. jupyter-execute::

        # The first thing to do is importing the EOProduct module
        from eopf.product import EOProduct
        # Create an EOProduct
        # give a name to the EOProduct to be created , the only mondatory field.
        name = "S3OL1EFR_20221005T144345_0119_073_247_LN1_O_NR.zarr"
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
        attrs = { '_FillValue': 65535,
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
        print(f"oa01_radiance.coordinates :\n\t {oa01_radiance.coordinates}" )
        # create a new variable with the same shape as oa01_radiance but with different dimensions names 
        oa02_radiance = olci_l1.add_variable("measurements/image/oa02_radiance", data = data, attrs = attrs)
        print(f"\noa02_radiance.coordinates :\n\t {oa02_radiance.coordinates}" )
        # check it by exploring the olci_l1 product tree
        olci_l1

    | 

    .. jupyter-execute::

        #let's assign the right dimensions names to the oa02_radiance variable
        oa02_radiance.assign_dims(('rows','columns'))
        #check if lat/lon are now becoming coordinates of oa02_radiance
        print(f"oa02_radiance.coordinates :\n\t {oa02_radiance.coordinates}" )

    | **Adding EOVariables using short_names**

        The EOPF-CPM framework has a mechanism based on short names that makes it easy to retrieve and write EOProduct variables.
        This mechanism works thanks to the system of configuration files defining the EOProducts structures, 
        each EOProduct tagged with its :py:attr:`~eopf.product.core.eo_product.EOProduct.product_type` has its own structure with groups, subgroups and the variables definitions, 
        so the short names are introduced like keywords to facilitate referencing paths towards these variables.

    .. jupyter-execute::

        from eopf.product.core import EOVariable
        # The OLCI L1 product is supported by EOPF-CPM, 
        # so we can provide a product type and start using the short name facility.
        olci_l1.attrs["product_type"] = "S3_OL_1_EFR"
        # adding a new variable using short_names
        olci_l1['oa03_radiance'] = EOVariable('oa03_radiance' , data = data, dims = ('rows','columns'))
        olci_l1

    | **Global Attributes**

        An EOProduct can have attributes, exactly as for EOVariable and EOGroup, and they can easily be 
        defined in a similar way as the product_type attribute defined before via the attrs dictionary.

    .. jupyter-execute::

        from eopf.product.core import EOVariable
        # The OLCI L1 product is supported by EOPF-CPM, 
        olci_l1.attrs["product_type"] = "S3_OL_1_EFR"
        olci_l1.attrs["bbox"] = [52.455, 3.16201, 39.5462, 23.1664]
        olci_l1.attrs["id"] = olci_l1.name.split('.zarr')[0]
        olci_l1



.. _Common data model: https://docs.unidata.ucar.edu/netcdf-c/current/netcdf_data_model.html
.. _SDE jupyterhub environment: https://jhub.eopf.copernicus.eu/hub/user-redirect/lab/tree/shared/cpm/notebooks/eoproduct.ipynb
.. _CDM: https://docs.unidata.ucar.edu/netcdf-java/5.3/userguide/common_data_model_overview.html
