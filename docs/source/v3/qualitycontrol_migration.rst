Quality control migration guide
============================================================================

Overview
--------

CPM V3 introduces a few controlled changes to EOQC checklist files in order
to align quality control resources with the new global versioning framework.

These changes improve:

- checklist traceability
- compatibility with processing versions
- controlled evolution of inspections over time
- reproducibility of historical quality checks

Checklist metadata versioning
-----------------------------

As described in the versioning migration guide, EOQC checklist files now
include explicit metadata indicating for which processing version they apply.

New required fields:

- ``identifier``
- ``version`` (checklist version)
- ``product_type``
- ``processing_version``

Example:

.. code-block:: json

    {
      "identifier": "DUMMY",
      "version": "1.0.0",
      "product_type": "DUMMY_PRODUCT_TYPE",
      "processing_version": "1.0.0",
      "inspection_list": {
        "example" : "1.0.0"
      }
    }

Why this changed
----------------

Historically, a checklist could implicitly apply to multiple processing
versions.

Although technically possible, this creates a risk of unintentionally
changing historical validation behavior when updating a checklist.

To preserve reproducibility, CPM V3 adopts the rule:

**One checklist compatibility target = one processing version**

This means:

- a checklist explicitly targets one ``processing_version``
- if several processing versions need support, separate checklist entries
  should be created
- previous product validations remain stable over time

This avoids modifying checks for previously generated products by mistake.

Checklist automatic selection
-----------------------------

For a given:

- ``product_type``
- ``processing_version``

CPM automatically selects the latest compatible checklist version.

Example:

- product type = ``S02MSIL1C``
- processing version = ``1.0.0``

If available:

- checklist ``1.0.0``
- checklist ``1.1.0``

Then checklist ``1.1.0`` is selected automatically.

Inspection versioning
---------------------

The ``inspection_list`` structure has also evolved.

Each inspection now references a target inspection version.

Example:

.. code-block:: json

    {
      "inspection_list": {
        "always_true": "1.0.0"
      }
    }

Meaning:

- inspection name = ``always_true``
- inspection implementation version = ``1.0.0``

Why this changed
----------------

This allows inspection implementations to evolve independently from older
checklists.

Without inspection versioning:

- updating an inspection implementation could silently change results of
  historical checklists

With inspection versioning:

- older checklists keep using the intended inspection version
- newer checklists may opt-in to newer inspection implementations
- results remain reproducible

Example future evolution:

.. code-block:: json

    {
      "inspection_list": {
        "always_true": "1.0.0",
        "new_statistical_check": "2.1.0"
      }
    }

Migration example
-----------------

Previous checklist format:

.. code-block:: json

    {
      "identifier": "DUMMY",
      "inspection_list": {
        "always_true": true
      }
    }

Updated CPM V3 format:

.. code-block:: json

    {
      "identifier": "DUMMY",
      "version": "1.0.0",
      "product_type": "DUMMY_PRODUCT_TYPE",
      "processing_version": "1.0.0",
      "inspection_list": {
        "always_true": "1.0.0"
      }
    }

Migration rules
---------------

When updating old EOQC checklist files:

1. Add ``version`` using SemVer format.
2. Add ``product_type``.
3. Add ``processing_version``.
4. Replace boolean / legacy inspection declarations with explicit
   inspection versions.
5. Ensure each checklist targets only one processing version.
6. Create new checklist versions instead of modifying historical ones.

Recommended naming convention
-----------------------------

Although not mandatory, versioned filenames are recommended.

Example:

.. code-block:: text

    S02MSIL1C_pv1.0.0_cv1.0.0.json

Where:

- ``pv`` = processing version
- ``cv`` = checklist version

Backward compatibility
----------------------

Some legacy checklist files may still load through custom compatibility
logic, but this is deprecated.

All new EOQC resources should use explicit product and inspection
versioning.
