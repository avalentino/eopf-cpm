.. _processing_model:

Processing model user guide
============================

Introduction
---------------

The processing model helps you **protect your processing pipeline** by
ensuring that:

-  Inputs are correct
-  Outputs follow expectations
-  ADFs are valid and usable
-  Parameters are consistent

It allows you to **fail early with explicit errors** instead of
debugging late failures.


Quick Start
--------------

Once you have defined a processing model for your EOProcessingUnit and activated it by setting a "version" and "name"
to it, the ``run_validating`` method will validate the run parameters by passing all the "run" parameters to this validation
function:

.. code:: python

   validate_run_parameters(
       model,
       inputs={"in1": product},
       adfs={"calibration": adf},
       chunk=128,
       validate_product_model=True,
   )

It will then apply the checks defined in the processing model and log all the anomalies.
If any anomaly is detected the processing will not be started.

If ``validate_product_model`` is true, it will apply the product models available in the model on the
corresponding inputs.

On ``EOProcessingUnit``, the processing contract is now exposed through
``processor_contract()`` and enabled with the ``PROCESSOR_CONTRACT`` class
flag.

.. code:: python

   class MyProcessor(EOProcessingUnit):
       PROCESSOR_NAME = "MyProcessor"
       PROCESSOR_VERSION = "1.0.0"
       PROCESSOR_CONTRACT = True

   model = MyProcessor.processor_contract()

The old ``processing_model()`` accessor has been removed.


Iterable Handling
--------------------

If an input is tagged as 'Iterable' in the model, then the input provided should be an Iterable.
However, given the nature of Iterable in Python that can be Generators (consumable only once) the validation will
not try to validate the iterable products and it is up to the processor to apply validation on received products.


Core Idea
------------

You define a **contract** (``EOProcessingModel``) in a Json file or in the ProcessingUnit, and validation
ensures everything matches it before execution.



Defining a Model Manually
----------------------------

.. code:: python

   model = EOProcessingModel(
       available_modes=["fast"],
       default_mode="fast",
       modes_config={
           "fast": ModeConfig(
               inputs={"in1": DataTypeModel(type="product", spec=product_spec)},
               parameters={"chunk": ParameterSpec(value_type="int")},
           )
       },
   )


``DataTypeModel.spec`` contains the model used to validate the corresponding
data object. For product-like data, this specification is either an
:class:`eopf.product.datatree_product_model.EOProductModel` or an
:class:`eopf.product.datatree_container_model.EOContainerModel`, depending on whether the
declared input/output is a product or a container.

See also the product and container model definitions in the
:ref:`product_validation` guide.


Generating Models Automatically
----------------------------------

.. code:: python

   model = get_model_from_params(
       inputs={"in1": [product1, product2]},
       adfs={"calibration": adf},
       chunk=128,
   )

Infers: - product/container - iterable - parameter types - ADF
structure

.. note::

   The generated model is not production proof and might necessitate some adjustments to be generic enought.


Import / Export Models (JSON & dacite-like workflows)
--------------------------------------------------------

The validation models are fully serializable.

Export to JSON
~~~~~~~~~~~~~~

.. code:: python

   json_str = model.model_dump_json(indent=4)

Or to file:

.. code:: python

   with open("model.json", "w") as f:
       f.write(model.model_dump_json(indent=4))



Import from JSON
~~~~~~~~~~~~~~~~

.. code:: python

   from eopf.common.file_utils import load_json_file

   data = load_json_file("model.json")
   model = EOProcessingModel(**data)


Why this is powerful
~~~~~~~~~~~~~~~~~~~~

-  Generate once → reuse everywhere
-  Store models alongside processors
-  Version control your validation contracts
-  Reproduce runs exactly


APIs
-----


Validating Inputs
~~~~~~~~~~~~~~~~~~~~~~~

.. code:: python

   validate_input_models(model, {"in1": product})


Validating ADFs
~~~~~~~~~~~~~~~~~~~

.. code:: python

   validate_adf_models(model, {"calibration": adf})



Validating Parameters
~~~~~~~~~~~~~~~~~~~~~~~~~

.. code:: python

    validate_run_parameters(model, inputs=inputs,  adfs=adfs,   chunk=128 )

Common Errors
----------------

-  Wrong mode
-  Missing input
-  Invalid type
-  Too many inputs


Best Practices
-----------------

| ✔ Use ``get_model_from_params()`` for prototyping
| ✔ Export models to JSON for reuse
| ✔ Validate before running
| ✔ Keep generators opaque


API Reference
=============

The following API sections can be included directly in the Sphinx documentation
to expose the validation module reference alongside the user guide.


Core Models
-----------

.. autoclass:: eopf.computing.validation.EOProcessingModel

.. autoclass:: eopf.computing.validation.ModeConfig

.. autoclass:: eopf.computing.validation.DataTypeModel

.. autoclass:: eopf.computing.validation.ParameterSpec

.. autoclass:: eopf.computing.validation.AdfSpec

.. autoclass:: eopf.computing.validation.AdfRegexSpec

Validation Functions
--------------------

.. autofunction:: eopf.computing.validation.validate_run_parameters

.. autofunction:: eopf.computing.validation.validate_input_models

.. autofunction:: eopf.computing.validation.validate_output_models

.. autofunction:: eopf.computing.validation.validate_adf_models

.. autofunction:: eopf.computing.validation.validate_input_keys

.. autofunction:: eopf.computing.validation.validate_adf_keys

Utilities
---------

.. autofunction:: eopf.computing.validation.get_model_from_params

.. autofunction:: eopf.computing.validation.get_mandatory_input_list

.. autofunction:: eopf.computing.validation.get_mandatory_adf_list

.. autofunction:: eopf.computing.validation.get_provided_output_list
