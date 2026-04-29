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

.. figure:: ../_static/v3_cpm_global_architecture.png
    :width: 600
    :height: 850
    :align: center
    :alt: eopf.product module

    eopf-cpm global architecture in CPM V3

Let's look at the main parts of eopf-cpm described in this diagram:

Input data
""""""""""

If one wants to start from a legacy or non-eoproduct (eoproduct is eopf-cpm homogeneous formatted product based on Xarray DataTree) data, one has to
provide two kinds of inputs in eopf-cpm:

* **The legacy (SAFE) data:** European format of a product provided by one of the Sentinel-1, 2 or 3 missions. Once provided in input of eopf-cpm,
  this format is converted to an Xarray DataTree valid against EOProduct constraints
* **Mapping models:** these json files are the link between the legacy/old format and the new one for EOPF DataTree product: it mainly allows to do the mapping between
  variables of the old product and variables of the new one.


EOPF product concept
"""""""""""""""""""""

Generic concept that defines a common and standardized architecture for
all legacy Copernicus products. An EOProduct is an Xarray DataTree composed of tailored metadata, specific groups
(measurements, conditions and quality) and DataArrays that are used to store the various satellite data.
This generic product representations compatible with the UNIDATA CDM model.


CPM also provides:
* Helpers to read/write data on top of Xarray module.
* A CPM xarray extension to add functionality to the generic DataTree
* Reading a DataTree from different external representations including the legacy file format (mostly SAFE).
* A validation framework to validate the EOProduct PSFD constraints to make sure all output product are in line.


EOPF container concept
""""""""""""""""""""""""

A container is simply a DataTree containing multiple sub-containers
and/or sub-products. Its category is exposed through
``dtree.cpm.product_kind``.


Versioning
""""""""""

Each product or container has its own:

- ``product_type``
- ``processing_version`` represented in CPM runtime metadata as
  ``processing:version`` / ``dtree.cpm.processing_version``

This enables:

- traceability of generated products
- explicit compatibility with schemas, mappings and checklists
- reproducibility of historical processing chains
- controlled evolution of specifications over time

Example:

.. code-block:: python

    dtree.cpm.product_type = "S02MSIL1C"
    dtree.cpm.processing_version = "1.0.0"

Which maps to STAC metadata such as:

.. code-block:: json

    {
      "properties": {
        "product:type": "S02MSIL1C",
        "processing:version": "1.0.0"
      }
    }

``processing_version`` follows Semantic Versioning (SemVer) and represents
the version of the EOPF product specification implemented by the resource,
not the version of the source legacy product.


Processing software provenance
""""""""""""""""""""""""""""""

Products and containers should populate the ``processing:software`` STAC
property to describe the software components involved in generating the
resource.

This field provides processing provenance by listing the main software
building blocks and their versions, allowing users to understand how the
product was produced and to reproduce historical processing chains.

Typical entries may include:

- mission ground segment processors
- CPM version used to generate the EOProduct
- mapping model versions used during legacy conversion
- external scientific processors
- custom organizational processing modules

Example:

.. code-block:: json

    {
      "processing:software": {
        "sentinel-1 level-1": "2.0.1",
        "EOPF CPM": "3.0.0",
        "EOPF SLC mapping model": "1.0.0",
        "Atmospheric correction processor": "2.4.1"
      }
    }

Each value should use an explicit version identifier whenever available,
preferably Semantic Versioning for internally maintained software.


Reading and writing Datatree
"""""""""""""""""""""""""""""""""

To read a DataTree we provides a custom 'open_datatree' :py:func:`~eopf.store.reader_dispatcher.open_datatree`
function that will dispatch to CPM reader if possible.
If no custom reader matches or none is able to read the product it will fall back to  xarray open_datatree.

Same for writing we provide a 'write_datatree' :py:func:`~eopf.store.writer_dispatcher.write_datatree`
function that will be handled by a EOWriter :py:class:`~eopf.store.abstract.EOWriter`




Readers/Writers (:py:mod:`eopf.store`) and accessors (:py:mod:`eopf.accessor`)
"""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""

These are internal classes for reading and writing xarray pieces of data from external format. For example, an
`eopf.accessor` object can be used to read a variable from a specific file (on a legacy product), and it is then used by an EOReader that
collects all necessary attributes/variables to write a DataTree.
One can see below a diagram showing the CPM V3 relationship between
external representations, readers, canonical DataTrees and writers:

.. figure:: ../_static/v3_store_architecture.png
  :width: 700
  :align: center
  :alt: eopf.product module

  CPM V3 reader and writer architecture

Currently these readers are implemented within the CPM:

* EODataTreeSafeReader: generic reader used for external legacy products through mappings
* EODataTreeZarrReader: CPM wrapper around xarray Zarr reading

Writer:
* EODataTreeZarrWriter: CPM wrapper around xarray Zarr writing

CPM include also these accessors:

* GribAccessor : Accessor to extract data as EOVariables from a grib data file
* MemMapAccessors : Accessors to extract data from binary files organised in packets (ISP files for example)
* NetCDFAccessors: Accessors to extract data from NetCDF files
* RasterioAccessor: Accessors to extract data from any image file managed by rasterio (tiff, JP2)
* XmlAccessors : Various XML accessors to extract xml attributes or arrays into CPM structures
* ZarrAccessor : Extract zarr elements to DataSet/DataArray. Redundant with EODataTreeStore
* Miscellaneous: Accessors to do miscellaneous operations such as convert filename to an EOVariable attribute etc


EOPF computing (:py:mod:`eopf.computing`)
"""""""""""""""""""""""""""""""""""""""""

Homogeneous API allowing to build a processor with its different components: a processor can
be composed of one or several processing units (:py:class:`~eopf.computing.abstract.EOProcessingUnit`, represents an entire part of a processor).
Each processor takes one or several DataTrees in input and produces one or several DataTrees in output.
It include options to validate the conformity of the output products with the EOProducts constraints.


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

  .. mermaid::

     flowchart LR
         product["Input DataTree"]
         proc["EOQCProcessor"]
         repo["EOQCConfigRepository"]
         cfg["Checklist JSON<br/>inspection config"]
         checks["Generic and product-specific<br/>QC checks"]
         quality["quality node attrs"]
         report["JSON QC report"]

         cfg --> repo --> proc
         product --> proc --> checks
         checks --> quality
         checks --> report

- **Distributed and parallel computing based on Dask** (:py:mod:`eopf.dask_utils`) :  features allowing to use Dask in order to parallelize computations at different levels
  of a processor (for example parallelization can be made on one specific algorithm in a processing step or it can also be done at a higher level by
  computing several processing units in parallel).

|

Let's now see a typical workflow using these components (steps shown in red on the first diagram):

- The user first provides the input product to be used (e.g. Sentinel-2 MSI product)

- It then uses the Safe reader to load its input product in eopf-cpm as a DataTree. The store uses a mapping file
  in order to map old variables into new ones that are used in the new product format. Thanks to the mapping file, the store
  then calls the right accessors to get all necessary variables from different file formats (``zarr``, ``cog``, ``netcdf``,...).

- Once all necessary accessors have been called, the store generates a DataTree which can be
  structured in groups themselves composed of variables. The user can then apply basic computation on its new product using for example
  `numpy  <https://numpy.org/>`_, plot some variables,...

- The user can now put its product in input of a processor, for example to obtain a level-1 output product from a level-0 input product:
  the processor chains many processing units which can themselves be structured in one or several processing steps.
  The user can use a triggering file in order to launch a processor.
  Furthermore, during its process, the processor achieves computations on the input product using Dask
  parallelization features and outputs a processed DataTree valid with the PSFD EOProduct constraints.

- Finally, the user can analyze/plot data from the new processed product and then save it in memory, again using a store object.

|

Now that you have an overview of eopf-cpm main features, let's install the tool and start to use it !


.. |br| raw:: html

      <br>
