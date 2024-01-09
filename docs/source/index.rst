.. _cpm-homepage:

####################################################################
EOPF CPM: Earth Observation Platform framework for python developers
####################################################################

The **EOPF Core Python Modules (EOPF-CPM)** is python package gathering the best-in-class open-source python modules in
a harmonized framework intended for the development of image processors. Particularly the re-engineering of the operational 
Level-0, Level-1 and Level-2 processors for the instruments on-board of the Copernicus Sentinel-1, Sentinel-2, Sentinel-3 
(Land) missions. It is providing features such as:

* A generic product representation EOProduct compatible with the UNIDATA CDM model with utilities library allowing:
  - Writing an EOProduct to different external representations, formats and file systems.
  - Reading an EOProduct from different external representations including the legacy file format (mostly SAFE).
* Distributed and parallel computing based on dask.
* Logging and tracing tools.
* Processors triggering and workflows definition.


To better understand how EOPF-CPM works, let's look at the following schematic diagram of the overall CPM architecture:

.. figure:: _static/cpm_global_architecture.png
    :width: 800
    :height: 1000
    :align: center
    :alt: eopf.product module

    EOPF CPM global architecture

On this diagram, we can see that CPM is structured in different parts:
   * **EOPF store/accessors:** Stores and accessors are Python object allowing to read data from specific type of products. 
     For instance the EOSafeStore and EOSafeAccessor Python classes allow to read SAFE products (which corresponds to the legacy 
     data format for Earth Observation products).
   * **EOPF product (EOProduct):** Python class representing the new format for Earth Observation products. The aim of this class is
     to create a common  format for all types of sentinel 1, 2 and 3 products.
   * **EOPF computing:** This part of the CPM allows to create and launch a processor with an EOProduct as input. An EO
   * **Conveniences features:** different features that are used for the implementation of the processors. It includes:
     - **Common utils:** Tool to provide a filesystem manager for different file formats with path management on the s3 bucket,...
     - **EOPF logging:** Allows to configure in one file a log format for specific functionalities of the cpm (e.g one log format 
     for Dask processes, one for the processors, etc). EOPF logging also allows to easily manage log levels.
     - **EOPF configuration:**
     - **Quality control:**
     - **Parallelization with Dask:**

There are two main types of cpm user: **developpers** and **scientists**.
To better understand the CPM workflow, let's present two main scenario examples linked linled to both kinds of users.


Examples of scenarios
====================

* 1 - Example of a scenario for a developer
   As a developper, let's imagine that you want to implement a processor for a Sentinel-3 Earth Obseration product. 
   In this case the developer can proceed with the following steps:
   
   - First you have to convert the legacy product to the new format 'EOProduct'. To do this, you have to generate a 
     mapping (json) file. This mapping allows to create the bound between the attributes of the legacy product  
     and those of the new EOProduct you wish to create.
   
   - Once the mapping file has been created, the developper can create a 'Store' object (linked to an accessor) in order to read
     data from the legacy product. The store uses the accessor in order to access the data thanks to the mapping file.
   
   - Then, the developper creates an EOProduct and fill it with the data coming from the legacy input product thanks to the 
     Store object (for example a given attribute of a Sentinel-3 olci product will be put in an EOvariable of the 
     'measurement' EOGroup in the new EOProduct). 
   
   - Once the EOProduct is created and filled, the developper creates a processor in order to generate an L1-level product 
     from the input L0-level product. The EOProcessor is composed of several EOProcessingUnits which are themselves structured into several 
     EOProcessingStep which contain a specific processing (for instance cross-talk or dark signal correction radiometric corrections).
     
   - Finally, he can use the triggering functionality by creating a json file which defines how to orchestrate the EOProcessingUnit to call.
     This file is then used to launch the processor.


* 2 - Example of a scenario for a scientist
   EOPF-CPM platform allows scientist to launch existing or to test customized processors on different kinds of products.
   Let's imagine you want to change an existing processor and to test different kinds of radiometric corrections on a Sentinel-2 MSI
   optical image for example. In this case, the scientist can proceed with the following steps:

   - First, he can manipulate some EOProducts, generate a subsets of this EOProduct if he only needs to work on a specific EOGroup or 
     EOVariable and apply some processings using standard libraries like numpy. 
   
   - He can also launch the existing processors on his EOProduct using the triggering functionality.
   
   - The scientist now wants to create a custom s2 MSI EOproduct. He has to generate a mapping file configured to extract only measurements he needs from the 
     legacy product. He can then create an EOProduct and fill it thanks to a Store object.
  
   - Once the EOProduct is created, he can use an existing processor and try to change/add/remove some processing units or processing steps.


For a concrete example of processor implementation, you can access and run the s2 MSI L1 and s3 OLCI L2 prototypes on the following links:

- **S2-MSI-L1 processor prototype**: `S2-MSI-L1  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_ (compatible with eopf-cpm 1.4.0)
- **S3-OLCI-L2 processor prototype**: `S3-OLCI-L2 <https://gitlab.eopf.copernicus.eu/proc-examples/s3-olci-l2-example/>`_ (compatible with eopf-cpm 1.4.0)


Table of contents
=================
.. toctree::
   :maxdepth: 3
   :caption: For users
   
   index_old <index_old>
   Glossary <new/glossary>
   Quickstart <new/quickstart>
   Installation <installation>
   Dask Configuration <dask>
   Exceptions/Warnings <exceptions>
   EOProduct User Guide <eoproduct-user-guide/index>
   EOProcessors Orchestration Guide <orchestration-guide/index>
   Developer Guide <developer-guide/index>
   Troubleshooting <new/troubleshooting>
   API Reference <api/eopf>
   Design Justification File <djf>
   Software Reuse File <srf>
   Software Release Note <srn>