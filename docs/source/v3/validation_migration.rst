Validation migration guide
============================================================================

Overview
--------

CPM V3 introduces a harmonized versioning model for pydantic product and
container schemas.

These changes improve:

- explicit compatibility with processing versions
- reproducible historical validation
- independent evolution of model definitions
- simpler automatic model selection
- clearer metadata semantics

The same guiding rule used for EOQC checklists now applies here:

**One model compatibility target = one processing version**

A schema should target a single processing version rather than broad version
ranges or implicit compatibility groups.

STAC validation mode migration
------------------------------

CPM V3 no longer exposes STAC validation as a separate top-level
validation mode. STAC validation is now the default
``ProductConvention`` conformance check.

With the default ``StacProductConvention``, this means:

- previous STAC validation maps to ``ValidationMode.METADATA``
- product hierarchy checks remain ``ValidationMode.STRUCTURE``
- pydantic schema checks remain ``ValidationMode.MODEL``
- ``ValidationMode.FULL`` runs ``STRUCTURE | METADATA | MODEL``

Previous intent:

.. code-block:: python

    # Validate STAC metadata.
    product.validate(validation_mode=ValidationMode.STAC)

Updated CPM V3 usage:

.. code-block:: python

    from eopf.product.datatree_validation import ValidationMode

    product.cpm.validate(validation_mode=ValidationMode.METADATA)

For workflows that previously combined product structure and STAC
metadata validation, request both flags explicitly:

.. code-block:: python

    product.cpm.validate(
        validation_mode=ValidationMode.STRUCTURE | ValidationMode.METADATA,
    )

The name ``METADATA`` is intentional: this validation step is
implemented by the active product convention. For the default
``StacProductConvention`` it validates STAC metadata and extension
conformance. A custom product convention may implement different
conformance rules.

Model metadata versioning
-------------------------

Model files now include explicit metadata headers describing the target
resource and schema version.

New required metadata fields:

- ``product_type``
- ``processing_version``
- ``model_version``

Example:

.. code-block:: json

    {
      "product_type": "S02MSIL1C",
      "processing_version": "1.0.0",
      "model_version": "1.0.0",
      "title": "S02MSIL1C model"

    }

Where:

- ``product_type`` identifies the targeted EOPF product/container type
- ``processing_version`` identifies the compatible product specification version
- ``model_version`` identifies the schema definition version itself

``processing_version`` validation and ordering are now provided by the
active ``ProductConvention``. The default ``StacProductConvention`` uses
semantic versioning, but custom conventions may accept mission-specific
version strings. ``model_version`` remains semantic-versioned because it
versions the CPM model definition.

Automatic model selection
-------------------------

For a given:

- ``product_type``
- ``processing_version``

CPM automatically selects the latest compatible ``model_version``.

Example:

Available models:

- ``S02MSIL1C_pv1.0.0_mv1.0.0.json``
- ``S02MSIL1C_pv1.0.0_mv1.1.0.json``

Then the automatically selected schema is:

- ``model_version = 1.1.0``

A specific model version is not selected in the default automatic workflow,
but it can still be loaded manually if required.

Field changes
-------------

The metadata keys used in model headers have been simplified.

Previous fields:

- ``product_type_regex``
- ``container_type_regex``

New fields:

- ``product_type``

This means the **top-level model selection** is now based on a single
explicit type rather than regex pattern matching.

Previous example:

.. code-block:: json

    {
      "product_type_regex": "^S02MSIL1C$"
    }

or

.. code-block:: json

    {
      "container_type_regex": "^S02MSI___$"
    }

Updated CPM V3 format:

.. code-block:: json

    {
      "product_type": "S02MSIL1C"
    }

and for containers:

.. code-block:: json

    {
      "product_type": "S02MSI___"
    }

Top-level selection behavior
----------------------------

CPM V3 now uses deterministic explicit matching for selecting the schema file.

For the root validated object:

- exact ``product_type`` match is used
- no regex matching is performed
- one schema targets one top-level product/container type

This ensures stable and predictable schema resolution.

Sub-product and sub-container behavior
--------------------------------------

Regex behavior is still supported **inside container schemas** for nested
elements such as child products or child containers.

This means that once the top-level container model has been selected via
explicit ``product_type``, internal compatibility rules may still use regex
matching for contained resources.

Example:

.. code-block:: json

    {
      "product_type": "S02MSI___",
      "sub_products": {
        "tiles": {
          "product_type": "^S02MSIL1C$"
        }
      }
    }

In this case:

- the root container model is selected using exact match
- nested child products may still use regex matching

Why this hybrid behavior exists
-------------------------------

Top-level selection benefits from strict determinism.

Nested structures benefit from regex flexibility because:

- containers may hold repeated homogeneous resources
- families of internal child types may be valid
- schemas remain compact for structured collections

So CPM V3 applies:

- exact matching at top level
- optional regex matching for internal nested members

Why this changed
----------------

We now want the same deterministic compatibility rule used elsewhere:

**One top-level model = one product type**

instead of:

- one regex matching many possible top-level types
- hidden compatibility expansion
- accidental matching of future resources

Benefits:

- deterministic model selection
- simpler metadata
- clearer maintenance
- reduced ambiguity
- safer long-term evolution

Container models
----------------

Container schemas follow the same metadata mechanism.

The previous field:

- ``container_type_regex``

is replaced by:

- ``product_type``

This unifies products and containers under the same metadata contract.

Migration example
-----------------

Previous model file:

.. code-block:: json

    {
      "product_type_regex": "^S02MSIL1C$",
      "title": "Legacy schema"
    }

Updated CPM V3 model:

.. code-block:: json

    {
      "product_type": "S02MSIL1C",
      "processing_version": "1.0.0",
      "model_version": "1.0.0",
      "title": "CPM V3 schema"
    }

Container migration:

.. code-block:: json

    {
      "product_type": "S02MSI___",
      "processing_version": "1.0.0",
      "model_version": "1.0.0"
    }

Recommended filename format
---------------------------

Versioned filenames are strongly recommended.

.. code-block:: text

    <product_type>_pv<processing_version>_mv<model_version>.json

Example:

.. code-block:: text

    S02MSIL1C_pv1.0.0_mv1.0.0.json

Migration rules
---------------

When upgrading legacy model files:

1. Replace ``product_type_regex`` with ``product_type`` for top-level models.
2. Replace ``container_type_regex`` with ``product_type``.
3. Keep regex matching only for nested sub-products or sub-containers if needed.
4. Add ``processing_version`` using the active product convention's versioning rule.
5. Add ``model_version`` using SemVer.
6. Restrict each model to a single top-level product/container type.
7. Restrict each model to a single processing version.
8. Publish a new ``model_version`` when evolving schema content.
9. Rename files using the versioned naming convention.

Backward compatibility
----------------------

Some legacy regex-based top-level model files may still load through
compatibility logic, but this is deprecated.

All new models should use explicit:

- ``product_type``
- ``processing_version``
- ``model_version``

metadata, while nested members may still rely on regex matching where
appropriate.
