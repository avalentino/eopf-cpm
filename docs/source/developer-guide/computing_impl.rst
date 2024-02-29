.. _computing_impl:

How to develop and orchestrate a new processor based on eopf-cpm ?
==================================================================

Here's a reminder of the structure of a processor:

.. figure:: ../_static/processor_architecture.png
    :width: 500
    :height: 400
    :align: center
    :alt: eopf.product module

    Architecture of an eopf-cpm processor

The main steps to build a processor are:

#. Definition of the main components of a processor
#. Create a new :py:class:`~eopf.product.eo_product.EOProduct`
#. Create the structure of your processor
#. Create your processing units and processing steps
#. Launch your new processor
#. Orchestrate your processor with the ``triggering`` functionality

.. note::

    You can access the complete code presented in this section in the notebook:
    ``<eopf_cpm_install_folder>/docs/source/_notebooks/simple_processor_example.ipynb``

Definition of the main components of a processor
------------------------------------------------

We introduce distinct concepts, :py:class:`~eopf.computing.abstract.EOProcessingStep` and
:py:class:`~eopf.computing.abstract.EOProcessingUnit`, that are used in different processing levels:



* :py:class:`~eopf.computing.abstract.EOProcessingStep`:

  class providing a simple interface to write low-level algorithm (working with
  :py:class:`~numpy.ndarray`) being part of a processor. A processing step can tak one or many numpy arrays in input and provide
  one output. The content of the algorithm has to be define in  the :py:meth:`~eopf.computing.abstract.EOProcessingStep.apply` method of the
  processing step.
  The :py:meth:`~eopf.computing.abstract.EOProcessingStep.apply` method is meant to be compatible with the Dask
  `map_blocks  <https://docs.dask.org/en/stable/generated/dask.array.map_blocks.html>`_ and
  `map_overlap <https://docs.dask.org/en/latest/generated/dask.array.map_overlap.html>`_ functions (that you can use in an
  :py:class:`~eopf.computing.abstract.EOProcessingUnit`) for easier integration  if needed but some algorithms might not be Dask
  compatible by essence. If an overlap is needed it is the caller that is in charge of defining it and to provide the overlap
  information as arguments (kwargs)

  .. note::

      Algorithms defined in a processing step should not be tied to Dask and should be executed in standalone without any additional
      context.


* :py:class:`~eopf.computing.abstract.EOProcessingUnit`:

  this interfaces is in charge of taking one/multiple EOProduct in input and
  generate an updated version of this product in output. To do so, a processing unit can be composed with one or many
  :py:class:`~eopf.computing.abstract.EOProcessingStep` implementing specific algorithms.
  The :py:class:`~eopf.computing.abstract.EOProcessingUnit` can make use of Dask to orchestrate the computation but it is not
  mandatory: using Dask is up to the developer choices and aims.
  Please note that the input EOProduct will contain Dask Arrays as variables and a call of the Dask
  `compute <https://docs.dask.org/en/latest/generated/dask.array.Array.compute.html>`_ method is needed
  to launch Dask computations and get get variables as numpy arrays.

  An :py:class:`~eopf.computing.abstract.EOProcessingUnit` can also be used to check an output product validity: to do this,
  you can use the :py:meth:`~eopf.computing.abstract.EOProcessingUnit.run_validating` method which checks if the product
  contains the required EOgroups: an exception is raised if it is not the case.
  You can also overload the :py:meth:`~eopf.computing.abstract.EOProcessingUnit.validate_output_products` if you want to perform specific
  checks on your products (e.g. if you want to check that certain attributes are present in your product).

Now that the main concepts are defined, let's start to implement our processor !


.. note::

   You can access the complete code of this section in the folder
   ``EOPF_CPM_FOLDER/docs/source/_scripts_and_notebooks/simple_processor_example.py``

Create a new :py:class:`~eopf.product.eo_product.EOProduct`
-----------------------------------------------------------

We first create a new :py:class:`~eopf.product.eo_product.EOProduct`, add some groups (such as the group ``measurement``)
and then add variables inside these groups. Here we added the variables ``sensor1`` and ``sensor2`` inside the group ``measurement``:
These :py:class:`~eopf.product.eo_variable.EOVariable` are 2-dimensional Dask arrays that will be used inside your future processor.

- First, you need to import all necessary libraries to build your processor:

  .. jupyter-execute::

      import os
      import os.path as osp

      # The first thing to do is importing the desired Store
      from eopf.store.zarr import EOZarrStore
      import eopf.common.constants

      from typing import Any, Dict, Optional, cast
      import dask.array as da
      import numpy as np
      import collections

      # EOPF libraries
      from eopf.product.eo_product import EOGroup, EOProduct
      from eopf.product.eo_variable import EOVariable
      from eopf.computing.abstract import ADF, EOProcessingUnit
      from eopf.logging import EOLogging

      from eopf.computing.abstract import EOProcessingStep
      from eopf.product.utils.utils import copy_variable

- Now let's create our new :py:class:`~eopf.product.eo_product.EOProduct`:

  .. jupyter-execute::

      # Create a new EOProduct
      # Create an EOProduct and give it a name
      name = "eoproduct.zarr"
      # Create product, strict will create all mandatory group for a valid EOProduct according to the PDFS
      new_eoproduct = EOProduct(name = name, strict = True)

      # Add variable inside the group(s)
      new_eoproduct['measurements/image/oa1_radiance'] = EOVariable('oa1_radiance',data=da.from_array(np.random.randint(0,65535,(1024,1024))))
      new_eoproduct['measurements/orphans/orphans_oa01_radiance'] = EOVariable('orphans_oa01_radiance',data = da.from_array(np.random.randint(0,65535,(1024,1024))))

      # Create two  EOvariables (Dask arrays) that will be used inside the processor
      new_eoproduct['measurements/image/sensor1'] = EOVariable('sensor1',data = da.from_array(np.random.randint(0,100,(1024,1024))))
      new_eoproduct['measurements/image/sensor2'] = EOVariable('sensor2',data = da.from_array(np.random.randint(0,100,(1024,1024))))

      # Check if your new product is valid (it should be the case if it contains the necessary groups)
      new_eoproduct.is_valid()

  .. note::

     - If you need more details on how to create and use your :py:class:`~eopf.product.eo_product.EOProduct`, please read the
       :ref:`start-with-code` section and the EOProduct user guide.
     - You can check if your :py:class:`~eopf.product.eo_product.EOProduct` is valid using method
       :py:meth:`~eopf.product.eo_product.EOProduct.is_valid`

- Once our product is created, let's write it on disk:

  .. jupyter-execute::

      # Write the input product on disk on zarr format
      # EDIT THE FOLLOWING PATH
      PATH_TO_WRITE_YOUR_PRODUCT  = osp.abspath(os.path.join(os.getcwd(), 'docs', 'build'))
      # write an EOProduct in zarr format
      # Edit url with an existing path to make it work
      # Edit the opening mode
      with new_eoproduct.open(
          storage_driver=EOZarrStore,
          url= osp.join(PATH_TO_WRITE_YOUR_PRODUCT, "new_zarr_product.zarr"),
          mode=eopf.common.constants.OpeningMode.CREATE_OVERWRITE
      ):
          # Actually write the product to the store
          new_eoproduct.write()
          # the product will be automatically closed as it is a context manager
          # but you can manually use new_eoproduct.close()


Create the structure of your processor
---------------------------------------

Let's imagine you want to implement a very simple processor with the following structure:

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
        self._log.info("Starting your new processor")
        pass

  The ``run`` method will be responsible for calling both processing units.

  .. note::

     On any part of your processor, you can get your logger that you have previously defined in your eopf-cpm logging
     configuration (see :ref:`logging`). On the snippet above, we defined our logger in the ``__init__()`` method of the
     current class.


Create your processing units and processing steps
-------------------------------------------------

- You can now build your first processing unit to rechunk all EOVariables from our input EOProduct. In the same way as we created
  our processor, implement a new class that inherits from :py:class:`~eopf.computing.abstract.EOProcessingUnit` and containing a
  method ``run``. Inside this method we can call the function that will implement the rechunking:

  .. note::

     It is important to specify that your processing unit must implement the abstract ``run`` method from the abstract class
     :py:class:`~eopf.computing.abstract.EOProcessingUnit`, and thus use the corresponding arguments from this method.


  .. jupyter-execute::

      # Implementation of the processing units
      class RechunkingUnit(EOProcessingUnit):
          """Processing unit responsible of re-chunking all EOProduct variables"""
          def run(
              self,
              inputs: dict[str, EOProduct],
              adfs: Optional[dict[str, ADF]] = None,
              **kwargs: Any,
              )-> dict[str, EOProduct]:

              try:
                  eoproduct = inputs['l1']
                  chunks = kwargs.get("chunks", None)

              except KeyError as e:
                  raise TypeError(f"Missing parameter: {e}")

              return {'l1_rechunked': self.rechunk_all_variables(eoproduct, chunks)}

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
|

- Then, you can build the second processing unit that will be used to add two EOVariables.

  If you wish to implement an algorithm that you want to reuse in several processors, then you can implement
  a class that inherits from the class :py:class:`~eopf.computing.abstract.EOProcessingStep`. This allows to compartmentalize a
  specific algorithm from the rest of the processor and thus to provide modular building blocks for the various processing stages.

  Let's implement an example of a simple processing step (inside our processing unit) that will add two EOVariables from our input
  EOProduct:

  .. jupyter-execute::

      # Implementation of the processing steps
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
          def run(
              self,
              inputs: dict[str, EOProduct],
              adfs: Optional[dict[str, ADF]] = None,
              **kwargs: Any,
              )-> dict[str, EOProduct]:

              try:
                  my_eoproduct = inputs['l1_rechunked']

              except KeyError as e:
                  raise TypeError(f"Missing parameter: {e}")

              # Get the variables we want to use for the computation
              sensor1_data =  cast(da.Array,my_eoproduct.measurements.image.sensor1.data)
              sensor2_data =  cast(da.Array,my_eoproduct.measurements.image.sensor2.data)

              # Instanciate your processing step
              process_variable_step = ProcessVariablesStep()
              final_data = da.map_blocks(process_variable_step.apply, sensor1_data, sensor2_data, dtype=np.dtype("int16")).compute()
              # Creation of the output product for this processing unit
              result = EOProduct("my_eoproduct_after_processvariable_unit")

              measurements = result["measurements"] = EOGroup()
              image = result["measurements/image"] = EOGroup()
              coordinates = result["coordinates"] = EOGroup()

              # Copy measurements from sensor1 and sensor2
              copy_variable(my_eoproduct.measurements.image.sensor1, image, name="sensor1")  # type: ignore
              copy_variable(my_eoproduct.measurements.image.sensor2, image, name="sensor2")  # type: ignore

              # Add a new variable for the new processed data
              result.measurements.image['final_sensor'] = EOVariable('', data=final_data)

              return {'l1_sum_data': result}

  |br| Here are the main steps of this processing unit:

  * Extract the variables you want to use for the computation
  * Instantiate your processing step
  * Use the Dask `map_blocks  <https://docs.dask.org/en/stable/generated/dask.array.map_blocks.html>`_ method which
    will allow to map the function across all blocks of a Dask array and thus to parallelize the processing.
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

          def run(
              self,
              inputs: dict[str, EOProduct],
              adfs: Optional[dict[str, ADF]] = None,
              **kwargs: Any,
              )-> dict[str, EOProduct]:

              try:
                  new_eoproduct = inputs['l1']
                  chunks = kwargs.get("chunks", None)
                  context = kwargs.get("context", {})  # NOQA

              except KeyError as e:
                  raise TypeError(f"Missing parameter: {e}")

              # Processing unit 1: we apply a data rechunking
              rechunking_unit = RechunkingUnit()
              rechunked_data = rechunking_unit.run(inputs=inputs,adfs=None,chunks=chunks)

              # Processing unit 2: Add two EOVariables together
              process_variable_unit = ProcessVariablesUnit()
              final_data = process_variable_unit.run(inputs=rechunked_data)
              return final_data

  The structure of your processor is ready: let's now launch it !

Launch your new processor
-------------------------

All that's left to do is to instantiate your processsor and call the ``run`` method specifying your input
:py:class:`~eopf.product.eo_product.EOProduct` and the new chunk size you want to apply.

.. jupyter-execute::

    # Instantiate and run your new processor
    processor = MyNewProcessor()
    chunks = {'dim_0':10,'dim_1' : -1}
    final_product = processor.run(inputs={'l1':new_eoproduct}, adfs=None, chunks=chunks)
    final_product['l1_sum_data']

|

Once the processor stopped, you can navigate in the output product and check that each
:py:class:`~eopf.product.eo_variable.EOVariable` has been rechunked (click on the ``data`` section of each variable), and that a new variable
``final_sensor`` (being the sum of variables ``sensor1`` and ``sensor2``) has been created in the ``measurements`` group.

Your first processor is now working !

The next step is to orchestrate your new processor using the eopf-cpm :ref:`triggering <triggering-usage>` functionality.



Orchestrate your processing units
---------------------------------

There are two ways to launch your processor:

- First you can launch your processor using Python code, as we have seen above. In this case, you have to create an encompassing
  :py:class:`~eopf.computing.abstract.EOProcessingUnit` object that will call the different
  :py:class:`~eopf.computing.abstract.EOProcessingUnit` that we created before (the first processing unit to rechunk data and the
  second one to sum two variables from the input product). Please consult the previous section to launch the processor with this method.

- The second way to launch your processor is by using a triggering file that allows to orchestrate the different processing units:
  in this file you have to specify information such as the path to your input and output data, and you can then define the workflow
  with the chaining of your :py:class:`~eopf.computing.abstract.EOProcessingUnit`. You can find below an example of a Python
  dictionary that is used to build the triggering file for the Sentinel-2 MSI prototype:

  .. code-block:: python

        import json

        # Test triggering

        job_order_dict = {
            "workflow": {
                "module": "s2_msi_l1",
                "processing_unit": "MSIS2L1Processor",
                "name": "MSIS2L1Processor",
                "inputs": [
                    "PDI_MSI_S2_L1A"
                ],
                "parameters": {
                    "path_to_gipps" : "/path/to/folder/GIPP/"
                }
            },
            "I/O": {
                "modification_mode": "newproduct",
                "inputs_products": [
                    {
                        "id": "PDI_MSI_S2_L1A",
                        "path": "/path/to/PDI_MSI_S2_L1A.zarr",
                        "store_type": "zarr",
                        "store_params": {}
                    }
                ],
                "output_product": {
                    "id": "output",
                    "path": "/path/to/your/output_product.zarr",
                    "store_type": "zarr",
                    "store_params": {}
                }
            }
        }

      with open("/path/to/write/your/joborder_s2_msi.json", "w") as outfile:
          json.dump(job_order_dict, outfile)

  When your json payload file is generated, you can launch your processor with the triggering file using the following command:

  .. code-block:: bash

     eopf trigger local joborder_s2_msi.json

  The use of the triggering functionality allows to simplify the chaining of the different
  elements of your processor. If you want more details on how to edit and use a triggering file, please consult section
  :ref:`triggering <triggering-usage>`


Examples
--------

Please find below two examples of processors:

* `S2 MSI L1 processor example`_
* `S3 OLCI L2 processor example`_

.. _S2 MSI L1 processor example: https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example
.. _S3 OLCI L2 processor example: https://proc-examples.pages.eopf.copernicus.eu/s3-olci-l2-example/

.. |br| raw:: html

      <br>
