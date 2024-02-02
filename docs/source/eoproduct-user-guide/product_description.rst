.. _product_description:


WHAT IS AN EOPRODUCT
=======================

The purpose of the :py:class:`~eopf.product.eo_product.EOProduct` class is to provide a generic data interface.
It has been particularly used for the homogeneity of the Copernicus Sentinel-1, Sentinel-2
and Sentinel-3 (Land) missions products. It  allows, in combination with other eopf-cpm components, to load, update and
store in parallel products from/to multiple storage systems (S3, POSIX …) and using different storage formats
(``Zarr``, ``NetCDF4/HDF5``, Cloud Optimised ``GeoTIFF``, ``SAFE``).

.. note::

   The main storage format supported by products is the ``Zarr`` format, however some products also support ``NetCDF/HDF5`` and ``COG`` format:
   Please consult section  :ref:`supported_formats` to access the list of supported formats for each product.


Structurre of an :py:class:`~eopf.product.eo_product.EOProduct`
---------------------------------------------------------------

:py:class:`~eopf.product.eo_product.EOProduct` is the new harmonized data model; it is a container of
:py:class:`~eopf.product.eo_variable.EOVariable` structured in a hierarchy of EOGroups and sub-groups
(:py:class:`~eopf.product.eo_group.EOGroup`).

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


.. _Common data model: https://docs.unidata.ucar.edu/netcdf-c/current/netcdf_data_model.html
.. _SDE JupyterHub environment: https://jhub.eopf.copernicus.eu/hub/user-redirect/lab/tree/shared/cpm/notebooks/eoproduct.ipynb
.. _CDM: https://docs.unidata.ucar.edu/netcdf-java/5.3/userguide/common_data_model_overview.html
