.. _product_description:


WHAT IS AN EOPRODUCT ?
======================


The purpose of the :py:class:`~eopf.product.eo_product.EOProduct` class is to provide a generic data interface that can be used to
represent in an homogeneous way  the Copernicus Sentinel-1, Sentinel-2 and Sentinel-3 (Land) missions products: it is a new
harmonized data model for the Copernicus products.

An :py:class:`~eopf.product.eo_product.EOProduct` allows you to manipulate a product in different ways: you can load a Copernicus
product, modify this product (for instance by applying an EOProcessor on this product), store in parallel products from/to multiple
storage systems (S3, POSIX …) and using different storage formats (``Zarr``, ``NetCDF4/HDF5``, Cloud Optimised ``GeoTIFF``, ``SAFE``).

.. note::

   The main storage format supported by products is the ``Zarr`` format, however some products also support ``NetCDF/HDF5`` and
   ``COG`` format:
   Please consult section  :ref:`supported_formats` to access the list of supported formats for each product.


Structure of an :py:class:`~eopf.product.eo_product.EOProduct`
---------------------------------------------------------------

:py:class:`~eopf.product.eo_product.EOProduct` is structured in a hierarchy of
groups and sub-groups (:py:class:`~eopf.product.EOGroup`) which can contain variables
(:py:class:`~eopf.product.eo_variable.EOVariable`)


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
What's more, coordinates associated to a given variable are located near this variable.

Let's see what is the role of each of these three top-level groups:

**EOGroup measurements:** |br|
this EOGroup contains variables for the sensed data. This group can contain subgroups,
in particular if there are primary measurements and orphans (e.g. data in the overlapping area of optical detectors
where one is primary and the other is orphan), or if there are different grids.

**EOGroup quality:** |br|
this EOGroup contains variables with flags and quality information that help to filter measurements.
Again, this group can contain subgroups, e.g. in case of different grids.

**EOGroup conditions:**  |br|
this EOGroup contains variables that describe the measurement conditions. These conditions may be
geometric (angles), meteorological (pressure, wind, etc.), and instrumental (detectors, clock, …). This group can contain
subgroups (geometry, meteo, instrument) for the different conditions.

In addition to the three groups, an EOProduct also has attributes:

**Product attributes:** an EOProduct comes also with global **attributes**. There are two kinds
There are three kinds of attributes:

- stac_discovery metadata: metadata following the STAC standard
- other_metadata: metadata that are specific to each product. It contains in particular the ``processing_history`` attribute
  which contains the history of all computations previously applied to the product.

.. _Common data model: https://docs.unidata.ucar.edu/netcdf-c/current/netcdf_data_model.html
.. _SDE JupyterHub environment: https://jhub.eopf.copernicus.eu/hub/user-redirect/lab/tree/shared/cpm/notebooks/eoproduct.ipynb
.. _CDM: https://docs.unidata.ucar.edu/netcdf-java/5.3/userguide/common_data_model_overview.html

.. |br| raw:: html

      <br>
