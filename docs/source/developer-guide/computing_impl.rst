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

#. Define the main components of the processor
#. Create a new :py:class:`~eopf.product.eo_product.EOProduct`
#. Create the structure of the processor
#. Create the processing units and processing steps
#. Launch the new processor
#. Orchestrate the processor with the ``triggering`` functionality
#. (Optional) Provide the tasktable description for external users to integrate it

.. note::

    One can access the complete code presented in this section in the notebook:
    ``<eopf_cpm_install_folder>/docs/source/_notebooks/simple_processor_example.ipynb``

Definition of the main components of a processor
------------------------------------------------

EOPF-CPM provide distinct concepts, :py:class:`~eopf.computing.abstract.EOProcessingStep` and
:py:class:`~eopf.computing.abstract.EOProcessingUnit`, that are used at different processing levels:



* :py:class:`~eopf.computing.abstract.EOProcessingStep`:

  This class provides a simple interface to write low-level algorithm (working with
  :py:class:`~numpy.ndarray`) being part of a processor. A processing step can take one or many numpy arrays in input and provides
  one output. The content of the algorithm has to be defined in the :py:meth:`~eopf.computing.abstract.EOProcessingStep.apply` method  of the processing step.
  The :py:meth:`~eopf.computing.abstract.EOProcessingStep.apply` method is compatible with Dask
  `map_blocks  <https://docs.dask.org/en/stable/generated/dask.array.map_blocks.html>`_ and
  `map_overlap <https://docs.dask.org/en/latest/generated/dask.array.map_overlap.html>`_ functions (that can be used in
  :py:class:`~eopf.computing.abstract.EOProcessingUnit`) for easy integration if needed but some algorithms might not be Dask
  compatible by essence. If an overlap is needed, it is the caller that is in charge of defining it and providing the overlap
  information as arguments (kwargs).

  .. note::

      Algorithms defined in a processing step should not be tied to Dask and should be executable in standalone without any
      additional context.


* :py:class:`~eopf.computing.abstract.EOProcessingUnit`:

  This interface is in charge of taking one or multiple EOProducts in input and
  generates an updated version of this product in output. To do so, a processing unit can be composed with one or many
  :py:class:`~eopf.computing.abstract.EOProcessingStep` implementing specific algorithms.
  The :py:class:`~eopf.computing.abstract.EOProcessingUnit` can make use of Dask to orchestrate the computation but it is not
  mandatory: using Dask is up to the developer choices and aims.
  Please note that the input EOProduct contains Dask Arrays as variables and a call of the Dask
  `compute <https://docs.dask.org/en/latest/generated/dask.array.Array.compute.html>`_ method is needed
  to launch Dask computations and to get variables as numpy arrays.

  The :py:class:`~eopf.computing.abstract.EOProcessingUnit` can also be used to check an output product validity: to do this,
  one can use the :py:meth:`~eopf.computing.abstract.EOProcessingUnit.run_validating` method which checks if the product
  contains the required EOGroups: an exception is raised if it is not the case.
  One can also overload the :py:meth:`~eopf.computing.abstract.EOProcessingUnit.validate_output_product` in order to perform specific
  checks on the products (e.g. to check that certain attributes are present in the product metadata).

Now that the main concepts are defined, let's start to implement a processor !


.. note::

   One can access the complete code of this section in the folder
   ``EOPF_CPM_FOLDER/docs/source/_scripts_and_notebooks/simple_processor_example.py``

Create a new :py:class:`~eopf.product.eo_product.EOProduct`
-----------------------------------------------------------

One first creates a new :py:class:`~eopf.product.eo_product.EOProduct`, adds some groups (such as the group ``measurements``)
and then adds variables inside these groups. Here the example adds the variables ``sensor1`` and ``sensor2`` inside the group ``measurements``:
These :py:class:`~eopf.product.eo_variable.EOVariable` are 2-dimensional Dask arrays that will be used inside your future processor.

- First, import all necessary libraries to build the processor:

  .. jupyter-execute::

      import os
      import os.path as osp

      # The first thing to do is to import the desired Store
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
      from eopf.product.utils.eoobj_utils import copy_variable

- Now, create a new :py:class:`~eopf.product.eo_product.EOProduct`:

  .. jupyter-execute::

      # Create a new EOProduct
      # Create an EOProduct and give it a name
      name = "eoproduct.zarr"
      # Create product, strict creates all mandatory groups for a valid EOProduct according to the PDFS
      new_eoproduct = EOProduct(name = name, strict = True)

      # Add variable inside the group(s)
      new_eoproduct['measurements/image/oa1_radiance'] = EOVariable('oa1_radiance',data=da.from_array(np.random.randint(0,65535,(1024,1024))))
      new_eoproduct['measurements/orphans/orphans_oa01_radiance'] = EOVariable('orphans_oa01_radiance',data = da.from_array(np.random.randint(0,65535,(1024,1024))))

      # Create two  EOvariables (Dask arrays) that are used inside the processor
      new_eoproduct['measurements/image/sensor1'] = EOVariable('sensor1',data = da.from_array(np.random.randint(0,100,(1024,1024))))
      new_eoproduct['measurements/image/sensor2'] = EOVariable('sensor2',data = da.from_array(np.random.randint(0,100,(1024,1024))))

      # Check if the new product is valid (it should be the case if it contains the necessary groups)
      new_eoproduct.is_valid()

  .. note::

     - For more details on how to create and use the :py:class:`~eopf.product.eo_product.EOProduct`, please read the
       :ref:`start-with-code` section and the EOProduct user guide.
     - One can check if the :py:class:`~eopf.product.eo_product.EOProduct` is valid using method
       :py:meth:`~eopf.product.eo_product.EOProduct.is_valid`

- Once the product is created, write it on disk:

  .. jupyter-execute::

      # Write the input product on disk in zarr format
      # EDIT THE FOLLOWING PATH
      PATH_TO_WRITE_PRODUCT  = osp.abspath(os.path.join(os.getcwd(), 'docs', 'build'))
      # Write an EOProduct in zarr format
      # Edit url with an existing path
      # Edit the opening mode
      with EOZarrStore(url= PATH_TO_WRITE_PRODUCT).open(
          mode=eopf.common.constants.OpeningMode.CREATE_OVERWRITE
      ) as st:
          # Actually write the product to the store
          st["new_zarr_product"] = new_eoproduct
          # The store is automatically closed as it is a context manager
          # but one can manually use st.close()


Create the structure of the processor
---------------------------------------

One can implement a very simple processor with the following structure:

.. figure:: ../_static/simple_processor_example.png
    :width: 500
    :height: 150
    :align: center
    :alt: eopf.product module

    Example of a basic processor

This processor is composed of two simple processing units:

- The first one rechunks all the EOVariables of the input product.
- The second one composed of an EOProcessing step performs a basic computation: add two EOVariables.

The goal is to obtain in output of the processor a new EOProduct with all its variables rechunked and with a new EOVariable
corresponding to the sum of two input EOVariables.

- Create the main structure of the processor. To do this, implement a class that inherits from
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

  The ``run`` method is responsible for calling both processing units.

  .. note::

     On any part of the processor, one can get the logger defined previously in the eopf-cpm logging
     configuration (see :ref:`logging`). In the snippet above, the logger is defined in the ``__init__()`` method of the
     current class.


Create the processing units and processing steps
-------------------------------------------------

- One can now build the first processing unit to rechunk all EOVariables in the input EOProduct. In the same way as the processor
  was created, one can implement a new class that inherits from :py:class:`~eopf.computing.abstract.EOProcessingUnit` and contains a
  method ``run``. Inside this method, one can call the function that implements the rechunking process:

  .. note::

     It is important to specify that the processing unit must implement the abstract ``run`` method from the abstract class
     :py:class:`~eopf.computing.abstract.EOProcessingUnit`, and thus use the corresponding arguments from this method.


  .. jupyter-execute::

      # Implementation of the processing units
      class RechunkingUnit(EOProcessingUnit):
          """Processing unit rechunking all EOProduct variables"""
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
              rechunk all variables of a given EOProduct using the new dimensions provided within chunks dict.
              """
              # loop over all groups of the eocontainer
              for _, group in my_eoproduct.groups:
                  # do the same thing for all sub-groups
                  self.rechunk_all_variables(group, chunks)
                  # rechunk all concerned variables
                  for _, var in group.variables:
                      new_chunks = {}
                      for dim, chunk in chunks.items():
                          if dim in var.dims:
                              new_chunks[dim] = chunk
                      # rechunk the variable
                      if len(new_chunks) > 0:
                          var.chunk(new_chunks)

              return my_eoproduct
|

- Then, one can build the second processing unit that is used to sum two EOVariables.

  If one wishes to implement an algorithm that can be reused in several processors, then one can implement
  a class that inherits from the class :py:class:`~eopf.computing.abstract.EOProcessingStep`. This allows to compartmentalize a
  specific algorithm from the rest of the processor and thus to provide modular building blocks for the various processing stages.

  Example of a simple processing step (inside the processing unit) that sums two EOVariables of the input
  EOProduct:

  .. jupyter-execute::

      # Implementation of the processing steps
      class ProcessVariablesStep(EOProcessingStep):
          def __init__(self):
              # Apply eopf-cpm logging configuration if necessary
              self._log = EOLogging().get_logger(name="proto_s3_olci")

          def apply(self, sensor1:np.ndarray, sensor2:np.ndarray) -> np.ndarray:  # type: ignore
              """
              Implement a very basic computation as an example: both sensor values are added together
              """
              result = sensor1 + sensor2
              return result


  Define the processing unit that uses the processing step:

  .. jupyter-execute::

      class ProcessVariablesUnit(EOProcessingUnit):
          """
          Processing unit responsible of a computation on two EOVariables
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

              # Get the chosen variables for the computation
              sensor1_data =  cast(da.Array,my_eoproduct.measurements.image.sensor1.data.data)
              sensor2_data =  cast(da.Array,my_eoproduct.measurements.image.sensor2.data.data)

              # Instantiate the processing step
              process_variable_step = ProcessVariablesStep()
              final_data = da.map_blocks(process_variable_step.apply, sensor1_data, sensor2_data, dtype=np.dtype("int16")).compute()
              # Create the output product for this processing unit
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

  * Extract the chosen variables for the computation
  * Instantiate the processing step
  * Use the Dask `map_blocks  <https://docs.dask.org/en/stable/generated/dask.array.map_blocks.html>`_ method which
    allows to map the function across all blocks of a Dask array and thus to parallelize the process.
    In this Dask method, one has to specify the :py:class:`~eopf.computing.abstract.EOProcessingStep` object.
  * Create a new output EOProduct (because one cannot make any changes directly on the input EOProduct)
    and fill it with the necessary variables to be used (including the new variable ``final_data`` returned by the Dask processing).
    One can also copy variables from the input product and paste them into the new product if necessary.
  * Return the resulting product

- One can now populate the main processor class by calling the various processing units just created:

  .. jupyter-execute::

      # Implementation of the processor
      class MyNewProcessor(EOProcessingUnit):
          def __init__(self):
              # Get a logger from logging configuration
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

              # Processing unit 1: apply a data rechunk
              rechunking_unit = RechunkingUnit()
              rechunked_data = rechunking_unit.run(inputs=inputs,adfs=None,chunks=chunks)

              # Processing unit 2: sum two EOVariables up together
              process_variable_unit = ProcessVariablesUnit()
              final_data = process_variable_unit.run(inputs=rechunked_data)
              return final_data

The structure of the processor is ready: let's now launch it !

Launch the new processor
-------------------------

All that is left to do is to instantiate the processor and call the ``run`` method specifying the input
:py:class:`~eopf.product.eo_product.EOProduct` and the new chunk size to apply.

.. jupyter-execute::

    # Instantiate and run the new processor
    processor = MyNewProcessor()
    chunks = {'dim_0':10,'dim_1' : -1}
    final_product = processor.run(inputs={'l1':new_eoproduct}, adfs=None, chunks=chunks)
    final_product['l1_sum_data']

|

Once the processor is stopped, one can navigate in the output product and check that each
:py:class:`~eopf.product.eo_variable.EOVariable` has been rechunked (click on the ``data`` section of each variable), and that a new variable
``final_sensor`` (being the sum of variables ``sensor1`` and ``sensor2``) has been created in the ``measurements`` group.

The processor is now ready !

The next step is to orchestrate the new processor using the eopf-cpm :ref:`triggering <triggering-usage>` functionality.



Orchestrate the processing units
---------------------------------

There are two ways to launch a processor:

- First one can launch a processor using Python code, as seen above. In this case, one has to create an encompassing
  :py:class:`~eopf.computing.abstract.EOProcessingUnit` object that calls the different
  :py:class:`~eopf.computing.abstract.EOProcessingUnit` created before (the first processing unit to rechunk data and the
  second one to sum two variables from the input product). Please consult the previous section to launch the processor with this method.

- The second way to launch a processor is by using a triggering file that allows to orchestrate the different processing units:
  in this file, one has to specify information such as the path to the input and output files, and one can then define the workflow
  with the chain of the :py:class:`~eopf.computing.abstract.EOProcessingUnit`.
  One can use the ``trigger_new_processor_example.yaml`` file (located in the current folder) in order to launch the processor
  just built in the previous sections. Use the following command to launch the processor using the triggering file:


  .. code-block:: bash

     eopf trigger local trigger_new_processor_example.yaml

  The use of the triggering functionality allows to simplify the chain of the different
  elements of the processor. For more details on how to edit and use a triggering file, please consult the
  :ref:`triggering <triggering-usage>` section.


Provide the tasktable description
----------------------------------

Tasktable description are JSON files ( see :ref:`start-with-code` ) provided by the processor to easily integrate
into an Orchestration system.

To do so you must implement :
    .. code-block:: python

        class MyNewProcessor(EOProcessingUnit):
            def get_available_modes() -> List[str]:
                """
                Get the list of available mode for the processor

                Returns
                -------
                The list of processor's mode
                """
                return ["default"]

            @staticmethod
            def get_default_mode() -> str:
                 """
                Get the default mode of the processor

                Returns
                -------
                The default processor mode
                """
                return "default"

The default implementation of `MyNewProcessor.get_tasktable_description(mode)` is getting the file
`<MyNewProcessorPyFileFolder>/taskables/<mode>.json` but you are free to implement your own version if needed



Examples
--------

Please find below two examples of processors:

* `S2 MSI L1 processor example`_
* `S3 OLCI L2 processor example`_

.. _S2 MSI L1 processor example: https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example
.. _S3 OLCI L2 processor example: https://proc-examples.pages.eopf.copernicus.eu/s3-olci-l2-example/

.. |br| raw:: html

      <br>
