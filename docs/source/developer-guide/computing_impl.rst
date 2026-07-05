.. _computing_impl:

How to develop and orchestrate a new processor based on eopf-cpm ?
==================================================================

Here's a reminder of the structure of a processor:

.. figure:: ../_static/v3_processor_architecture.png
    :width: 500
    :height: 400
    :align: center
    :alt: eopf.product module

    Architecture of an eopf-cpm processor in CPM V3

The main steps to build a processor are:

#. Define the main components of the processor
#. Create a new DataTree Product with its product type,version and processing_software list
#. (Optional) Create the validation schema of the product :ref:`product_validation`
#. Create the structure of the processor
#. Create the processing units
#. Create the specific exceptions of the processor
#. (Optional) Create the computing model of the processor :ref:`processing_model`
#. Launch the new processor
#. Orchestrate the processor with the ``triggering`` functionality
#. (Optional) Provide the tasktable description for external users to integrate it
#. (Optional) Register the product spec and versions to CPM to list it in the versioning tools

.. note::

    One can access the complete code presented in this section in the notebook:
    ``<eopf_cpm_install_folder>/docs/source/_notebooks/simple_processor_example.ipynb``

Definition of the main components of a processor
------------------------------------------------

EOPF-CPM provide the concept of :py:class:`~eopf.computing.abstract.EOProcessingUnit`



* :py:class:`~eopf.computing.abstract.EOProcessingUnit`:

  This interface is in charge of taking one or multiple DataTrees or EOContainer in input and
  generates an updated version of this product in output. To do so, a processing unit can be composed with one or many
  sub processing unit or function implementing specific algorithms.
  The :py:class:`~eopf.computing.abstract.EOProcessingUnit` can make use of Dask to orchestrate the computation but it is not
  mandatory: using Dask is up to the developer choices and aims. If your processor requires Dask, declare the
  ``eopf[parallel]`` extra or equivalent Dask dependencies in your own project.
  When DataTree variables are Dask arrays, a call to the Dask
  `compute <https://docs.dask.org/en/latest/generated/dask.array.Array.compute.html>`_ method is needed
  to launch Dask computations and to get variables as numpy arrays.

  The :py:class:`~eopf.computing.abstract.EOProcessingUnit` can also be used to check an output product validity: to do this,
  one can use the :py:meth:`~eopf.computing.abstract.EOProcessingUnit.run_validating` method which checks the output
  product using the validation framework :ref:`product_validation`.


Now that the main concepts are defined, let's start to implement a processor !


.. note::

   One can access the complete code of this section in the folder
   ``EOPF_CPM_FOLDER/docs/source/_scripts_and_notebooks/simple_processor_example.py``

Create a new DataTree
----------------------

You can go directly to the Xarray DataTree documentation :

One first creates a new , adds some groups (such as the group ``measurements``)
and then adds variables inside these groups. Here the example adds the variables ``sensor1`` and ``sensor2`` inside the group ``measurements``:
These DataArrays are 2-dimensional Dask arrays that will be used inside your future processor.

- First, import all necessary libraries to build the processor:

  .. jupyter-execute::

      import logging
      import os
      import os.path as osp

      from eopf import open_datatree,write_datatree
      import eopf.common.constants

      from typing import Any, Dict, Optional, cast
      import dask.array as da
      import numpy as np
      import collections
      from xarray import DataTree,DataArray

      # EOPF libraries

      from eopf.computing import ADF, EOProcessingUnit,MappingDataType,MappingAuxiliary
      from eopf.product.datatree_validation import ValidationMode
      from eopf import EOConfiguration

      # import cpm xarray extensions
      import eopf.product.datatree_cpm_accessor
      import eopf.product.dataarray_cpm_accessor

      from copy import copy


- Now, create a new DataTree:

  .. jupyter-execute::

      # Create a new DataTree DataTree
      # Create an DataTree and give it a name
      name = "eoproduct.zarr"
      # Create datatree product
      new_eoproduct = DataTree(name = name)
      # declare as EOProduct
      from eopf.common.constants import EOPRODUCT_CATEGORY
      new_eoproduct.cpm.product_kind = EOPRODUCT_CATEGORY

      # Add variable inside the group(s)
      new_eoproduct['measurements/image/oa1_radiance'] = DataArray(name='oa1_radiance',data=da.from_array(np.random.randint(0,65535,(1024,1024))))
      new_eoproduct['measurements/orphans/orphans_oa01_radiance'] = DataArray(name='orphans_oa01_radiance',data = da.from_array(np.random.randint(0,65535,(1024,1024))))

      # Create two  EOvariables (Dask arrays) that are used inside the processor
      new_eoproduct['measurements/image/sensor1'] = DataArray(name='sensor1',data = da.from_array(np.random.randint(0,100,(1024,1024))))
      new_eoproduct['measurements/image/sensor2'] = DataArray(name='sensor2',data = da.from_array(np.random.randint(0,100,(1024,1024))))

      # Check if the new product is valid (it should be the case if it contains the necessary groups) by calling the cpm extension
      new_eoproduct.cpm.is_valid()

  .. note::

     - One can check if the DataTree is valid against EOPF CPM DataTree constraints using method
       :py:meth:`~eopf.product.datatree_cpm_accessor.CPMProductAccessor.is_valid` through the xarray `cpm` extension

- Once the product is created, write it on disk:

  .. jupyter-execute::

      # Write the input product on disk in zarr format
      # EDIT THE FOLLOWING PATH
      PATH_TO_WRITE_PRODUCT  = osp.abspath(os.path.join(os.getcwd(), 'docs', 'build', 'new_zarr_product.zarr'))
      # Write an DataTree in zarr format
      write_datatree(new_eoproduct, PATH_TO_WRITE_PRODUCT)


Create the structure of the processor
---------------------------------------

One can implement a very simple processor with the following structure:

.. mermaid::

   flowchart LR
       in["Input DataTree"]

       subgraph proc["MyNewProcessor"]
           direction LR
           run["run(...)"]
           rechunk["RechunkingUnit<br/>rechunk DataArrays"]
           compute["SumUnit<br/>compute new variable"]
           run --> rechunk --> compute
       end

       cfg["EOConfiguration"]
       log["logging"]
       out["Output DataTree"]

       in --> run
       cfg -. parameters .-> run
       log -. logger .-> run
       compute --> out

This processor is composed of two simple processing units:

- The first one rechunks all the DataArrays of the input product.
- The second one composed of an EOProcessing step performs a basic computation: add two DataArrays.

The goal is to obtain in output of the processor a new DataTree with all its variables rechunked and with a new DataArrays
corresponding to the sum of two input DataArrays.

- Create the main structure of the processor. To do this, implement a class that inherits from
  :py:class:`~eopf.computing.abstract.EOProcessingUnit`. This class can be used both to create a processing unit
  but also to encompass an entire processor:

  .. jupyter-execute::

     # Register a required parameter for the processor
     EOConfiguration().register_requested_parameter(
       name="shouldbehere", description="Mandatory parameter for MyNewProcessor "
     )

     logger = logging.getLogger("proto_s3_olci")

     # Structure of the processor
     class MyNewProcessor(EOProcessingUnit):

        PROCESSOR_NAME = "MyNewProcessor"
        PROCESSOR_VERSION = "1.0.0"
        PROCESSOR_LEVEL = "Level-2 Product"
        PROCESSOR_CONTRACT = False

        def __init__(self,identifier: Any = ""):
            super().__init__(identifier)

        def run(
            self,
            inputs: MappingDataType,
            adfs: Optional[MappingAuxiliary] = None,
            mode: Optional[str] = None,
            **kwargs: Any,
        ) -> MappingDataType:
            # Implement the content of your processor
            logger.info("Starting your new processor")
            # Get the configuration value
            should_be_here = EOConfiguration()["shouldbehere"]
            pass

  The ``run`` method is responsible for calling both processing units.

Handling workflow interruption in long computations
---------------------------------------------------

When triggering receives ``SIGINT`` (for example ``Ctrl+C``), CPM cancels the output write jobs it knows about and
sets a shared Dask distributed event. Processing units remain responsible for stopping their own long-running loops,
submitted futures, subprocesses, or other resources.

The important case is code submitted to Dask: once the future is running on a worker, cancelling the client-side wait is
not enough if the worker function never checks for cancellation. Put the check inside the submitted callable:

.. code-block:: python

   from distributed import Client

   from eopf.dask_utils import computation_interrupted, get_computation_interrupt_event


   def process_tiles(tiles: list[str], interrupt_event_name: str | None) -> None:
       for tile in tiles:
           if computation_interrupted(interrupt_event_name):
               raise KeyboardInterrupt("CPM workflow interrupted")
           process_tile(tile)


   def run_heavy_processing(client: Client, tiles: list[str]) -> None:
       interrupt_event = get_computation_interrupt_event()
       interrupt_event_name = None if interrupt_event is None else interrupt_event.name
       future = client.submit(process_tiles, tiles, interrupt_event_name)
       future.result()

The helper returns ``False`` when no active Dask distributed client exists, so it is safe to call from processors that
can also run without Dask. The check must be in the worker-side function, not only around ``future.result()`` in the
processing unit. Passing the event name explicitly follows Dask's documented ``Event("name")`` coordination pattern.

For Dask array/dataframe graphs, use the same principle in the Python function submitted through ``map_blocks``,
``map_partitions``, or a similar chunk-level operation. Pure compiled or library calls that never return to Python cannot
observe this cooperative interruption flag until the call returns.

If the processor directly needs the distributed event outside submitted work, use:

.. code-block:: python

   from eopf.dask_utils import get_computation_interrupt_event

   interrupt_event = get_computation_interrupt_event()
   if interrupt_event is not None and interrupt_event.is_set():
       raise KeyboardInterrupt("CPM workflow interrupted")

CPM clears this event before starting a workflow run and sets it when the workflow is interrupted. Processor developers
should still use ``try``/``finally`` or context managers for resources owned by the processor.
After setting the event, triggering waits ``triggering__interrupt_grace_period`` seconds before continuing cleanup so
workers have a short window to observe the flag. The default is ``2.0`` seconds.



.. note::

   On any part of the processor, one can get the logger defined previously in the eopf-cpm logging
   configuration (see :ref:`logging`). In the snippet above, the logger is defined in the ``__init__()`` method of the
   current class.

Progress estimates and non-exception exit codes
-----------------------------------------------

Processing units should not set the global workflow percentage directly: they
do not know the full workflow shape, downstream dependencies, or output writing
cost. Instead, expose a coarse relative complexity marker on the processing
unit class. Triggering combines this marker with minimal input-read weight and
the number of declared outputs, including ``cache`` outputs, to estimate
workflow progress:

.. code-block:: python

   from eopf.computing import EOProcessingUnit
   from eopf.common import set_execution_exit_code

   class MyLazyUnit(EOProcessingUnit):
       # Fully lazy unit: most work happens later when outputs are written.
       PROCESSING_COMPLEXITY = 0.0

       def run(self, inputs, adfs=None, **kwargs):
           set_execution_exit_code(7)
           return {}

The default ``PROCESSING_COMPLEXITY`` is ``1.0``. Use higher values for units
that should represent a larger share of the workflow processing time, and
``0.0`` for fully lazy units. Lazy units still contribute to progress through
their declared outputs. ``set_execution_exit_code`` requests the exit code
returned by the local triggering CLI when the processor completes without
raising an exception. If several threads request exit codes, the highest
non-zero code is kept.


Create the processing units
------------------------------

- One can now build the first processing unit to rechunk all DataArrays in the input DataTree. In the same way as the processor
  was created, one can implement a new class that inherits from :py:class:`~eopf.computing.abstract.EOProcessingUnit` and contains a
  method ``run``. Inside this method, one can call the function that implements the rechunking process:

  .. note::

     It is important to specify that the processing unit must implement the abstract ``run`` method from the abstract class
     :py:class:`~eopf.computing.abstract.EOProcessingUnit`, and thus use the corresponding arguments from this method.


  .. jupyter-execute::

      # Implementation of the processing units
      from typing import Hashable

      class EORechunkingUnit(EOProcessingUnit):
        """Processing unit responsible of re-chunking all DataTree variables"""

        def run(
            self,
            inputs: MappingDataType,
            adfs: Optional[MappingAuxiliary] = None,
            mode: Optional[str] = None,
            **kwargs: Any,
        ) -> MappingDataType:
            """
            Processing unit implementation method for the rechunking.
            Works inplace and modifies the input eoproducts

            Parameters
            ----------
            inputs: Mapping[str, DataTree]
                The product that is going to be re-chunked.

            adfs: Mapping[str,AuxiliaryDataFile]
                all the ADFs needed to process

            mode: mode to select

            chunks: Dict
                new chunks to be applied : {'rows':1000,'columns' : -1}
                -1 indicates the full size of the corresponding dimension.

            Returns
            -------
            Mapping[str, DataTree|DataTree]
                rechunked inputs using the provided dimensions sizes
            """
            chunks: Dict[Hashable, int] = kwargs["chunks"]
            eoproduct = inputs['l1']
            self.rechunk_all_variables(eoproduct, chunks)
            return {'l1_rechunked': eoproduct}

        @staticmethod
        def rechunk_all_variables(
            node: DataTree,
            chunks: Dict[Hashable, int],
        ) -> None:
            """
            Rechunk all variables in all datasets of the DataTree.
            In-place.
            """

            for _, subnode in node.subtree_with_keys:
                ds = subnode.ds
                if ds is None:
                    continue

                # Apply chunking per variable
                updated = {
                    name: da.chunk({dim: chunks[dim] for dim in da.dims if dim in chunks})
                    for name, da in ds.data_vars.items()
                }

                # Update only the chunked vars in place
                subnode.ds = ds.assign(updated)


- Then, one can build the second processing unit that is used to sum two DataArrays.

  If one wishes to implement an algorithm that can be reused in several processors, then one can implement
  this function in a generic manner and put it in a common module. This allows to compartmentalize a
  specific algorithm from the rest of the processor and thus to provide modular building blocks for the various processing stages.

  Example of a simple processing function (inside the processing unit) that sums two DataArrays of the input
  DataTree:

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
          Processing unit responsible of a computation on two DataArrays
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

              if my_eoproduct is None:
                  raise ValueError(f"Input product is None !!! {inputs}")

              # Get the chosen variables for the computation
              sensor1_data =  cast(da.Array,my_eoproduct['measurements/image/sensor1'].data)
              sensor2_data =  cast(da.Array,my_eoproduct['measurements/image/sensor2'].data)

              # Use the function
              final_data = da.map_blocks(sum_of_two, sensor1_data, sensor2_data, dtype=np.dtype("int16")).compute()
              # Create the output product for this processing unit
              result = DataTree(name="my_eoproduct_after_processvariable_unit")

              measurements = result["measurements"] = DataTree()
              image = result["measurements/image"] = DataTree()
              coordinates = result["coordinates"] = DataTree()

              # Copy measurements from sensor1 and sensor2
              image["measurements/image/sensor1"] = copy(my_eoproduct['measurements/image/sensor1'])
              image["measurements/image/sensor2"] = copy(my_eoproduct['measurements/image/sensor2'])

              # Add a new variable for the new processed data
              result.measurements.image['final_sensor'] = DataArray(name='final_sensor', data=final_data)

              return {'l1_sum_data': result}

  |br| Here are the main steps of this processing unit:

  * Extract the chosen variables for the computation
  * Use the Dask `map_blocks  <https://docs.dask.org/en/stable/generated/dask.array.map_blocks.html>`_ method which
    allows to map the function across all blocks of a Dask array and thus to parallelize the process.
    In this Dask method, one has to specify the function to use.
  * Create a new output DataTree (because one cannot make any changes directly on the input)
    and fill it with the necessary variables to be used (including the new variable ``final_data`` returned by the Dask processing).
    One can also copy variables from the input product and paste them into the new product if necessary.
  * Return the resulting product
  * Validate that the output is valid according to DataTree constraints

- One can now populate the main processor class by calling the various processing units just created:

  .. jupyter-execute::

      logger = logging.getLogger("proto_s3_olci")

      # Implementation of the processor
      class MyNewProcessor(EOProcessingUnit):
          def __init__(self,identifier: Any = ""):
            super().__init__(identifier)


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
              rechunking_unit = EORechunkingUnit()
              rechunked_data = rechunking_unit.run(inputs=inputs,adfs=None,chunks=chunks)

              # Processing unit 2: sum two DataArray up together
              process_variable_unit = ProcessVariablesUnit()
              final_data = process_variable_unit.run(inputs=rechunked_data)
              return final_data

(Optional) Create the computing model
-------------------------------------

See :ref:`processing_model` for more details.

This functionality is flagged as optional but highly recommended for real processors provided to external users.

The validation of the correct input variables attributes and so on are done using a Pydantic model.

To enable it you have to set the ``PROCESSOR_CONTRACT`` flag to ``True`` on your class implementing the
``EOProcessingUnit`` interface.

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
                    "is_iterable": true,
                    "spec": {
                    }
                },
                "in2": {
                    "type": "container",
                    "min_occurs": 1,
                    "spec": {
                      "product_type": "S01.*",
                      "sub_products": {},
                      "sub_containers": {}
                    }
                }
            },
            "adfs": {
                "adfADT.*": {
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
        PROCESSOR_CONTRACT = False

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
DataTree and the new chunk size to apply.

.. jupyter-execute::

    # Instantiate and run the new processor
    processor = MyNewProcessor()
    chunks = {'dim_0':10,'dim_1' : -1}
    final_product = processor.run_validating(inputs={'l1':new_eoproduct}, adfs=None, mode="default", chunks=chunks,
                       validation_mode = ValidationMode.NONE)
    final_product['l1_sum_data']

|

Once the processor is stopped, one can navigate in the output product and check that each
DataArray has been rechunked (click on the ``data`` section of each variable), and that a new variable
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


Task Table descriptions are JSON files provided by processors so they can be integrated
into an orchestration system. The Task Table JSON format is the new version of the legacy XML tasktables.
It provides a mechanism to request auxiliary files and products from a STAC catalog to build the processing payload.
See :ref:`tasktables` for the Airbus/COPRS specification resources used by CPM and for the CPM accessors.

The main request language is the CQL2-json. See this module for an implementation used in reference system : https://github.com/RS-PYTHON/pygeofilter

For each mode implemented in ``Class.MODES`` for a processor, a dedicated Task Table should be provided. The default implementation of ``MyNewProcessor.get_tasktable_description(mode)`` gets the file
``<MyNewProcessorPyFileFolder>/tasktables/<camel_to_snake(PROCESSOR_NAME)>_<mode>.json``, but you are free to implement your own version of this accessor if needed.

For example, for the ``NOMINAL`` mode of the L0 processor, you should provide this file: ``L0_module/tasktables/L0_NOMINAL.json``.



Example
--------

Please find below an example of processor template to use to initialize a processor repository:

* `CPM Example processor`_

.. _CPM Example processor: https://gitlab.eopf.copernicus.eu/cpm/processor-template


.. |br| raw:: html

      <br>
