.. _overview:


##################
What is eopf-cpm ?
##################

The **EOPF Core Python Modules (eopf-cpm)** is a Python library that provides all necessary tools to build satellite data
processors: its first aim was to re-engineer the Level-0, Level-1 and Level-2 processors for instruments on board of the Copernicus
Sentinel-1, Sentinel-2, Sentinel-3 (Land) missions it but will then be extended to other missions/products. 
This library allows to implement the different
processors in an homogeneous way, using generic structures (classes) that are used to represent products 
(data from satellites), to build the
various blocks of a processor, etc. Also, this library allows the user to easily manipulate products and to implement and launch
processors for these products.

To better understand how eopf-cpm works, the following diagram shows the overall eopf-cpm architecture:

.. figure:: ../_static/cpm_global_architecture.png
    :width: 600
    :height: 850
    :align: center
    :alt: eopf.product module

    eopf-cpm global architecture

Let's look at the main parts of eopf-cpm described in this diagram:

Input data
""""""""""

If one wants to start from a legacy or non-eoproduct (eoproduct is eopf-cpm homogeneous formatted product) data, one has to
provide two kinds of inputs in eopf-cpm:

* **The legacy (SAFE) data:** european format of a product provided by one of the Sentinel-1, 2 or 3 missions. Once provided in input of eopf-cpm,
  this format is converted to a new format called :py:class:`~eopf.product.eo_product.EOProduct`
* **Mapping models:** these json files are the link between the legacy/old format and the new one for EOPF product: it mainly allows to do the mapping between
  variables of the old product and variables of the new one.


EOPF product (:py:class:`~eopf.product.eo_product.EOProduct`)
"""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""

Generic class that defines a common and standardized architecture for
all legacy Copernicus products. An EOProduct is composed of metadata, EOGroups (measurements, conditions and quality) and
:py:class:`~eopf.product.eo_variable.EOVariable` that are used to store the various satellite data. This generic product representation
is compatible with the UNIDATA CDM model. This class has many features including:

* Writing an EOProduct to different external representations, formats and file systems.
* Reading an EOProduct from different external representations including the legacy file format (mostly SAFE).


EOPF container (:py:class:`~eopf.product.eo_container.EOContainer`)
""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""

Dict-like container for EOProducts with dedicated attributes. Allows to store multiple EOProduct in a single structure.
Can only be written to zarr. Zarr representation of an EOContainer is compatible with EOProduct, thus it can be opened
as an EOProduct even thought it is not valid against PDFS.
A container can be recognized by the attribute "other_metadata/eopf_category=eocontainer".
If this attribute is not present the file is considered an EOProduct.



Stores (:py:mod:`eopf.store`) and accessors (:py:mod:`eopf.accessor`)
"""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""

Provides convenience functions for reading and writing of new structured :py:class:`~eopf.product.eo_product.EOProduct`. For example, an
`eopf.accessor` object can be used to read a variable from a specific file (on a legacy product), and it is then used by an EOStore that 
collects all necessary attributes/variables to write an EOProduct. One can see below a diagram showing the links between products and stores:

.. figure:: ../_static/eoproduct_module.png
  :width: 700
  :align: center
  :alt: eopf.product module

  eopf.product module

Currently these stores are implemented within the CPM:

* SafeStore : generic store to open external/legacy product by using a json mapping file
* ZarrStore : store to read and write EOProduct to zarr file format

CPM include also these accessors:

* GribAccessor : Accessor to extract data as EOVariables from a grib data file
* MemMapAccessors : Accessors to extract data from binary files organised in packets (ISP files for example)
* NetCDFAccessors: Accessors to extract data from NetCDF files
* RasterioAccessor: Accessors to extract data from any image file managed by rasterio (tiff, JP2)
* XmlAccessors : Various XML accessors to extract xml attributes or arrays into CPM structures
* ZarrAccessor : Extract zarr elements to EOGroup/EOVariable. Redundant with EOZarrStore
* Miscellaneous: Accessors to do miscellaneous operations such as convert filename to an EOVariable attribute etc


EOPF computing (:py:mod:`eopf.computing`)
"""""""""""""""""""""""""""""""""""""""""

Homogeneous API allowing to build a processor with its different components: a processor can
be composed of one or several processing units (:py:class:`~eopf.computing.abstract.EOProcessingUnit`, represents an entire part of a processor).
Each processor takes one or several EOProducts in input and produces one or several EOProducts in output.


EOPF triggering (:py:mod:`eopf.triggering`)
"""""""""""""""""""""""""""""""""""""""""""

The triggering feature is the entry point for the user to launch a processor: it allows 
to define the workflow to launch a processor such as defining the inputs, adding the eopf-cpm configuration (technical parameters, logging,
...), chaining the different blocks of the processor together, and finally launching the processor.

.. figure:: ../_static/eopf_triggering_module.png
  :width: 700
  :align: center
  :alt: eopf.triggering module

  eopf.triggering module

Conveniences features
"""""""""""""""""""""

Various features used for the implementation of the processors. This includes:

- **Configuration** (:py:class:`~eopf.config.config.EOConfiguration`): allows to define the eopf-cpm configuration parameters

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

- The user first provides the input product to be used (e.g. Sentinel-2 MSI product)

- It then uses the right store to transform load its input product in eopf-cpm as an EOProduct. The store uses a mapping file
  in order to map old variables into new ones that are used in the new product format. Thanks to the mapping file, the store 
  then calls the right accessors to get all necessary variables from different file formats (``zarr``, ``cog``, ``netcdf``,...).

- Once all necessary accessors have been called, the store generates an :py:class:`~eopf.product.eo_product.EOProduct` which can be
  structured in groups themselves composed of variables. The user can then apply basic computation on its new product using for example
  `numpy  <https://numpy.org/>`_, plot some variables,...

- The user can now put its product in input of a processor, for example to obtain a level-1 output product from a level-0 input product:
  the processor chains many processing units which can themselves be structured in one or several processing steps.
  The user can use a triggering file in order to launch a processor.
  Furthermore, during its process, the processor achieves computations on the input product using Dask
  parallelization features and outputs a processed :py:class:`~eopf.product.eo_product.EOProduct`.

- Finally, the user can analyze/plot data from the new processed product and then save it in memory, again using a store object.

|

Now that you have an overview of eopf-cpm main features, let's install the tool and start to use it !


.. |br| raw:: html

      <br>
