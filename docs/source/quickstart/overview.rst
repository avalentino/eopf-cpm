.. _overview:


##################
What is eopf-cpm ?
##################

The **EOPF Core Python Modules (eopf-cpm)** is a Python library that provides all necessary tools to build satellite image
processors: its first aim was to re-engineer the Level-0, Level-1 and Level-2 processors for instruments on-board of the Copernicus
Sentinel-1, Sentinel-2, Sentinel-3 (Land) missions it but will then be extended to other missions/products. This library makes it possible to implement the different
processors in an homogeneous way, using generic structures (classes) that are used to represent products (data from satellites), to build the
various blocks of a processor,.... Thus, this library allows the user to easily manipulate products and to implement and launch
processors for these products.

To better understand how eopf-cpm works, let's look at the following diagram showing the overall eopf-cpm architecture:

.. figure:: ../_static/cpm_global_architecture.png
    :width: 600
    :height: 850
    :align: center
    :alt: eopf.product module

    eopf-cpm global architecture

Let' look at the main parts of eopf-cpm described in this diagram:

Input data
""""""""""

If you want to start from a legacy or non-eoproduct (eopf-cpm homogeneous format for a product) data, you have to
provide two kinds of inputs in eopf-cpm:

* **The legacy (SAFE) data:** raw format of a product sent by one of the Sentinel-1, 2 or 3 satellite. Once provided in input of eopf-cpm,
  this format will be converted to a new format called :py:class:`~eopf.product.eo_product.EOProduct`
* **Mapping files:** these files are the link between the legacy/old format and the new one for our product: it mainly allows to do the mapping between
  variables of the old product and variables of the new one.


EOPF product (:py:class:`~eopf.product.eo_product.EOProduct`)
"""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""

Generic class that defines a common and standardized architecture for
all legacy Copernicus products. An EOProduct is composed of metadata, EOGroups (measurements, conditions and quality) and
:py:class:`~eopf.product.eo_variable.EOVariable` that are used to store the various satellite data. This generic product representation
is compatible with the UNIDATA CDM model. This class have many features including:

* Writing an EOProduct to different external representations, formats and file systems.
* Reading an EOProduct from different external representations including the legacy file format (mostly SAFE).

EOPF container (:py:class:`~eopf.product.eo_container.EOContainer`)
""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""

Dict-like container for EOProducts with dedicated attributes. Allows to store multiple EOProduct in a single structure.
Can only be written to zarr. Zarr representation of an EOContainer is compatible with EOProduct, thus it can be opened
as an EOProduct even thought it will not be valid against PDFS.
EOContainer will copy the attributes of the first product added to it if no attributes have been set before.
Only EOProduct of the same type are allowed in a container.
A container can be recognized by the attributes "stac_discovery/properties/eopf:category=eocontainer".
If this attributes is not present the file is considered an EOProduct.



Stores (:py:mod:`eopf.store`) and accessors (:py:mod:`eopf.accessor`)
"""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""

Provides convenience functions for reading and writing of new structured :py:class:`~eopf.product.eo_product.EOProduct`. For example, an
`eopf.accessor` object can be used to read a variable from a specific file (on a legacy product), and it is then used by an EOStore that will
collect all necessary attributes/variables to write an EOProduct. You can see below a diagram showing the links between products and stores:

.. figure:: ../_static/eoproduct_module.png
  :width: 700
  :align: center
  :alt: eopf.product module

  eopf.product module

Currently these stores are implemented within the CPM:

* SafeStore : generic store to open external/legacy product by using a json mapping file
* ZarrStore : Store to read and write EOProduct to zarr file format

We also have these accessors:

* GribAccessor : to extract data as EOVariable from a grib data file
* MemMapAccessors : Accessors to extract data from binary files organized in packets ( ISP files for example)
* NetCDFAccessors: Accessors to extract data from NetCDF files
* RasterioAccessor: Accessors to extract data from any image file handled by rasterio ( tiff, JP2)
* XmlAccessors : Various XML accessors to extract xml attributes or arrays into CPM structures
* ZarrAccessor : Extract zarr elements to EOGroup/EOVariable. Redundant with EOZarrStore
* Miscellaneous: Accessors to do miscalleneous operations such as convert filename to an EOVariable attributes etc


EOPF computing (:py:mod:`eopf.computing`)
"""""""""""""""""""""""""""""""""""""""""

Homogeneous API allowing to build a processor with its different components: a processor can
be composed of one or several processing units (:py:class:`~eopf.computing.abstract.EOProcessingUnit`, represents an entire part of a processor)
which can themselves be broken down into processing steps (:py:class:`~eopf.computing.abstract.EOProcessingStep`, represents a specific
algorithm that is used at a certain point in the processor).
Each processor takes one or several EOProduct in input and produces one or several EOProducts in output.


EOPF triggering (:py:mod:`eopf.triggering`)
"""""""""""""""""""""""""""""""""""""""""""

The triggering feature is the entry point for the user to launch a processor: it allows you
to define the workflow to launch a processor such as defining your inputs, adding your eopf-cpm configuration (technical parameters, logging,
...),  chaining the different blocks of your processor together, and finally launching your processor.

.. figure:: ../_static/eopf_triggering_module.png
  :width: 700
  :align: center
  :alt: eopf.triggering module

  eopf.triggering module

Conveniences features
"""""""""""""""""""""

Various features used for the implementation of the processors. It includes:

- **Configuration** (:py:class:`~eopf.config.config.EOConfiguration`): allows to define your eopf-cpm configuration parameters

- **Common utils** (:py:mod:`eopf.common`): provides a filesystem manager for different file formats with for example path management on the s3
  bucket,...

- **Logging** (:py:mod:`eopf.logging`): allows to configure in one file a log format for specific functionalities of the cpm (e.g you can define
  one log format for Dask processes, one for the processors, etc). eopf-cpm logging also allows to easily manage log levels.

- **Tracing** (:py:mod:`eopf.tracing`): the tracing functionality provides the progress of a task by displaying its percentage of completion.
  It also provides entry points for Prometheus which is a tool for monitoring the progress of a Dask process.

- **Quality Control** (:py:mod:`eopf.qualitycontrol`): provides a generic :py:class:`~eopf.qualitycontrol.eo_qc_processor.EOQCProcessor` that allows applying a
  series of quality control checks on the re-engineered processor’s output products.

  .. figure:: ../_static/eopf_qc_module.png
    :width: 700
    :align: center
    :alt: eopf.qualitycontrol module

- **Distributed and parallel computing based on Dask**: features allowing to use Dask in order to parallelize computations at different levels
  of a processor (for example parallelization can be made on one specific algorithm in a processing step or it can also be done at a higher level by
  computing several processing units in parallel).

|

Let's now see a typical workflow using these components (steps shown in red on the first diagram):

- The user first provides the input product he wants to use (e.g. Sentinel 2 MSI product)

- He then uses the right store to transform load his input product in eopf-cpm as an EOProduct. The store will use a mapping file
  in order to map old variables into new ones that will be used in the new product format. Thanks to the mapping file, the store will
  then call the right accessors to get all necessary variables from different file formats (``zarr``, ``cog``, ``netcdf``,...).

- Once all necessary accessors have been called, the store generates an :py:class:`~eopf.product.eo_product.EOProduct` which can be
  structured in groups themselves composed of variables. The user can then apply basic computation on his new product using for example
  `numpy  <https://numpy.org/>`_, plot some variables,...

- The user can now put his product in input of a processor, for example to obtain an l1-level output product from an l0-level input product:
  the processor chains many processing units which can themselves be structured in one or several processing steps.
  The user can use a triggering file in order to launch a processor.
  What's more, during its processing, the processor will achieve computations on the input product using Dask
  parallelization features and will output a processed :py:class:`~eopf.product.eo_product.EOProduct`.

- Finally, the user can analyze/plot data from the new processed product and then save it in memory, again using a store object.

|

Now that you have an overview of eopf-cpm main features let's install the tool and start to use it !


.. |br| raw:: html

      <br>
