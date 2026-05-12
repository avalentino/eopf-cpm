Roadmap to CPM V3: A New Foundation
===================================

The Vision
----------

CPM V3 represents a fundamental transformation of the CPM library—a
strategic refactoring designed to ensure long-term maintainability,
broader ecosystem compatibility, and a streamlined developer experience.

At its core, this release embraces a pivotal shift:
**CPM V3 retires custom core data structures**
(``EOProduct``, ``EOContainer``, ``EOGroup``, ``EOVariable``)
in favor of the widely adopted **xarray DataTree** ecosystem.

This is more than a technical migration: it is a long-term commitment to
interoperability, sustainability, and simpler APIs.

--------------

What’s Changing
---------------

DataTree-First Architecture
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Processors now receive and produce **xarray DataTree** objects directly.

This applies across the full processing chain, including:

- EO processing units
- EOQC (Earth Observation Quality Control)
- Validation workflows
- Reading and writing pipelines

To preserve CPM-specific features, CPM V3 introduces **xarray CPM
accessors** that provide high-level EO helpers directly on DataTrees.

These accessors expose capabilities such as:

- Product type and version
- Container helpers
- Product identifiers
- Processing history
- Processing software metadata
- EO structure helpers
- And more

--------------

API Simplifications
-------------------

Data Management
~~~~~~~~~~~~~~~

| **Out:** ``EOContainer``, ``EOProduct``, ``EOVariable``, ``EOGroup``
| **In:** ``DataTree``, ``Dataset``, ``DataArray``

Opening Modes
~~~~~~~~~~~~~

| **Out:** ``OpeningInfo`` and custom open modes
| **In:** Standard Python / Xarray style semantics
  (``"r"``, ``"w"``, ``"a"``, etc.)

Unified I/O Entry Points
~~~~~~~~~~~~~~~~~~~~~~~~

CPM V3 simplifies product access through two main functions:

- ``eopf.open_datatree()``
- ``eopf.write_datatree()``

This replaces the historical Store abstraction and low-level handling.

Reader and writer registries allow CPM-specific engines while preserving
fallback compatibility with Xarray backends.

Zarr V3 Compatibility
~~~~~~~~~~~~~~~~~~~~~

CPM V3 supports **Zarr V3**.

Release **3.0.0rc2** is the first release candidate able to both:

- read Zarr V3 products
- write Zarr V3 products

CPM continues to follow Xarray ecosystem maturity regarding advanced
Zarr features and backend evolution.

SAFE Support
~~~~~~~~~~~~

SAFE legacy products remain supported through CPM dedicated readers.

When a SAFE product is detected, ``eopf.open_datatree()`` automatically
selects the appropriate CPM SAFE reader.

Masking & Scaling
~~~~~~~~~~~~~~~~~

| **Out:** CPM-managed masking / scaling logic
| **In:** Delegated to Xarray / CF conventions

SAFE readers populate relevant metadata attributes but transformations
are no longer implicitly managed by CPM internals.

Attribute Management
~~~~~~~~~~~~~~~~~~~~

| **Out:** Dual attribute dictionaries and custom wrappers
| **In:** Native Xarray attribute storage

Path Management
~~~~~~~~~~~~~~~

CPM V2 exposed ``AnyPath`` broadly across APIs.

CPM V3 restricts path abstraction usage to lower-level internals,
following the philosophy of Xarray / Zarr ecosystems.

``AnyPath`` remains available when needed from:

.. code-block:: python

   from eopf.common.file_utils import AnyPath

The V3 ``AnyPath`` API makes the path split explicit:

- ``any_path.fs_path`` is the path inside the active fsspec filesystem.
- ``any_path.url`` is the user-facing URL, including protocol when applicable.

For S3, ``fs_path`` is the normalized ``bucket/key`` form and ``url`` is the
normalized ``s3://bucket/key`` form.

The former ``any_path.path`` and ``any_path.original_url`` attributes are
removed. This is an intentional breaking change to avoid ambiguity for remote
filesystems such as S3.

Versioned Product Ecosystem
~~~~~~~~~~~~~~~~~~~~~~~~~~~

CPM V3 introduces a clearer versioning model around:

- product specification versions
- mapping versions
- validation model versions
- EOQC checklist versions

This improves traceability and controlled evolution of products and tools.

Mapping System Modernization
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Legacy-to-EOProduct conversion mappings are now version-aware.

Mappings can declare:

- target ``product_type``
- target ``processing_version``
- ``mapping_version``

When several mappings exist, CPM can automatically select the latest
compatible version or an explicitly requested one.


--------------

Why This Matters
----------------

========================== ==================================
Before (V2)                After (V3)
========================== ==================================
Custom EOProduct hierarchy Native xarray DataTree
Proprietary handling       Ecosystem-standard patterns
Complex Store APIs         open_datatree / write_datatree
Zarr V2 focused            Zarr V2 + Zarr V3
Separate QC flows          Unified DataTree workflows
Custom metadata handling   Accessor-based metadata APIs
Higher maintenance cost    Sustainable long-term foundation
========================== ==================================

--------------

Migration Path
--------------

We are committed to providing migration tooling, documentation and
practical support to ease the transition from CPM V2 to CPM V3.

This includes:

- Migration guides
- Updated examples
- Processor adaptation patterns
- Mapping migration guidance
- Validation model guidance

Most existing workflows can migrate progressively.

--------------

Release Strategy
----------------

To ensure stability, transparency and early feedback, CPM V3 follows a
release-candidate based process.

Before each official CPM V3 release, one or more release candidates are
published (for example ``3.0.0rc1``, ``3.0.0rc2``).

These releases are intended to:

- Validate major architectural changes
- Let downstream teams test real workloads early
- Detect ecosystem integration issues
- Reduce risk before operational deployment

Release candidates evolve iteratively from feedback until promoted to a
stable final release.

Current Milestone
~~~~~~~~~~~~~~~~~

**3.0.0rc3** includes:

Features
^^^^^^^^

- Implement product versioning and mapping versioning (#981)
- Make the Product Interface interchangeable (#1063)
- Support multiple Dask schedulers in triggering: multithreaded,
  multiprocessing, synchronous, and distributed (#1029)
- Improve error reporting for missing mandatory inputs or ADFs (#1028)
- Move Dask/Distributed out of the main target to make it optional (#1027)
- Add option to forward worker logs from Dask (#1012)
- Add Dask MemorySampler and resource profiler in triggering (#989)
- Refactor CLI commands based on click (#867)
- Add experimental support for obstore as an alternative to s3fs (#828)
- Introduce NetCDF EOProduct format definition (#471)
- Refactor NetCDF accessor implementation (#252)

Fixes
^^^^^

- Fix CPM V3 issue where output writer engine was ignored (#1081)
- Raise exception when environment variables in payload are not resolved (#1057)
- Fix typing issue in payload ``dask_context`` section, where ``dict`` did
  not match the expected union type (#1045)
- Fix incompatibility with EOPF STAC metadata constraints (#1040)
- Improve error clarity when configuration parameters are missing in
  triggering (#1034)
- Fix inability to open Sentinel-1 GRD products using
  ``EODataTreeSafeStore`` (#1030)

Improvements
^^^^^^^^^^^^

- Improve handling and validation of triggering inputs and configuration
- Enhance modularity by decoupling product model and processing logic
- Improve logging and observability of distributed executions
- General refactoring of NetCDF and product handling components

Documentation
^^^^^^^^^^^^^

- Update images and documentation for CPM V3 (#1048)
- Improve documentation for NetCDF EOProduct format (#471)

Dependencies & Compatibility
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

- Replace ``lxml-stubs`` with ``types-lxml`` (#1077)
- Address compatibility issues with NumPy 2.4.0 and HDF kerchunk (#966)
- Address compatibility issues with NetCDF >= 1.7.3 (#962)

Breaking / Notable Changes
^^^^^^^^^^^^^^^^^^^^^^^^^^^

- Dask is no longer part of the core dependency and must be installed
  explicitly for distributed features
- Product interface is now pluggable, impacting integration points
- Changes in NetCDF handling and EOProduct structure may require adaptation

--------------

Get Involved
------------

Your feedback helps shape CPM’s future.

You can contribute by:

- Reviewing technical proposals
- Testing release candidates
- Trying migrations on existing processors
- Reporting regressions or usability issues
- Sharing operational feedback
