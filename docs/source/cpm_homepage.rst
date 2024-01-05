.. _cpm-homepage:

####################################################################
EOPF CPM: Earth Observation Platform framework for python developers
####################################################################


What is EOPF-CPM ?
==================

The **EOPF Core Python Modules (EOPF-CPM)** is python package gathering the best-in-class open-source python modules in
a harmonized framework intended for the development of image processors. Particularly the re-engineering of the
operational Level-0, Level-1 and Level-2 processors for the instruments on-board of the Copernicus Sentinel-1, Sentinel-2, Sentinel-3 (Land) missions.
It is providing features such as:

   * A generic product representation EOProduct compatible with the UNIDATA CDM model with utilities library allowing:
            * Writing an EOProduct to different external representations, formats and file systems.
            * Reading an EOProduct from different external representations including the legacy file format (mostly SAFE).
   * Distributed and parallel computing based on dask.
   * Logging and tracing tools.
   * Processors triggering and workflows definition.

To better understand how the eopf cpm works, let's look at the following schematic diagram of the overall CPM architecture:

.. figure:: _static/cpm_global_architecture.png
    :width: 800
    :height: 1000
    :align: center
    :alt: eopf.product module

    EOPF CPM global architecture


On this diagram, we can see that CPM is structured in different parts:
   * EOPF store/accessors: Stores and accessors are Python object allowing to read data from specific type of products. 
      For instance the EOSafeStore and EOSafeAccessor Python classes allow to read SAFE products (which corresponds to the legacy 
      data format for Earth Observation products).
   * EOPF product (EOProduct): Python class representing the new format for Earth Observation products. The aim of this class is
     to create a common  format for all types of sentinel 1, 2 and 3 products.
   * EOPF computing: This part of the CPM allows to create and launch a processor with an EOProduct as input. 
   * Conveniences features: different features that are used for the implementation of the processors.


There are two main types of cpm user: developpers and scientists.
To better understand the CPM workflow, let's present two main scenario examples linked linled to both kinds of users.


Examples of scenarios
====================

* 1 - Example of a scenario for a developer
   As a developper, let's imagine that you want to implement a new processor for a new kind of Earth Observation product
   coming from Sentinel 3 satellite. In this case you will proceed with the following steps:
   
   - First you have to convert the legacy product to the new format 'EOProduct' . To do this, you have to generate a 
     mapping (json) file. This mapping file will allow to link the legacy product data with the new EOPF format you wish to create.
   
   - Once the mapping file has been created, the developper can create a 'Store' object (linked to an accessor) in order to read
     data from the legacy product. The strore will call the accessor that will read the created mapping file in order to access 
     the data.
   
   - Then, the developper creates an EOProduct and fill it with the data coming from the legacy input product thanks to the 
     stores/accessor (for example a given attribute of a sentinel 3 olci product will be put in an EOvariable of the 
     'measurement' EOGroup in the new EOProduct). 
   
   - Once the EOProduct have been created and filled, the developper create a processor in order to generate an L1 product 
     from the input L0 product. The EOProcessor is composed of several EOProcessingUnits which are themselves composed of EOProcessingStep
     which contain a specific processing (e.g. radiometric correction)


* 1 - Example of a scenario for a scientist



For a concrete example of processor implementation, you can access and run the s2 msi L1 and s3 olci L2 prototypes.


Table of contents
=================
.. toctree::
   :maxdepth: 2
   :caption: For EOPF CPM contributors
   
   Quickstart <new/quickstart>
   Installation  <installation>
   Troubleshooting <new/troubleshooting>
