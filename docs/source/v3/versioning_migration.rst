Versioning migration guide
============================================================================

Overview
--------

CPM V3 introduces a harmonized versioning mechanism across several
components:

- product metadata
- legacy mapping selection
- processing software provenance
- pydantic model validation files
- EOQC checklist configuration files

The objective is to make all produced products explicitly versioned and
traceable.

Processing versioning
---------------------

Products must now populate ``processing:version`` using the active
product convention's versioning rule. With the default STAC convention,
this is **Semantic Versioning (SemVer)**.

In CPM V3, this field is the runtime representation of the product
specification version on the ``tree.cpm`` accessor. In practice:

- documentation often says *processing version*
- the accessor property is ``tree.cpm.processing_version``

This can be done through the CPM accessor (recommended) or directly in the
STAC attributes.

Example:

.. code-block:: python

    root.cpm.processing_version = "1.0.0"

Which results in:

.. code-block:: json

    {
      "processing:version": "1.0.0"
    }

When converting a legacy product using mappings, users may explicitly force:

- the generated EOPF processing version
- the mapping version to use

If not specified, the default behavior is:

- select the latest compatible processing version
- select the latest compatible mapping version

from the configured mapping folder.

Product processing:software
---------------------------

``processing:software`` should now be populated according to the PFSD
recommendations.

Example:

.. code-block:: json

    {
      "processing:software": {
        "sentinel-1 level-1": "2.0.1",
        "EOPF CPM": "3.0.0",
        "EOPF SLC mapping model": "1.0.0",
        "EOPF GRD mapping model": "1.0.0"
      }
    }

To simplify this, a new module is available:

:py:mod:`eopf.product.versioning`

Example usage:

.. code-block:: python

    from eopf.product import versioning
    from xarray import DataTree

    root = DataTree()

    root.cpm.product_type = "S02MSIL1C"
    root.cpm.processing_version = "1.0.0"

    version_entry = versioning.get_version_info(
        root.cpm.product_type,
        root.cpm.processing_version,
    )

    from eopf.product.product_stac_convention import StacProductConvention

    StacProductConvention.add_version_entry(root, version_entry)

    print(StacProductConvention.processing_software(root))

This populates STAC software provenance metadata. Non-STAC product
formats may not implement the same software-provenance helpers.

When converting legacy products to DataTree EOPF products, this is done
automatically whenever the product exists in the versioning tables.

Versioning tables
-----------------

A new internal versioning registry is provided under:

.. code-block:: text

    eopf/product/versioning/

It stores informative metadata such as:

- first CPM version where a product was published
- common PFSD version
- specific PFSD version
- default mapping version
- default model version

The tables are informative metadata registries and are not intended to
replace runtime compatibility logic.

Model selection
---------------

The same versioning mechanism now applies to pydantic product models.

Model files now include additional metadata headers such as:

- ``product_type``
- ``processing_version``
- ``model_version``

``processing_version`` is validated and ordered by the active
``ProductConvention``. With the default ``StacProductConvention`` it is a
semantic version, but custom conventions can define another pattern.
``model_version`` remains semantic-versioned.

Example:

.. code-block:: json

    {
      "product_type": "S02MSIL1C",
      "processing_version": "1.0.0",
      "model_version": "1.0.0",
      "title": "S02MSIL1C model"
    }

For a given:

- ``product_type``
- ``processing_version``

the latest compatible model version is automatically selected.

A specific model version is not selected during automatic validation,
but can still be loaded manually if required.

Models generated from products with ``eopf model create`` now include
``model_version``. Generated models use ``1.0.0`` by default.

Dummy products can be generated from installed models with the same selection
rules:

.. code-block:: text

    eopf model generate S02MSIL1C --processing-version 1.0.0 --target-path dummy.zarr
    eopf model generate S02MSIL1C --processing-version 1.0.0 --model-version 1.2.0 --target-path dummy.zarr

or directly from a model file:

.. code-block:: text

    eopf model generate --model-path S02MSIL1C_pv1.0.0_mv1.0.0.json --target-path dummy.zarr

The generated dummy product is written as Zarr with the CPM Zarr writer by
default.

Recommended filename format:

.. code-block:: text

    <product_type>_pv<processing_version>_mv<model_version>.json

Example:

.. code-block:: text

    S02MSIL1C_pv1.0.0_mv1.0.0.json

EOQC checklist selection
------------------------

The same versioning principle now applies to EOQC checklist configuration
files.

Checklist files now contain:

- ``product_type``
- ``processing_version``
- ``version``

For a given:

- ``product_type``
- ``processing_version``

the latest compatible checklist version is automatically selected.

Unlike mappings, a specific checklist version is not selected through the
standard automatic workflow.

Additional EOQC-specific format changes are described in the dedicated
EOQC migration guide.

Mappings
--------

Mappings now support explicit version metadata.

Each mapping should now declare:

- ``product_type``
- ``processing_version``
- ``mapping_version``

Example:

.. code-block:: json

    {
      "product_type": "S02MSIL1C",
      "processing_version": "1.0.0",
      "mapping_version": "1.0.0"
    }

Recommended filename format:

.. code-block:: text

    <product_type>_pv<processing_version>_mv<mapping_version>.json

Example:

.. code-block:: text

    S02MSIL1C_pv1.0.0_mv1.0.0.json

Recognition block changes
-------------------------

The mapping ``recognition`` block has evolved.

Previous format:

.. code-block:: json

    {
    "recognition": {
      "function_uid": "rec_S02MSIL1C_PSD14",
      "product_type": "S02MSIL1C",
      "processing_version": "04.00"
    }
    }

New format:

.. code-block:: json

    {
    "recognition": {
      "function_uid": "rec_S02MSIL1C_PSD15",
      "function_params": {
        "processing_version": "05.00"
      }
    }
    }

Changes:

- ``product_type`` removed from recognition payload
- selector parameters moved into ``function_params``
- easier future extensibility

Migration summary
-----------------

When upgrading to CPM V3:

1. Populate ``processing:version`` using the active product convention's
   versioning rule. With the default STAC convention this is SemVer.
2. For STAC products, populate ``processing:software`` using version
   registry entries.
3. Add ``processing_version`` to mappings, models, EOQC checklists.
4. Add ``mapping_version`` to mappings.
5. Add ``model_version`` to models.
6. Ensure versioned filenames are used where possible.
7. Update custom recognition blocks to nested ``function_params`` format.
8. Update unit tests to validate latest-version automatic selection.

Backward compatibility
----------------------

Some older resources may still load depending on local custom logic,
but legacy non-versioned resources are deprecated.

New resources should always provide explicit version metadata.
