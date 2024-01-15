.. _index:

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
* Distributed and parallel computing based on Dask.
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
  
* :py:mod:`eopf.product`: An EOPF product (EOProduct) is a class that defines a common and standardized architecture for all legacy 
   Copernicus products. An EOProduct is composed of metadata, EOGroups and EOVariables which contain the various product data. 
   These data can be read or written with EOStore objects.

.. figure:: _static/eoproduct_module.png
  :width: 700
  :align: center
  :alt: eopf.product module

  eopf.product module

* :py:mod:`eopf.store`: and :py:mod:`eopf.accessor`: Provides convenience functions for reading and writing of new structured
  :py:class:`~eopf.product.eo_product.EOProduct`. For example, an accessor object can be used to read a variable from a specific 
  file, and it is then used by an EOStore that will collect all necessary attributes/variables to write an EOProduct.

* :py:mod:`eopf.computing`: This part of the CPM allows to build a processor with its different components (:py:class:`~eopf.computing.abstract.EOProcessingUnit`, 
  :py:class:`~eopf.computing.abstract.EOProcessingStep`) and to run it with an EOProduct as input.

* :py:mod:`eopf.triggering`:
  Allows the definition of the processor workflow, set of processing units to be processed,
  as well as its triggering and the configurations needed by the processing units.

  .. figure:: _static/eopf_triggering_module.png
      :width: 700
      :align: center
      :alt: eopf.triggering module

      eopf.triggering module

* **Conveniences features:** different features that are used for the implementation of the processors. It includes:
  - :py:mod:`eopf.config`: allows to define configuration parameters to use eopf-cpm
  - :py:mod:`eopf.common`: Tool to provide a filesystem manager for different file formats with path management on the s3 bucket,...
  - :py:mod:`eopf.logging`: Allows to configure in one file a log format for specific functionalities of the cpm (e.g one 
    log format for Dask processes, one for the processors, etc). EOPF logging also allows to easily manage log levels.
  - :py:mod:`eopf.tracing`: the tracing functionnality provides the progress of a task by displaying its percentage of completion.
    It also provides entry points for Prometheus which is a monitoring tool that provides metrics for monitoring the progress of a Dask
    process.
  - :py:mod:`eopf.numerical`: Provides a set of helper functions for the image and signal processing.
  - :py:mod:`eopf.qualitycontrol`: Provides a generic EOQCProcessor that allows applying a series of quality control checks on the 
    re-engineered processor’s output products.

  .. figure:: _static/eopf_qc_module.png
    :width: 700
    :align: center
    :alt: eopf.qualitycontrol module

  - **Parallelization with Dask:** TODO

There are three main types of cpm user: **scientists**, **developpers** and **production service users for process orchestration**
To better understand the CPM workflow, let's present three main scenario examples linked to the different kinds of users.


Examples of scenarios
=====================


* 1 - Scenario example for a scientist 
   EOPF-CPM platform allows scientist to launch existing or to test customized processors on different kinds of products.
   Let's imagine you want to change an existing processor and to test different kinds of radiometric corrections on a Sentinel-2 MSI
   optical image for example. In this case, the scientist can proceed with the following steps:


   As a scientist, you want to create his own EOProduct and fill it with various sensor data that you need.
   
   - First create an EOProduct:

     .. jupyter-execute::

       # The first thing to do is to import the EOProduct module from eopf.product
       from eopf.product import EOProduct 
       import numpy as np

       # Create an EOProduct and give it a name
       name = "eoproduct.zarr"
       new_eoproduct = EOProduct(name = name)
   
   - Add some groups, subgroups and variables to your EOProduct:
     
     .. jupyter-execute::

      # Add mandatory groups to this empty product (measurements and coordinates)
      new_eoproduct.add_group('measurements')
      new_eoproduct.add_group('coordinates')
      new_eoproduct.add_group('measurements/orphans')

      # Add variable to the different groups
      new_eoproduct.add_variable('measurements/image/oa1_radiance',data = np.random.randint(0,65535,(1024,1024)))
      new_eoproduct.add_variable('measurements/orphans/orphans_oa01_radiance',data = np.random.randint(0,65535,(1024,1024)))

      # Check if your new product is valid (it should be the case if it contains the necessary groups)
      new_eoproduct.is_valid()
    
    - Access the structure of your entire product:
     
     .. jupyter-execute::
      
      new_eoproduct
   
   - Plot the new created variables:
     
     .. jupyter-execute::

      new_eoproduct['measurements/image/oa1_radiance'].plot()

   |

   Now, the scientist wants to open an existing SAFE legacy product and to visualize its data:

   - First read a SAFE legacy product:
   
     .. code-block:: python

      from eopf.product import EOProduct
      from eopf.store.safe import EOSafeStore
      
      # Define the path to your product
      olci_path = "/home/jovyan/shared/data_legacy/S3A_OL_2_LFR____20220513T003547_20220513T003847_20220513T023845_0179_085_159_2520_PS1_O_NR_002.SEN3"
      olci_eop = EOProduct("olci_product", storage_driver=EOSafeStore, url=olci_path)

      with olci_eop.open():
        olci_eop.load()
        olci_eop.tree()
  
   - Choose a variable in the EOProduct and plot it:
    
     .. code-block:: python

      # choose a variable in the EOProduct
        total_columnar_water_vapour = olci_eop.conditions.meteo['total_columnar_water_vapour']

      # plot the chosen variable
      total_columnar_water_vapour.plot(levels=10, cmap="YlGnBu")
      plt.title("Up left area of total atmospheric water vapour")
      plt.ylabel("y (along track axis)")
      plt.xlabel("x (across track axis)")
      plt.xlim(0, 50)
      plt.ylim(0, 1000)
      plt.draw()



   - First, he can manipulate some EOProducts, generate a subsets of this EOProduct if he only needs to work on a specific EOGroup or 
     EOVariable and apply some processings using standard libraries like numpy. 
   
   - He can also launch the existing processors on his EOProduct using the triggering functionality.
   
   - The scientist now wants to create a custom s2 MSI EOproduct. He has to generate a mapping file configured to extract only measurements he needs from the 
     legacy product. He can then create an EOProduct and fill it thanks to a Store object.
  
   - Once the EOProduct is created, he can use an existing processor and try to change/add/remove some processing units or processing steps.


* 2 - Scenario example for a developer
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


* 3 - Scenario example for a processor orchestration user
    In thiis case, let's imagine that you want to create a whole processor and orchastrate its different components:

    - Create the different Processing units of your processors
    - Create or open an EOProduct
    - Get the Auxiliary Data Files (ADF) linked to this EOProduct
    - Create and fill the triggering json file
    - Launch the the processor with the triggering file
    - TODO 


The :ref:`eoproduct-user-guide` aims to get you using eopf EOProducts productively as quickly as possible.
It is designed as an entry point for new users, and it provided an introduction to eopf cpm main concepts.

The :ref:`developer-guide` describe how to start and develop ``eopf`` processor or plugins.

If you are a contributor to this project, please read :ref:`contributing-guide` before starting.


For a concrete example of processor implementation, you can access and run the s2 MSI L1 and s3 OLCI L2 prototypes on the following links:

- **S2-MSI-L1 processor prototype**: `S2-MSI-L1  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_ (**caution:** to launch with eopf-cpm 1.4.0)
- **S3-OLCI-L2 processor prototype**: `S3-OLCI-L2 <https://gitlab.eopf.copernicus.eu/proc-examples/s3-olci-l2-example/>`_ (**caution:** to launch with eopf-cpm 1.4.0)


Table of contents
=================
.. toctree::
   :maxdepth: 3
   :caption: For users
   
   index_old <index_old>
   Quickstart <quickstart>
   Dask Configuration <dask>
   Exceptions/Warnings <exceptions>
   EOProduct User Guide <eoproduct-user-guide/index>
   Developer Guide <developer-guide/index>
   Processor orchestration guide <processor-orchestration-guide/index>
   API Reference <api/eopf>
   Product Structure and Format Definition <PSFDjan2024>
   Troubleshooting <troubleshooting>
   Design Justification File <djf>
   Software Reuse File <srf>
   Software Release Note <srn>

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: For EOPF CPM contributors

   Contributing Guide <contributing>

License
-------

EOPF CPM is available under the open source `Apache License`__.

