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
#. (Optional) Create the validation schema of the product :ref:`product_validation`
#. Create the structure of the processor
#. Create the processing units
#. Create the specific exceptions of the processor
#. (Optional) Create the computing model of the processor
#. Launch the new processor
#. Orchestrate the processor with the ``triggering`` functionality
#. (Optional) Provide the tasktable description for external users to integrate it

.. note::

    One can access the complete code presented in this section in the notebook:
    ``<eopf_cpm_install_folder>/docs/source/_notebooks/simple_processor_example.ipynb``

Definition of the main components of a processor
------------------------------------------------

EOPF-CPM provide the concept of :py:class:`~eopf.computing.abstract.EOProcessingUnit`



* :py:class:`~eopf.computing.abstract.EOProcessingUnit`:

  This interface is in charge of taking one or multiple EOProducts or EOContainer in input and
  generates an updated version of this product in output. To do so, a processing unit can be composed with one or many
  sub processing unit or function implementing specific algorithms.
  The :py:class:`~eopf.computing.abstract.EOProcessingUnit` can make use of Dask to orchestrate the computation but it is not
  mandatory: using Dask is up to the developer choices and aims.
  Please note that the input EOProduct contains Dask Arrays as variables and a call of the Dask
  `compute <https://docs.dask.org/en/latest/generated/dask.array.Array.compute.html>`_ method is needed
  to launch Dask computations and to get variables as numpy arrays.

  The :py:class:`~eopf.computing.abstract.EOProcessingUnit` can also be used to check an output product validity: to do this,
  one can use the :py:meth:`~eopf.computing.abstract.EOProcessingUnit.run_validating` method which checks the output
  product using the validation framework :ref:`product_validation`.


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
      from eopf.computing.abstract import ADF, EOProcessingUnit,MappingDataType,MappingAuxiliary
      from eopf.product.eo_validation import ValidationMode
      from eopf import EOConfiguration

      from eopf.logging import EOLogging

      def copy_variable(source: EOVariable, target: "EOGroup", name: Optional[str] = None) -> EOVariable:
          """
          Copies a variable into a group of a different product without duplicating data or attributes.

          Parameters
          ----------
          source: EOVariable
              the variable to copy, part of a source EOProduct
         target: EOGroup
              the group to place the new EOVariable into, part of a target EOProduct
          Returns
         -------
          EOVariable
              the variable of the target product just added
          """
          var_copy = EOVariable(name or source.name, source.data, attrs=source.attrs, dims=source.dims)  # avoids data dupli.
          target[name or source.name] = var_copy
          return var_copy


      def copy_group(source: "EOGroup", target: "EOGroup", name: Optional[str] = None) -> "EOGroup":
          """
          Copies a group into a different product, without duplicating the data or attributes.

          Parameters
          ----------
          source: EOGroup
              the group to copy, part of a source EOProduct
          target: EOGroup
              the product or group to place the new EOGroup into, part of a target EOProduct
          name: str
              optional name of the target group, overwrites source.name as group name for target if provided
          Returns
          -------
          EOGroup
              the group of the target product just added
          """
          group_copy = EOGroup(name or source.name, attrs=copy_attrs(source.attrs), dims=source.dims)
          target[name or source.name] = group_copy
          for n, g in source.groups:
              copy_group(g, group_copy, n)
          for n, v in source.variables:
              copy_variable(v, group_copy, n)
          return group_copy


      def copy_attrs(source: Any) -> Any:
          """
          Deep-copies an attribute tree (but not the leaves) and returns the copy.

          Parameters
          ----------
          source: Any
              either a dict or a list or a leaf of the attribute tree
          Returns
          -------
          Any
              a copy of the dict or just a reference to the value.
          """
          if isinstance(source, collections.abc.Mapping):
              target = {}
              for k in source:
                  target[k] = copy_attrs(source[k])
              return target
          if isinstance(source, list):
              return [copy_attrs(i) for i in source]
          return source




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

     # Register a required parameter for the processor
     EOConfiguration().register_requested_parameter(
       name="shouldbehere", description="Mandatory parameter for MyNewProcessor "
     )

     # Structure of the processor
     class MyNewProcessor(EOProcessingUnit):

        PROCESSOR_NAME = "MyNewProcessor"
        PROCESSOR_VERSION = "1.0.0"
        PROCESSOR_LEVEL = "Level-2 Product"
        PROCESSOR_MODEL = False

        def __init__(self,identifier: Any = ""):
            # Get a logger from your logging configuration
            super().__init__(identifier)
            self._log = EOLogging().get_logger(name="proto_s3_olci")

        def run(
            self,
            inputs: MappingDataType,
            adfs: Optional[MappingAuxiliary] = None,
            mode: Optional[str] = None,
            **kwargs: Any,
        ) -> MappingDataType:
            # Implement the content of your processor
            self._log.info("Starting your new processor")
            # Get the configuration value
            should_be_here = EOConfiguration()["shouldbehere"]
            pass

  The ``run`` method is responsible for calling both processing units.



.. note::

   On any part of the processor, one can get the logger defined previously in the eopf-cpm logging
   configuration (see :ref:`logging`). In the snippet above, the logger is defined in the ``__init__()`` method of the
   current class.


Create the processing units
------------------------------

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
            inputs: MappingDataType,
            adfs: Optional[MappingAuxiliary] = None,
            mode: Optional[str] = None,
            **kwargs: Any,
            ) -> MappingDataType:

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


- Then, one can build the second processing unit that is used to sum two EOVariables.

  If one wishes to implement an algorithm that can be reused in several processors, then one can implement
  this function in a generic manner and put it in a common module. This allows to compartmentalize a
  specific algorithm from the rest of the processor and thus to provide modular building blocks for the various processing stages.

  Example of a simple processing function (inside the processing unit) that sums two EOVariables of the input
  EOProduct:

  .. jupyter-execute::

      # Implementation of function
      def sum_of_two(sensor1:np.ndarray, sensor2:np.ndarray) -> np.ndarray:  # type: ignore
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
            inputs: MappingDataType,
            adfs: Optional[MappingAuxiliary] = None,
            mode: Optional[str] = None,
            **kwargs: Any,
            ) -> MappingDataType:

              try:
                  my_eoproduct = inputs['l1_rechunked']

              except KeyError as e:
                  raise TypeError(f"Missing parameter: {e}")

              # Get the chosen variables for the computation
              sensor1_data =  cast(da.Array,my_eoproduct.measurements.image.sensor1.data.data)
              sensor2_data =  cast(da.Array,my_eoproduct.measurements.image.sensor2.data.data)

              # Use the function
              final_data = da.map_blocks(sum_of_two, sensor1_data, sensor2_data, dtype=np.dtype("int16")).compute()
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
  * Use the Dask `map_blocks  <https://docs.dask.org/en/stable/generated/dask.array.map_blocks.html>`_ method which
    allows to map the function across all blocks of a Dask array and thus to parallelize the process.
    In this Dask method, one has to specify the function to use.
  * Create a new output EOProduct (because one cannot make any changes directly on the input EOProduct)
    and fill it with the necessary variables to be used (including the new variable ``final_data`` returned by the Dask processing).
    One can also copy variables from the input product and paste them into the new product if necessary.
  * Return the resulting product

- One can now populate the main processor class by calling the various processing units just created:

  .. jupyter-execute::

      # Implementation of the processor
      class MyNewProcessor(EOProcessingUnit):
          def __init__(self,identifier: Any = ""):
            # Get a logger from your logging configuration
            super().__init__(identifier)
            self._log = EOLogging().get_logger(name="proto_s3_olci")


          def run(
              self,
              inputs: MappingDataType,
              adfs: Optional[MappingAuxiliary] = None,
              mode: Optional[str] = None,
              **kwargs: Any,
              ) -> MappingDataType:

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

(Optional) Create the computing model
-------------------------------------

This is flagged as optional but highly recommended for real processors provided to external users.

The validation of the correct input variables attributes and so on are done using a Pydantic model.

To enable it you have to set the PROCESSOR_MODEL flag to True on your class implementing the EOProcessingUnit interface

.. note::

   The computing model needs PROCESSOR_NAME and PROCESSOR_VERSION to be set.


They are retrieved by default in `<MyNewProcessorPyFileFolder>/models/<camel_to_snake(PROCESSOR_NAME)>_<camel_to_snake(PROCESSOR_VERSION)>.json`

The 'spec' part of the input/output specification are the same as per product validation framework, see :ref:`pydantic_models` for the documentation on these models.

Processing models can be generated using :py:func:`~eopf.computing.validation.get_model_from_params`

Here is the model we can establish on our processor:

.. code-block:: json

    {
    "available_modes": [
        "fast",
        "accurate"
    ],
    "default_mode": "fast",
    "modes_config": {
        "fast": {
            "inputs": {
                "in1": {
                    "type": "product",
                    "min_occurs": 1,
                    "iterable_allowed": true,
                    "spec": {
                        "variables": {
                            "/measurements/radiance/oa01_radiance": {
                              "dtype": "float32"
                            }
                        },
                        "attrs": {
                            "stac_discovery/properties": {}
                        }
                    }
                },
                "in2": {
                    "type": "container",
                    "min_occurs": 1,
                    "spec": {
                      "container_type_regex": "S01.*",
                      "sub_products": {},
                      "sub_containers": {}
                    }
                }
            },
            "adfs": {
                "machin.*": {
                    "spec": {}
                }
            },
            "outputs": {
              "out.*": {
                    "type": "product",
                    "min_occurs": 1,
                    "spec": {
                        "variables": {
                            "/measurements/radiance/oa01_radiance": {
                              "dtype": "float32"
                            }
                        },
                        "attrs": {
                            "stac_discovery/properties": {}
                        }
                    }
                }
            },
            "parameters": {
                "chunk": { }
            }
        },
        "accurate": {
            "inputs": {
                "in1": {
                    "type": "container",
                    "spec": {}
                }
            },
            "adfs": {},
            "outputs": {}
        }
    }
    }




(Optional) Add a default configuration file
---------------------------------------------

A default processor configuration file can be provided to set EOConfiguration parameters values.

.. warning::

  This parameter files only set values, they should still be declared using EOConfiguration().register_requested_params

The file is retrieved by default in `<MyNewProcessorPyFileFolder>/config/<camel_to_snake(PROCESSOR_NAME)>_<mode>.toml`



The structure of the processor is ready: let's now launch it !


(Optional) Setup the processing history
-------------------------------------------

In the production chain the processing history is important to understand what has been done to the product.
After processing, if the processor is in a production chain, it should add an history event to the product metadata.
See :ref:`pdfs_processing_history` for the history format definition.

Processing units can be setup to automatically add an history event at the end of run_validating.

.. warning::

    In order to activate the processing history update PROCESSOR_NAME/PROCESSOR_VERSION/PROCESSOR_LEVEL are mandatory

.. note::

    In order to fill the processing facility history field the parameter EOConfiguration()["processing_facility"] must be provided


.. jupyter-execute::

      # Implementation of the processor
      class MyNewHistoryProcessor(EOProcessingUnit):
        PROCESSOR_NAME = "TestHistoryProcessor"
        PROCESSOR_VERSION = "1.2"
        PROCESSOR_LEVEL = "Level-2 Product"
        PROCESSOR_MODEL = False

        def __init__(self, identifier: Any = "") -> None:
            super().__init__(identifier)
            # This processor will trigger a new history event
            self._update_history = True
            # Additional history property to add, must be valid with PDFS definition
            self._additional_history = {"eopf_asgard_version": "2.1.0"}

This will generate a new history event of level "PROCESSOR_LEVEL" containing:

.. code-block:: text

    new_history_entry = {
            "processor": PROCESSOR_NAME,
            "version": PROCESSOR_VERSION,
            "facility": EOConfiguration()["processing_facility"],
            "time": date_utils.get_utc_str_now(),
            "inputs": input_id_list,
            "outputs": output_id_list,
            "adfs" : adfs_name_list, # If adfs is set
            "execution_parameters" : {"mode": mode, **run_validating_kwargs},
            "eopf_cpm_version": eopf.__version__,
            **self._additional_history,
        }


Launch the new processor
-------------------------

All that is left to do is to instantiate the processor and call the ``run`` method specifying the input
:py:class:`~eopf.product.eo_product.EOProduct` and the new chunk size to apply.

.. jupyter-execute::

    # Instantiate and run the new processor
    processor = MyNewProcessor()
    chunks = {'dim_0':10,'dim_1' : -1}
    final_product = processor.run_validating(inputs={'l1':new_eoproduct}, adfs=None, mode="default", chunks=chunks,
                       validation_mode = ValidationMode.NONE)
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


TaskTables
-----------


Tasktable description are JSON files ( see :ref:`start-with-code` ) provided by the processor to easily integrate
into an Orchestration system.The tasktable JSON file is the new version of the legacy xml tasktables.
It provides mechanism to request auxiliary files and products from a STAC Catalog to build the processing payload.
See :ref:`tasktables` for more details on how to build your tasktable.

The main request language is the CQL2-json. See this module for an implementation used in reference system : https://github.com/RS-PYTHON/pygeofilter

For each mode implemented in Class.MODES for a processor a dedicated tasktable should be provided. The default implementation of `MyNewProcessor.get_tasktable_description(mode)` is getting the file
`<MyNewProcessorPyFileFolder>/taskables/<camel_to_snake(PROCESSOR_NAME)>_<mode>.json` but you are free to implement your own versionof this accessor if needed.

For example for the NOMINAL mode of the L0 processor you should provide this file : `L0_module/taskables/L0_NOMINAL.json`



Example
--------

Please find below an example of processor template to use to initialiaze a processor repository:

* `CPM Example processor`_

.. _CPM Example processor: https://gitlab.eopf.copernicus.eu/cpm/processor-template


.. |br| raw:: html

      <br>
