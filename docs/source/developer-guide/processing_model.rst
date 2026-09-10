.. _processing_model:

Processing model user guide
===========================

A processing model is the contract of an :class:`~eopf.computing.abstract.EOProcessingUnit`.
It describes the accepted inputs, auxiliary data files (ADFs), runtime
parameters and expected outputs for each processing mode. Contracts can
describe product metadata and variables as well as the names and number of
objects passed to a processor.

The contract is an ``EOProcessingModel``, serialized as JSON or constructed
with Pydantic. It does not implement scientific quality checks or verify ADF
file contents; those checks belong in processors or additional validation
steps.


Complete contract example
-------------------------

This contract has two independent processing modes. The default ``standard``
mode accepts one input product, optional reference products and one
calibration ADF. The ``batch`` mode accepts an iterable through one input key.

.. code-block:: json

   {
     "available_modes": ["standard", "batch"],
     "default_mode": "standard",
     "modes_config": {
       "standard": {
         "inputs": {
           "input_product": {
             "type": "product",
             "min_occurs": 1,
             "max_occurs": 1,
             "spec": {
               "variables": {
                 "/measurements/radiance": {
                   "dtype": "float32",
                   "dims": ["rows", "columns"],
                   "required": true
                 }
               },
               "attrs_schema": {
                 "$schema": "https://json-schema.org/draft/2020-12/schema",
                 "type": "object",
                 "required": ["other_metadata"],
                 "properties": {
                   "other_metadata": {
                     "type": "object",
                     "required": ["quality_level"],
                     "properties": {
                       "quality_level": {
                         "type": "integer",
                         "minimum": 0,
                         "maximum": 3
                       }
                     }
                   }
                 }
               }
             }
           },
           "reference_[0-9]+": {
             "type": "product",
             "min_occurs": 0,
             "max_occurs": 2,
             "spec": {}
           }
         },
         "adfs": {
           "calibration": {
             "min_occurs": 1,
             "max_occurs": 1,
             "spec": {
               "path_pattern": ".*[.]nc",
               "required_adf_params": ["revision"]
             }
           }
         },
         "outputs": {
           "result": {
             "type": "product",
             "min_occurs": 1,
             "max_occurs": 1,
             "spec": {
               "variables": {
                 "/measurements/radiance": {
                   "dtype": "float32",
                   "dims": ["rows", "columns"]
                 }
               }
             }
           }
         },
         "parameters": {
           "chunk": {
             "value_type": "int",
             "min_value": 1,
             "max_value": 4096
           },
           "method": {
             "value_type": "str",
             "allowed_values": ["nearest", "linear"]
           },
           "label": {
             "required": false,
             "value_type": "str",
             "pattern": "[A-Za-z][A-Za-z0-9_]*"
           }
         }
       },
       "batch": {
         "inputs": {
           "products": {
             "type": "product",
             "is_iterable": true,
             "max_occurs": 1,
             "spec": {}
           }
         },
         "outputs": {
           "results": {
             "type": "product",
             "is_iterable": true,
             "max_occurs": 1,
             "spec": {}
           }
         },
         "parameters": {
           "chunk": {
             "value_type": "int",
             "min_value": 1
           }
         }
       }
     }
   }

Each mode supplies its own ``inputs``, ``adfs``, ``outputs`` and
``parameters`` mappings. Omitted mappings default to empty mappings; they do
not inherit declarations from another mode. Unexpected input, output, ADF
and parameter names are rejected.


Attach a contract to a processor
-------------------------------

For a processor named ``RadianceProcessor`` with version ``1.0.0``,
place the JSON contract in ``models/radiance_processor_1.0.0.json`` beside
the Python module defining the processor.

.. code-block:: text

   my_package/
       radiance.py
       models/
           radiance_processor_1.0.0.json

Declare the contract metadata on the existing processor implementation:

.. code-block:: python

   from eopf.computing.abstract import EOProcessingUnit

   class RadianceProcessor(EOProcessingUnit):
       PROCESSOR_NAME = "RadianceProcessor"
       PROCESSOR_VERSION = "1.0.0"
       PROCESSOR_CONTRACT = True

       # Implement run() with the inputs and outputs declared in the contract.

   model = RadianceProcessor.processor_contract()

The loader uses snake-case processor name and version to construct the JSON
filename. Loading happens when the subclass is defined, provided name and
version are non-empty and contract loading is enabled. A missing contract
file raises an error. ``PROCESSOR_CONTRACT`` defaults to ``True``; set it
to ``False`` for a processor without automatic contract loading.
The old ``processing_model()`` accessor has been removed.

Calling ``run_validating()`` performs the following steps:

1. Resolve the requested processing mode, using ``default_mode`` when omitted.
2. Validate inputs, ADFs and parameters against that mode's contract.
3. Call ``run()`` only if the preconditions pass.
4. Validate the returned outputs against the same mode's output contract.
5. Apply the separate output-product checks selected by ``validation_mode``.

Contract failures raise ``EOComputingModelError``. Output contract failures
occur after execution; they do not undo work already performed by the processor.
Calling ``run()`` directly bypasses this wrapper.

.. note::

   Three different concepts use the word mode:

   * Processing ``mode`` selects a named contract, such as ``standard``.
   * ``run_validating(validation_mode=...)`` selects additional output-product
     checks and defaults to ``ValidationMode.STRUCTURE``. Setting it to
     ``ValidationMode.NONE`` does not disable processing-contract checks.
   * Product-model matching uses ``EXACT``, ``AT_LEAST`` or ``ANY``.
     Currently processing-contract validation always selects ``AT_LEAST``
     for both input and output product/container specifications. These
     specifications do not currently expose a model-owned matching mode.

Every name in ``available_modes`` must have an entry in ``modes_config``,
and ``default_mode`` must be an available mode. An unknown requested mode
raises an error.


Names, occurrence limits and iterables
-------------------------------------

Input, output and ADF mapping keys are regular expressions, matched with
Python ``re.fullmatch``. A plain name such as ``input_product`` matches
that name only. ``reference_[0-9]+`` matches ``reference_1`` and
``reference_12``; this is regex syntax, not a shell glob.

Each declaration has these occurrence fields:

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Field
     - Default
     - Meaning
   * - ``min_occurs``
     - ``1``
     - Minimum number of matching mapping keys; ``0`` makes the entry optional.
   * - ``max_occurs``
     - ``null``
     - Maximum matching keys; ``null`` means unlimited. A finite maximum
       must be at least 1 and no smaller than the minimum.
   * - ``is_iterable``
     - ``false``
     - Inputs and outputs only: whether the value must be an iterable.

Avoid overlapping name patterns. The first matching declaration supplies
the value constraints, while occurrence counting considers every pattern
independently.

Occurrence limits count mapping keys, not products inside an iterable.
For example, ``{"products": [product1, product2]}`` has one matching
``products`` entry. ``min_occurs: 1`` does not require that list to
contain any items.

With ``is_iterable: true``, runtime validation checks that the value is
iterable but does not consume or validate its elements. This applies to
lists as well as generators, on both inputs and outputs. The processor
must validate individual elements when needed. A single ``DataTree``,
string, bytes object or mapping is not treated as a product iterable.


Product, container and variable constraints
------------------------------------------

Each ``DataTypeModel`` declares ``type: product`` or ``type: container``
and a ``spec`` parsed respectively as ``EOProductModel`` or
``EOContainerModel``.

Product specifications can constrain:

* ``product_type`` using a full-match regex and ``processing_version``
  using an exact value.
* Variables by their full paths, such as ``/measurements/radiance``.
* Each variable's ``dtype``, ordered ``dims``, ``required`` flag and attributes.
* Product attributes through ``attrs`` and/or ``attrs_schema``.

Container specifications additionally declare ``sub_products`` and
``sub_containers``, keyed by child-name regexes, with nested product or
container specifications. Container attributes use the same constraint
mechanisms. See :ref:`product_validation` for the model format.

Under the current ``AT_LEAST`` behavior, missing required variables or
children are rejected, while additional variables and children are allowed.
An existing declared variable is checked even when ``required: false``.
Dimension order matters. Occurrence limits on processor input keys remain
separate from ``required`` flags inside their product specifications.

Standalone validation functions default to ``validate_product_model=False``.
Set it to ``True`` to check nested product/container specifications,
including metadata. ``run_validating()`` enables it automatically.
Without it, single values are checked as ``DataTree`` objects, but their
product/container kind and nested model constraints are not validated.


Attribute constraints
~~~~~~~~~~~~~~~~~~~~~

**Prefer JSON Schema (``attrs_schema``) for new attribute constraints.**
It provides more control than ``attrs``: types, enumerations, numeric bounds,
string patterns, nested objects and lists, required fields and extra-field
policies. This preference concerns attributes, not runtime ``ParameterSpec``
rules or variable dtype/dimension constraints.

See the `JSON Schema specification (Draft 2020-12)
<https://json-schema.org/draft/2020-12>`__ and
`Understanding JSON Schema
<https://json-schema.org/understanding-json-schema/>`__ for examples.

Product, container and variable models support both formats:

* ``attrs_schema``: a JSON Schema applied to the object's attributes.
* ``attrs``: a supported mapping of dictionary paths to ``AttributeModel`` constraints.

JSON Schema does not use ``EXACT``, ``AT_LEAST`` or ``ANY``. Its ``required``,
``additionalProperties`` and ``minItems`` rules apply unchanged, even in
``ANY`` mode. Define the desired attribute strictness in the schema itself.
If both formats are supplied, both are validated.

Legacy ``attrs`` entries support ``required`` (default ``true``),
``dont_look_under`` (default ``false``) and ``value_regex``.
For example, inside a product ``spec``:

.. code-block:: json

   {
     "attrs": {
       "other_metadata/status": {
         "required": true,
         "value_regex": "READY|VALIDATED"
       },
       "other_metadata/comment": {
         "required": false
       }
     }
   }

``value_regex`` performs a full match on the string representation of the
attribute value. ``dont_look_under`` suppresses extra-descendant checks in
``EXACT`` matching; it does not disable explicitly declared descendant
constraints. Legacy paths traverse dictionaries; list indices and wildcard
paths are not currently supported.

Use ``attrs_schema`` for typed values, enumerations, numeric ranges and
nested arrays. The complete contract above requires integer
``other_metadata/quality_level`` between 0 and 3. A schema for repeated
acquisition metadata can instead be assigned to ``attrs_schema``:

.. code-block:: json

   {
     "$schema": "https://json-schema.org/draft/2020-12/schema",
     "type": "object",
     "required": ["acquisitionInformation"],
     "properties": {
       "acquisitionInformation": {
         "type": "array",
         "minItems": 1,
         "items": {
           "type": "object",
           "required": ["instrument"],
           "properties": {
             "instrument": {
               "type": "object",
               "required": ["sensorType"],
               "properties": {
                 "sensorType": {
                   "type": "string",
                   "enum": ["OPTICAL", "RADAR"]
                 }
               }
             }
           }
         }
       }
     }
   }

The sensor values above are illustrative. ``items`` checks every acquisition
entry; ``minItems: 1`` also rejects an empty list. Nest this schema under
the appropriate ``properties`` declarations when acquisition information
lives deeper in the metadata.

.. important::

   Currently ``attrs_schema`` is enforced as written, independently of
   ``EXACT`` / ``AT_LEAST`` / ``ANY``. Its ``required`` and
   ``additionalProperties`` rules are not relaxed by the matching mode.
   If both ``attrs`` and ``attrs_schema`` are supplied, both are validated.

   ``value_type``, ``allowed_values``, ``min_value`` and ``max_value``
   are runtime ``ParameterSpec`` fields, not currently supported
   ``AttributeModel`` constraints. Use JSON Schema keywords for attribute
   value constraints.


Runtime parameter constraints
-----------------------------

``ModeConfig.parameters`` describes keyword arguments passed to ``run()``.
Parameter names are literal keys, not regex patterns. Unrecognized parameters
are rejected. Optional parameters may be absent; the contract does not supply
runtime default values.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Behavior
   * - ``required``
     - Defaults to ``true``; set ``false`` to allow omission.
   * - ``value_type``
     - ``int``, ``float``, ``str`` or ``bool``; omitted means no type check.
       No coercion is performed. ``float`` accepts integers too;
       numeric types exclude booleans.
   * - ``allowed_values``
     - Value must belong to the supplied list.
   * - ``min_value``, ``max_value``
     - Inclusive numeric bounds. Specify a numeric ``value_type`` to
       ensure non-numeric values are rejected.
   * - ``pattern``
     - Full-match regex for string values.

``allowed_values`` and ``pattern`` cannot be combined. A declared
``pattern`` permits only ``value_type: str`` or an omitted type.
Bounds permit only ``int``, ``float`` or an omitted type, and
``min_value`` cannot exceed ``max_value``. Inconsistent declarations fail
when the processing model is loaded.


Auxiliary data files
--------------------

ADFs use ``AdfRegexSpec`` for name matching and occurrence limits, with an
``AdfSpec`` under ``spec``. Runtime values must be ``AuxiliaryDataFile``
instances:

.. code-block:: python

   from eopf.computing.types import AuxiliaryDataFile

   calibration = AuxiliaryDataFile(
       name="calibration",
       path="/data/calibration.nc",
       adf_params={"revision": "1"},
   )

The validator checks a non-empty string path, optionally full-matched against
``path_pattern``, and the presence of keys listed in ``required_adf_params``.
It does not open the file, check its existence, or validate the values of
``adf_params``.

Use ``AdfRegexSpec.min_occurs=0`` to make an ADF optional.
The existing ``AdfSpec.required`` field does not control occurrence
validation; occurrence checks use the outer ``min_occurs`` and
``max_occurs`` fields.


Standalone validation and errors
--------------------------------

Load the complete JSON contract above from a file:

.. code-block:: python

   from pathlib import Path
   from eopf.computing.validation import (
       EOProcessingModel,
       validate_run_parameters,
       validate_output_models,
   )

   model = EOProcessingModel.model_validate_json(
       Path("models/radiance_processor_1.0.0.json").read_text()
   )

For an existing input ``DataTree`` named ``product``, validate a call without
executing the processor:

.. code-block:: python

   anomalies = validate_run_parameters(
       model,
       inputs={"input_product": product},
       mode="standard",
       adfs={"calibration": calibration},
       chunk=128,
       method="linear",
       validate_product_model=True,
       raises=False,
   )
   for anomaly in anomalies:
       print(anomaly.category, anomaly.description)

To execute an implemented ``RadianceProcessor`` with those same checks:

.. code-block:: python

   processor = RadianceProcessor()
   outputs = processor.run_validating(
       inputs={"input_product": product},
       mode="standard",
       adfs={"calibration": calibration},
       chunk=128,
       method="linear",
   )

The default ``raises=True`` raises ``EOComputingModelError`` when validation
finds anomalies. ``raises=False`` returns them instead; it does not suppress
model-definition errors or an invalid processing mode. Anomalies are grouped
as ``INPUT``, ``OUTPUT``, ``ADF`` or ``PARAMETER``.

For the complete example, assuming all other constraints pass:

.. list-table::
   :header-rows: 1
   :widths: 55 45

   * - Scenario
     - Result
   * - Required radiance variable, integer quality level 2, ``chunk=128``,
       ``method="linear"``, calibration ADF present
     - Passes
   * - Missing ``input_product``
     - Input occurrence failure
   * - Three keys matching ``reference_[0-9]+``
     - Input maximum-occurrence failure
   * - ``chunk=0`` or ``chunk="128"``
     - Parameter bound or type failure
   * - Quality level 4, or missing ``quality_level``
     - Input attribute-schema failure
   * - No ``result`` output after execution
     - Output occurrence failure

Output validation is a separate standalone call. Given a returned
``result_product``:

.. code-block:: python

   validate_output_models(
       model,
       outputs={"result": result_product},
       mode="standard",
       validate_product_model=True,
   )

``validate_input_models()`` and ``validate_adf_models()`` check only their
respective contract sections. ``validate_input_keys()`` and
``validate_adf_keys()`` check names and occurrence counts without data
objects. None of these standalone functions executes a processor.


Constructing and generating models
----------------------------------

The same contract can be built in Python:

.. code-block:: python

   from eopf.computing.validation import (
       EOProcessingModel, ModeConfig, DataTypeModel, ParameterSpec,
   )
   from eopf.product.datatree_product_model import EOProductModel

   model = EOProcessingModel(
       available_modes=["standard"],
       default_mode="standard",
       modes_config={
           "standard": ModeConfig(
               inputs={
                   "input_product": DataTypeModel(
                       type="product",
                       spec=EOProductModel(),
                       max_occurs=1,
                   )
               },
               parameters={
                   "chunk": ParameterSpec(value_type="int", min_value=1)
               },
           )
       },
   )

For an initial model inferred from existing runtime inputs:

.. code-block:: python

   from eopf.computing.validation import get_model_from_params

   inferred = get_model_from_params(
       inputs={"input_product": product},
       mode="standard",
       adfs={"calibration": calibration},
       chunk=128,
   )

Generation infers product/container specifications, iterable flags, primitive
parameter types and ADF path/parameter-key constraints. It does not infer
output contracts, useful parameter ranges or allowed-value lists. Review
and generalize the result before using it as a processor contract.

.. warning::

   Generation inspects the first item of each iterable. For a one-shot
   generator, this consumes that item. Empty iterables cannot be inferred.
   This differs from runtime validation, which does not inspect iterable
   elements.

Export either manually constructed or inferred models with Pydantic:

.. code-block:: python

   from pathlib import Path

   Path("model.json").write_text(model.model_dump_json(indent=2))
   restored = EOProcessingModel.model_validate_json(
       Path("model.json").read_text()
   )

The introspection helpers ``get_mandatory_input_list()``,
``get_mandatory_adf_list()`` and ``get_provided_output_list()`` return
declaration patterns whose minimum occurrence is greater than zero for the
selected mode. They do not expand regexes into concrete runtime names.


API reference
-------------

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
