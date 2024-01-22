.. _computing_impl:


-> TODO à ajouter:
 Recommandation: processing step cloisonne algo précis -> comme ça peut petre utilisé dans d'autres processors -> interface générique

-> TODO: expliquer quand créer une EOProcessingUnit et une EOProcessingStep -> EOProcessingStep a deja des contraintes Dask imposées
    (qui varie selon les spécifications des processeurs) ->  if the user wants to implement a specific algorithm which can be used 
    in several processors, he can create an EOProcessingStep object in which he can put his processing -> permet de compartimenter +
    modularité

How to develop a new processor based on CPM
===========================================

Here's a reminder of the structure of a processor:

.. figure:: ../_static/processor_architecture.png
    :width: 500
    :height: 400
    :align: center
    :alt: eopf.product module

    Architecture of an EOPF-CPM processor

The main steps to build a processor are:

#. Definition of the main components of a processor
#. Create a new :py:class:`~eopf.product.eo_product.EOProduct`
#. Create the structure of your processor
#. Create your processing units and processing steps
#. Launch your new processor
#. Orchestrate your processor with the ``triggering`` functionnality

.. note::
    
    You can access the complete code presented in this section in the notebook:
    ``<eopf_cpm_install_folder>/docs/source/_notebooks/simple_processor_example.ipynb``

Definition of the main components of a processor
------------------------------------------------

We introduce distinct concept, processing steps and processing units, that are used in different processing levels.

* :py:class:`~eopf.computing.abstract.EOProcessingStep`: provide a simple interface to write low level algorithm to work with :py:class:`~numpy.ndarray`
* :py:class:`~eopf.computing.abstract.EOProcessingUnit`: are related to product level to create partial and/or complete product
  by using one or multiple :py:class:`~eopf.computing.abstract.EOProcessingStep`. Output product validity can also be performed at the same time.

** Generic Abstract EOProcessingStep: **

This interfaces is meant to be used to implement algorithms working on one or any numpy arrays in input and provide one output.
These algorithm should not be tied to dask and should be able to be executed in standalone without any additional context.

The apply signature is meant to be compatible with the map_block and map_overlap functions of dask for easier integration if needed
but some algorithms might not be dask compatible by essence.

If an overlap is needed it is the caller that is in charge of defining it and to provides the informations of the overlap in the arguments (kwargs)

** Generic Abstract EOProcessingUnit: **

This interfaces is in charge of taking one/multiple EOProduct in input and generate an updated version in output.

To do so it can use one or many EOProcessingStep implementing specific algorithms.

The EOProcessingUnit can make use of Dask to orchestrate the computation but it is not mandatory, it is up to the
developer choices and aims.
But please note that the input EOProduct will contains Dask Arrays as variables and a call of the Dask ``compute``methode is needed 
to launch Dask computations and get get variables as numpy arrays.


Now that the main concepts are defined, let's start to implement our processor !


Create a new :py:class:`~eopf.product.eo_product.EOProduct`
-----------------------------------------------------------

We first create a new :py:class:`~eopf.product.eo_product.EOProduct`, add some groups (such as the group ``measurement``)
and then add variables inside these groups. Here we added the variables ``sensor1`` and ``sensor2`` inside the group ``measurement``:
These :py:class:`~eopf.product.eo_variable.EOVariable` are 2-dimensional Dask arrays that will be used inside your future processor.
   
- First, you need to import all necessary libraries to build your processor:
  
  .. jupyter-execute::
      
     from typing import Any, Dict, Optional, cast
     import dask.array as da
     import numpy as np
     import collections

     # EOPF libraries
     from eopf.product.eo_product import EOProduct
     from eopf.product.eo_variable import EOVariable
     from eopf.computing.abstract import EOProcessingUnit
     from eopf.logging import EOLogging

     from eopf.computing.abstract import EOProcessingStep
     from eopf.product.utils.utils import copy_variable, copy_group, copy_attrs

- Now let's create our new :py:class:`~eopf.product.eo_product.EOProduct`:

  .. jupyter-execute::

    # Create a new EOProduct

    # Create an EOProduct and give it a name
    name = "eoproduct.zarr"
    new_eoproduct = EOProduct(name = name)

    # Add mandatory groups and subgroups (if necessary) to this empty product (measurements and coordinates)
    new_eoproduct.add_group('measurements')
    new_eoproduct.add_group('measurements/image')
    new_eoproduct.add_group('coordinates')

    # Add variable inside the group(s)
    new_eoproduct.add_variable('measurements/image/oa1_radiance',data = da.from_array(np.random.randint(0,65535,(1024,1024))))
    new_eoproduct.add_variable('measurements/orphans/orphans_oa01_radiance',data = da.from_array(np.random.randint(0,65535,(1024,1024))))

    # Create two  EOvariables (Dask arrays) that will be used inside the processor 
    new_eoproduct.add_variable('measurements/image/sensor1',data = da.from_array(np.random.randint(0,100,(1024,1024))))
    new_eoproduct.add_variable('measurements/image/sensor2',data = da.from_array(np.random.randint(0,100,(1024,1024))))

    # Check if your new product is valid (it should be the case if it contains the necessary groups)
    new_eoproduct.is_valid()

  .. note::

     - If you need more details on how to create and use your :py:class:`~eopf.product.eo_product.EOProduct`, please read the 
       :ref:`start-with-code` section.
     - You can check if your :py:class:`~eopf.product.eo_product.EOProduct` is valid using method 
       :py:meth:`~eopf.product.eo_product.EOProduct.is_valid`


Create the structure of your processor
---------------------------------------

Let's imagine that we want to implement a very simple processor with the following structure:

.. figure:: ../_static/simple_processor_example.png
    :width: 500
    :height: 150
    :align: center
    :alt: eopf.product module

    Example of a basic processor

This processor is composed of two simple processing units:

- A first one aiming to rechunk all the EOVariables of the input product.
- A second one composed of an EOProcessing step that will do a basic computation: add two EOVariables

The goal is to obtain in output of the processor a new EOProduct with all its variables rechunked and with a new EOVariable
corresponding to the sum of two input EOVariables.

- Let's create the main structure of your processor. To do this, implement a class that inherits from  
  :py:class:`~eopf.computing.abstract.EOProcessingUnit`. This class can be used both to create a processing unit 
  but also to encompass an entire processor:

  .. jupyter-execute::
     
     # Structure of the processor
     class MyNewProcessor(EOProcessingUnit):
      def __init__(self):
          # Get a logger from your logging configuration
          self._log = EOLogging().get_logger(name="proto_s3_olci")

      def run(self, new_eoproduct: EOProduct, chunks, context: Dict[str, Any] = {}) -> EOProduct:
        # Implement the content of your processor
        pass

  The ``run`` method will be responsible for calling both processing units.

  .. note::
     
     On any part of your processor, you can get your logger that you have previously defined in your eopf-cpm logging 
     configuration (see :ref:`logging`). On the snippet above, we defined our logger in the ``__init__()`` method of the
     current class.


Create your processing units and processing steps
-------------------------------------------------

- You can now build your first processing unit to rechunk all EOVariables from our input EOProduct. In the same way as we created 
  our processor, implement a new class that unherits from :py:class:`~eopf.computing.abstract.EOProcessingUnit` and containing a 
  run method ``run``. Inside this method we can call the function that will implement the rechunking:
  
  .. jupyter-execute::
     
     class EORechunkingUnit(EOProcessingUnit):
      """Processing unit responsible of re-chunking all EOProduct variables"""
      def run(self, eoproduct: EOProduct, chunks: Dict) -> EOProduct:  # type: ignore
          return self.rechunk_all_variables(eoproduct, chunks)
      
      def rechunk_all_variables(self, my_eoproduct: EOProduct, chunks: Dict) -> EOProduct:  # type: ignore
          """
          re-chunk all variables of a given EOProduct using the new dimensions provided within chunks dict.
          """
          # loop over all groups of the eocontainer
          for _, group in my_eoproduct.groups:
              # do the same thing for all sub-groups
              self.rechunk_all_variables(group, chunks)
              # re-chunk all concerned variables
              for _, var in group.variables:
                  new_chunks = {}
                  for dim, chunk in chunks.items():
                      if dim in var.dims:
                          new_chunks[dim] = chunk
                  # re-chunk the variable
                  if len(new_chunks) > 0:
                      var.chunk(new_chunks)

          return my_eoproduct

- Then, you can build the second processing unit that will be used to add two EOVariables. 

  If you wish to implement an algorithm that you want to reuse in several processors, then you can implement 
  a class that inherits from the class :py:class:`~eopf.computing.abstract.EOProcessingStep`. This allows to compartmentalize a specific algorithm 
  from the rest of the processor and thus to provides modular building blocks for the various processing stages.
  It will also allows to use of a specific Dask treatment for this algorithm.

  Let's implement an exemple of a simple processing step (inside our processing unit) that will add two EOVariables from our input EOProduct:

  .. jupyter-execute::

      class ProcessVariablesStep(EOProcessingStep):
          def __init__(self):
              # Apply your eopf-cpm logging configuration if necessary
              self._log = EOLogging().get_logger(name="proto_s3_olci")
          
          def apply(self, sensor1:np.ndarray, sensor2:np.ndarray) -> np.ndarray:  # type: ignore
              """
              Here we implement avery basic computation as an exemple: both sensor values are added together
              """
              result = sensor1 + sensor2
              return result


  Let's now define the processing unit that will use the processing step:

  .. jupyter-execute::
      
     class ProcessVariablesUnit(EOProcessingUnit):
        """
        Processing unit responsible of perform a computation on two EOVariables
        """   
        def run(self, my_eoproduct: EOProduct) -> EOProduct:  # type: ignore
            
            # Get the variables we want to use for the computation
            sensor1_data =  cast(da.Array,my_eoproduct.measurements.image.sensor1.data)
            sensor2_data =  cast(da.Array,my_eoproduct.measurements.image.sensor2.data)
            process_variable_step = ProcessVariablesStep()
            final_data = da.map_blocks(process_variable_step.apply, sensor1_data, sensor2_data, dtype=np.dtype("int16")).compute()

            # Creation of the output product for this processing unit
            result = EOProduct("my_eoproduct_after_processvariable_unit")
            
            measurements = result.add_group("measurements")
            image = measurements.add_group("image")
            measurements = result.add_group("coordinates")
            
            # Copy measurements from sensor1 and sensor2
            copy_variable(my_eoproduct.measurements.image.sensor1, image, name="sensor1")  # type: ignore
            copy_variable(my_eoproduct.measurements.image.sensor2, image, name="sensor2")  # type: ignore

            # Add a new variable for the new processed data
            result.measurements.image.add_variable('final_sensor',data = final_data)
            
            return result

  In this processing unit, we: 

  * Extract the variables we want to use for the computation
  * Instanciate your processing step  
  * Use the Dask `map_blocks  <https://docs.dask.org/en/stable/generated/dask.array.map_blocks.html>`_ method which
    will allow to map the function accross all blocks of a Dask array and thus to parallelize the processing.
    In this Dask method, you have to specify the :py:class:`~eopf.computing.abstract.EOProcessingStep` object 
  * Create a new output EOProduct (you have to do this because you cannot make any changes directly on your input EOProduct)
    and fill it with the variables you want to use (including the new variable ``final_data`` returned by the Dask processing).
    You can also copy variables from the input product and paste it to your new product if necessary.
  * Return the resulting product

- You can now populate your main processor class by calling the various processing units you have just created:
  
  .. jupyter-execute::

     # Implementation of the processor
     class MyNewProcessor(EOProcessingUnit):
        def __init__(self):
            # Get a logger from your logging configuration
            self._log = EOLogging().get_logger(name="proto_s3_olci")

        def run(self, new_eoproduct: EOProduct, chunks, context: Dict[str, Any] = {}) -> EOProduct:
            
            # Processing unit 1: we apply a data rechunking
            rechunking_unit = EORechunkingUnit()
            rechunked_data = rechunking_unit.run(new_eoproduct, chunks)
            
            # Processing unit 2: Add two EOVariables together
            process_variable_unit = ProcessVariablesUnit()
            final_data = process_variable_unit.run(rechunked_data)
            return final_data
  
  
  The structure of your processor is ready: let's now launch it !


Launch your new processor
-------------------------

All that's left to do is to instanciate your processsor and call the ``run`` method specifying your input 
:py:class:`~eopf.product.eo_product.EOProduct` and the new chunk size you want to apply.

.. jupyter-execute::

   # Instanciate and run your new processor
   processor = MyNewProcessor()
   chunks = {'dim_0':10,'dim_1' : -1}
   final_product = processor.run(new_eoproduct, chunks)
   final_product

Once the processor stopped, you can naviguate in the output product and check that each 
:py:class:`~eopf.product.eo_variable.EOVariable` has been rechunked (click on the ``data`` section of each variable), and that a new variable 
``final_sensor`` (being the sum of variables ``sensor1`` and ``sensor2``) has been created in the ``measurements`` group.

Your first processor is now working !

The next step is to orchestrate your new processor using the eopf-cpm :ref:`triggering <triggering-usage>` functionality.


Examples
--------

Examples of processors are available in those projects:

* `S2 MSI L1 processor example`_
* `S3 OLCI L2 processor example`_

.. _S2 MSI L1 processor example: https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example
.. _S3 OLCI L2 processor example: https://proc-examples.pages.eopf.copernicus.eu/s3-olci-l2-example/
