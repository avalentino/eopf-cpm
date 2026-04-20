.. _product_description:


WHAT IS A DATATREE EOPRODUCT ?
===============================


The purpose of the DataTree with specific EOProduct constraints is to provide a data interface that can be used to
represent in an homogeneous way, the Copernicus Sentinel-1, Sentinel-2 and Sentinel-3 (Land) missions products and more to come:
it is a new harmonized data model for the Copernicus products.

Using Xaraay DataTree and CPM tools allows you to manipulate a product in different ways: you can load a Copernicus
product, modify this product (for instance by applying an EOProcessor on this product), store in parallel products from/to multiple
storage systems (S3, POSIX …) and using different storage formats (``Zarr``, ``NetCDF4/HDF5``, Cloud Optimised ``GeoTIFF``, ``SAFE``).

.. note::

   The main storage format supported by products is the ``Zarr`` format, however since we rely on xarray some products also support ``NetCDF/HDF5`` and
   ``COG`` format:
   Please consult section  :ref:`supported_formats` to access the list of supported formats for each product type.


Structure of a Datatree EOProduct
---------------------------------

There is no longer a provided ``EOProduct`` class as CPM V3 now relies on
native ``xarray.DataTree`` objects. However, CPM still enforces a
standard hierarchy of groups and sub-groups to harmonise products.

The following UML diagram shows the relationships between the three main components forming this new structure.

.. figure:: ../_static/v3_datatree_product_model.png
  :width: 600
  :align: center
  :alt: DataTree product model

  CPM V3 DataTree product model

Thanks to this new structure, the EOPF Sentinel level-0/1/2 products now share the same following top-level structure:

.. figure:: ../_static/top_level_structure.png
  :width: 300
  :align: center
  :alt: Top level common structure

  Top-level DataTree groups common to Sentinel Level-0/1/2 EOProduct types

Each group either contains product type-specific sub-groups or product type-specific data variables.
What's more, coordinates associated to a given variable are located near this variable.

Let's see what is the role of each of these three top-level groups:

**measurements node:** |br|
this DataTree node contains variables for the sensed data. This group can contain subgroups,
in particular if there are primary measurements and orphans (e.g. data in the overlapping area of optical detectors
where one is primary and the other is orphan), or if there are different grids.

**quality node:** |br|
this DataTree node contains variables with quality flags and information that help to filter measurements.
Again, this group can contain subgroups, e.g. in case of different grids.

**conditions node:**  |br|
this DataTree node contains variables that describe the measurement conditions. These conditions may be
geometric (angles), meteorological (pressure, wind, etc.), and instrumental (detectors, clock, …). This group can contain
subgroups (geometry, meteo, instrument) for the different conditions.

In addition to these three top-level nodes, a DataTree EOProduct also has attributes:

**Product attributes:** the root DataTree comes with global **attributes**.
There are three kinds of attributes:

- stac_discovery metadata: metadata following the STAC standard
- other_metadata: metadata that are specific to each product type
- processing_history: metadata which contains the history of all computations previously applied
  to the product.

.. _Common data model: https://docs.unidata.ucar.edu/netcdf-c/current/netcdf_data_model.html
.. _SDE JupyterHub environment: https://jhub.eopf.copernicus.eu/hub/user-redirect/lab/tree/shared/cpm/notebooks/eoproduct.ipynb
.. _CDM: https://docs.unidata.ucar.edu/netcdf-java/5.3/userguide/common_data_model_overview.html

.. |br| raw:: html

      <br>
