Migration Guide: From ``EOProduct`` to DataTree with the CPM xarray Accessor
============================================================================

Overview
--------

CPM V3 introduces a **DataTree-first architecture** and removes the
legacy CPM data structures:

- ``EOProduct``
- ``EOContainer``
- ``EOGroup``
- ``EOVariable``

These classes are replaced by **native ``xarray.DataTree`` objects**,
augmented with a **CPM xarray accessor** that preserves CPM-specific
semantics.

This guide explains:

- What is removed
- What replaces it
- How to migrate existing processors and workflows

--------------

What Has Been Removed
---------------------

The following CPM-specific abstractions are **no longer available** in
CPM V3:

=============== ==========================
Removed Purpose in V2
=============== ==========================
``EOProduct``   Top-level product
``EOContainer`` Grouping of products
``EOGroup``     Hierarchical structure
``EOVariable``  Variable metadata & access
=============== ==========================

These abstractions duplicated functionality already provided by xarray
and introduced long-term maintenance and interoperability costs.

--------------

What Replaces Them : DataTree as the Core Data Model
----------------------------------------------------

In CPM V3, **all processors operate on ``xarray.DataTree`` objects**.

The processor interface remains based on ``EOProcessingUnit.run(...)``,
but the payload types carried by the inputs and outputs change.

.. code:: python

    DataType: TypeAlias = DataTree
    MappingDataType: TypeAlias = Mapping[str, DataTree | Iterable[DataTree]]

This means that each entry in the input/output mapping is either:

- a single ``DataTree``, or
- an iterable of ``DataTree`` (for multi-product or multi-granule
  workflows)

The DataTree:

- Represents the full product hierarchy
- Contains ``xarray.Dataset`` objects at each node
- Is compatible with the wider scientific Python ecosystem

See the `xarray DataTree documentation <https://docs.xarray.dev/en/stable/user-guide/data-structures.html#datatree>`_
for details on the DataTree data model.

Change in object semantics: xarray vs EOProduct/EOVariable…

~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In CPM V2, EOProduct behaved as a CPM-managed object with implicit
shared state. Mutations, copies, and derived objects often preserved
CPM-specific context automatically.

In CPM V3, products are native xarray DataTree objects, which follow
xarray’s standard data model:

-  xarray objects are treated as data containers, not stateful domain
   objects
-  Many operations (e.g. copy(), slicing, selection, arithmetic) create
   new objects
-  Only native xarray metadata (e.g. attrs) is reliably propagated
-  Accessors (such as tree.cpm) are views, not persistent state holders

As a consequence:

-  Do not rely on implicit propagation of CPM-specific context
-  Persist important metadata in native xarray attributes
-  Expect to explicitly re-apply or rebuild derived CPM state
   (e.g. short-name mappings)
-  Prefer explicit accessor calls over implicit side effects

This shift is intentional and aligns CPM V3 with standard xarray and
scientific Python practices.

--------------

The CPM xarray DataTree Accessor
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

To preserve CPM-specific concepts, CPM V3 introduces a **custom xarray
accessor**, available directly on the DataTree (and its underlying
Datatrees).

See the `xarray custom accessor documentation <https://docs.xarray.dev/en/stable/internals/extending-xarray.html>`_
for details on defining and using xarray accessors.

.. code:: python

   tree.cpm

The accessor provides structured access to:

-  Product identifiers
-  Short names
-  Container semantics
-  Processing history
-  CPM-specific metadata conventions
-  STAC tools

The accessor keeps the public ``tree.cpm`` API stable, but the STAC
metadata behavior is implemented by the configured product convention
(``StacProductConvention`` by default).

This avoids reintroducing custom classes while keeping CPM functionality
explicit and discoverable.

ProductConvention layer
^^^^^^^^^^^^^^^^^^^^^^^

CPM V3 introduces a ``ProductConvention`` layer behind the ``tree.cpm``
accessor. In the default configuration, ``StacProductConvention`` stores
metadata in ``tree.attrs["stac_discovery"]`` and validates STAC
conformance. Applications can configure another convention before the
first product-convention lookup:

.. code:: python

   from eopf.product.product_convention_provider import configure_product_convention

   configure_product_convention(MyProductConvention)

The configuration is process-wide. Once any code calls
``get_product_convention()`` directly or indirectly through ``tree.cpm``,
the convention is locked and cannot be changed.

Migration impact:

-  Use ``tree.cpm`` for product metadata instead of hard-coding
   ``stac_discovery`` paths in general processor code
-  Keep direct ``StacProductConvention`` calls only where the workflow is
   explicitly STAC-specific
-  Configure custom conventions during application startup, before
   opening products, creating processor inputs, running validation, or
   generating EOQC reports
-  STAC validation is now the default ``METADATA`` check provided by
   ``StacProductConvention``. In practice, code that previously treated
   STAC validation as product-structure validation must now request
   ``ValidationMode.METADATA``.
-  ``tree.cpm.is_valid(...)`` and ``tree.cpm.validate(...)`` are the
   preferred validation entry points. The CPM accessor dispatches to the
   active product convention, which then decides how ``STRUCTURE``,
   ``METADATA`` and ``MODEL`` are implemented.
-  ``datatree_product_validation`` still contains reusable structural
   check functions such as ``check_eoproduct_validity``, but it is no
   longer the place where application code should select the global
   product-convention validation strategy.

Custom conventions that want to reuse CPM structural validation must
also satisfy ``ProductStructureConventionProtocol``. This protocol
provides the mandatory and optional group and variable-attribute lists
consumed by ``check_eoproduct_validity`` and related structural checks.
For each returned structural element, ``None`` disables that validation
check, while an empty tuple keeps validation enabled with no required or
allowed values.
The default ``StacProductConvention`` gets these methods from
``DefaultProductStructureConventionMixin``.

See :ref:`product_convention` and
:ref:`product_convention_implications` for usage and developer guidance.

.. container:: {warning}

   **xarray accessor behavior**

   xarray accessors are **not copied when an xarray object is copied**.

   | Calling ``tree.copy()`` or ``dataset.copy()`` creates a new xarray
     object.
   | The CPM accessor (``tree.cpm``) remains available, but **any
     transient or cached state stored inside the accessor instance is
     lost**.

   The CPM accessor **must not store mutable state**. All persistent CPM
   information (product identifiers, history, metadata) must be stored
   in native xarray attributes.

   This behavior follows xarray’s design philosophy. See the `xarray
   custom accessor documentation <https://docs.xarray.dev/en/stable/internals/extending-xarray.html>`_.

--------------

Mapping Legacy Concepts to DataTree
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

======================== ===============================
CPM V2 Concept           CPM V3 Equivalent
======================== ===============================
``EOProduct``            Root ``DataTree``
``EOContainer``          DataTree child node
``EOGroup``              DataTree path
``EOVariable``           ``xarray.DataArray``
Product metadata         ``tree.attrs`` via CPM accessor
Processing history tools ``tree.cpm.history``
======================== ===============================

--------------

Typical Migration Examples
--------------------------

Product type, kind and version
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In CPM V3, product identification and classification metadata are
managed explicitly through the **CPM xarray accessor** and stored in
**DataTree attributes**, following STAC-aligned conventions where
applicable.

This replaces the implicit behavior previously provided by
``EOProduct``, while keeping the underlying metadata model conceptually
consistent.

--------------

Product type
^^^^^^^^^^^^

The **product type** identifies the semantic type of a product
(e.g. ``S02MSIL1B``, ``S02MSIL2A``, mission-specific identifiers, etc.).
In CPM V3, it is stored under STAC discovery properties on the
corresponding DataTree node.

Access via the accessor:

.. code:: python

   tree.cpm.product_type

Set explicitly:

.. code:: python

   tree.cpm.product_type = "S02MSIL2A"

Implementation detail:

-  Stored in
   ``tree.attrs["stac_discovery"]["properties"]["product:type"]``
-  Access is restricted to *container child* nodes (i.e. nodes
   representing products)
-  The accessor forwards to the configured product convention

If the product type is not defined, the accessor returns ``None``.

--------------

Product kind (product vs container)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

CPM V3 distinguishes between:

-  **EO products** (``"eoproduct"``)
-  **EO containers** (``"eocontainer"``)
-  **Unknown** (``"unknown"``)

This classification replaces the implicit role previously inferred from
``EOProduct`` / ``EOContainer`` types.

Access:

.. code:: python

   tree.cpm.product_kind

Possible values:

-  ``"eoproduct"``
-  ``"eocontainer"``
-  ``"unknown"``

Behavioral notes:

-  If no kind is explicitly stored, CPM assumes ``"eoproduct"`` for
   top-level product nodes
-  The inferred kind is persisted automatically for consistency
-  The value is stored under
   ``tree.attrs["other_metadata"][EOPF_CATEGORY_ATTR]``

Explicit declaration helpers are provided:

.. code:: python

   tree.cpm.declare_as_product()
   tree.cpm.declare_as_container()

These helpers should be preferred over direct attribute manipulation.
The product kind behavior is also implemented by the configured
product convention.

--------------

Processing version
^^^^^^^^^^^^^^^^^^

The **processing version** identifies the version of the processing
chain that generated the product.

Access:

.. code:: python

   tree.cpm.processing_version

Set explicitly:

.. code:: python

   tree.cpm.processing_version = "03.01"

Implementation detail:

-  Stored in
   ``tree.attrs["stac_discovery"]["properties"]["processing:version"]``
-  Optional, but strongly recommended for traceability
-  The accessor forwards to the configured product convention
-  Validation and latest-version ordering are defined by the configured
   product convention. The default STAC convention expects semantic
   versions, while custom conventions may accept mission-specific
   formats.

--------------

Mission-specific identifier
^^^^^^^^^^^^^^^^^^^^^^^^^^^

Some missions require additional context to compute a valid product
identifier. This optional **mission-specific** component is managed
directly by the accessor:

.. code:: python

   tree.cpm.mission_specific = "CAL"

The default value is ``None``. This value is transient accessor state:
it is not stored in ``attrs`` and is not guaranteed to survive DataTree
copies, serialization, or reconstruction. Set it on the product instance
before calling ``tree.cpm.product_id()``. Assign ``None`` to clear it.
The configured product convention receives this value when computing
the product identifier.

--------------

Product identifier (``product_id``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

The **product identifier** is defined in the PSFD. It was known as
default_filename_no_extension in CPM V2.

It is derived from metadata and mission_specific, computed on demand
from:

-  ``product_type``
-  DataTree attributes
-  Optional ``tree.cpm.mission_specific`` information set on the accessor

Access:

.. code:: python

   tree.cpm.product_id()

Behavioral notes:

-  ``product_type`` is **mandatory**
-  If ``product_type`` is missing, accessing ``product_id`` raises an
   error
-  The identifier is generated using the same logic as in CPM V2, via a
   shared utility function

This makes ``product_id()`` a **computation method**, not a stored
attribute. Do not assign a string to ``tree.cpm.product_id``, as that
would mask the method.

--------------

Migration guidance
^^^^^^^^^^^^^^^^^^

When migrating from CPM V2:

-  Replace implicit ``EOProduct`` fields with explicit accessor calls
-  Set ``product_type`` and ``processing_version`` early in the
   processing chain
-  Declare product vs container roles explicitly when building
   hierarchical products
-  Treat ``product_id`` as derived metadata, not something to persist
   manually

This approach ensures consistency with STAC conventions, clearer
semantics, and predictable behavior across processing pipelines.

Processor Entry Point (``EOProcessingUnit.run``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Before (V2)**

.. code:: python

   class MyPU(EOProcessingUnit):
       def run(self, inputs, adfs=None, mode=None, **kwargs):
           product = inputs["l1"]
           product.add_history("processing applied")
           return {"l2": product}

**After (V3)**

.. code:: python

   class MyPU(EOProcessingUnit):
       def run(self, inputs, adfs=None, mode=None, **kwargs):
           tree = inputs["l1"]
           tree.cpm.add_processing_event(
               level="L2",
               entry={"time": "2026-01-01T00:00:00Z", "message": "processing applied"},
           )
           return {"l2": tree}

The processor contract is unchanged, but the values in ``inputs`` and
outputs are now ``DataTree`` objects.

For a quick migration:

- replace direct EOProduct history helpers with ``tree.cpm`` methods
- use ``add_processing_event(...)`` when you want a structured history entry
- use direct ``tree.attrs`` updates only for advanced low-level cases

--------------

Shortname Access
~~~~~~~~~~~~~~~~

In CPM V2, ``EOProduct`` provided **automatic short-name resolution**
during indexing and navigation. This meant users could typically write:

.. code:: python

   product["B01"]

and CPM would transparently resolve ``"B01"`` to the correct internal
location.

In CPM V3, the core product object is a native ``xarray.DataTree``.
**DataTree indexing is path-based and does not provide CPM-specific
short-name resolution by default.** As a result:

-  ``tree["B01"]`` will only work if a node or variable literally exists
   at the key ``"B01"``
-  CPM short-name resolution must be performed explicitly through the
   **CPM xarray accessor**

**In CPM V3, use the CPM accessor to resolve either:**

-  a full DataTree path (e.g. ``"measurements/image/b01"``)
-  a short-name (e.g. ``"B01"``)

.. code:: python

   item = tree.cpm.get_item("B01")
   item2 = tree.cpm.get_item("measurements/image/b01")

This keeps native xarray semantics unchanged, while providing CPM’s
short-name convenience as an explicit opt-in.

The CPM accessor method ``get_item()``:

-  accepts a ``key: str``
-  checks whether ``key`` matches a known short-name mapping
-  if so, expands it to a full DataTree path
-  delegates final resolution to native DataTree indexing
-  raises a ``KeyError`` with additional context when a short-name
   resolves to a missing path

Setting and propagating short-names
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

In CPM V3, short-names are managed explicitly through the accessor on
the **root** DataTree. The accessor maintains an internal mapping:

-  key: short-name (e.g. ``"B01"``)
-  value: full DataTree path to the target
   (e.g. ``"measurements/image/b01"``)

Inspect the current mapping
^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code:: python

   tree.cpm.short_names

This returns a read-only view (``Mapping[str, str]``) of the current
short-name mapping.

Set / replace short-names programmatically
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

To define the mapping (or replace it entirely), assign to
``tree.cpm.short_names``:

.. code:: python

   tree.cpm.short_names = {
       "B01": "measurements/image/b01",
       "B02": "measurements/image/b02",
   }

Setting short-names also updates derived metadata (e.g., discovery
assets) maintained on the root DataTree.

Persist short-names onto variables
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

If you want short-names to travel with the data (e.g., through copies,
slicing, exports, or downstream tooling), you can materialize them onto
variables using the conventional attribute ``attrs["short_name"]``:

.. code:: python

   tree.cpm.write_short_names_to_variables()

Rebuild short-names from an existing DataTree
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

If you receive a DataTree where variables already contain
``attrs["short_name"]``, you can rebuild the accessor mapping from the
tree:

.. code:: python

   tree.cpm.rebuild_short_names_from_tree()

Interaction with discovery metadata (assets)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

STAC-aware readers and writers may propagate short-name mappings into a
discovery-oriented structure on the root node:

-  ``tree.attrs["stac_discovery"]["assets"]``

This can be updated from a short-name mapping by calling the active
convention's asset helper, for example
``StacProductConvention.populate_assets_with_shortnames(...)``.

The asset mutation helpers are implemented by the product convention so
STAC-specific store and conversion code can keep this behavior outside
the generic ``tree.cpm`` metadata API.

--------------

Processing History
~~~~~~~~~~~~~~~~~~

In CPM V2, processing history was already stored in the product’s
**attribute dictionary** (i.e. in the underlying xarray-like metadata
attached to ``EOProduct``). However, V2 typically exposed this through
``EOProduct``/CPM helper methods and CPM-managed objects.

In CPM V3, processing history remains stored in **attributes**, but:

-  the product object is now a native ``xarray.DataTree``
-  processing history is stored on the **root DataTree**
   (``tree.attrs``)
-  access and mutation are performed explicitly via the **CPM xarray
   accessor** (``tree.cpm``)
-  ordering/normalization is made explicit via a dedicated
   ``sort_processing_history()`` helper

This keeps the representation stable while making mutations and ordering
behavior explicit and standards-aligned.

--------------

Data model (unchanged conceptually)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Processing history is stored under a dedicated root attribute key:

-  ``tree.attrs[PROCESSING_HISTORY_ATTR]``

The value is a mapping:

-  keys: processing “levels” (``str``)
-  values: list of event dictionaries (``list[dict[str, Any]]``)

Example structure:

.. code:: python

   tree.attrs[PROCESSING_HISTORY_ATTR] = {
       "L1": [{"time": "..."}, {"time": "..."}],
       "L2": [{"time": "..."}],
   }

--------------

Adding a processing event
^^^^^^^^^^^^^^^^^^^^^^^^^

**Before (V2)**

.. code:: python

   product.add_processing_event(level="L2", entry=entry)

**After (V3)**

.. code:: python

   tree.cpm.add_processing_event(level="L2", entry=entry)

This appends ``entry`` to the list at the given level, creating the
structure if needed.

--------------

Sorting / normalizing processing history (now explicit)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

In V2, many workflows relied on implicit ordering or stable insertion
patterns. In V3, CPM provides an explicit helper to produce
deterministic ordering before writing or downstream consumption:

.. code:: python

   tree.cpm.sort_processing_history()

This performs:

1. **Sorting entries within each level** by normalized event time
2. **Ordering levels** to minimize temporal overlap between levels when
   possible

Entry sorting
^^^^^^^^^^^^^

If the event time field is missing, it is populated with a marker value
before sorting:

-  ``PROCESSING_HISTORY_TIME_FIELD``
-  ``PROCESSING_HISTORY_UNKNOWN_TIME_MARKER``

Sorting uses a UTC ISO8601 normalization:

-  ``force_utc_iso8601(...)``

Level ordering
^^^^^^^^^^^^^^

Levels are then re-ordered (bounded bubble-sort) based on:

-  end time of previous level vs start time of current level

If convergence fails within 100 iterations, CPM emits a warning:

.. code:: python

   warn(
       "Processing history may have overlapping levels",
       ProcessingHistoryWarning,
   )

Finally, the ordered mapping is written back into root attrs:

.. code:: python

   self.tree.attrs[PROCESSING_HISTORY_ATTR] = ordered

--------------

Recommended migration practice
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

-  Continue treating processing history as **root attribute metadata**
-  Use accessor helpers rather than manipulating ``tree.attrs``
   directly:

   -  ``tree.cpm.add_processing_event(...)``
   -  ``tree.cpm.sort_processing_history()``

-  Call ``sort_processing_history()`` **before writing** or before
   producing an externally-visible output to ensure stable ordering.

--------------

Masking, Scaling, and Attributes
--------------------------------

Masking & Scaling
~~~~~~~~~~~~~~~~~

CPM no longer applies masking or scaling automatically.

-  Masking
-  ``_FillValue``
-  ``scale_factor``
-  ``add_offset``

are now **fully handled by xarray**, according to the given parameters
to the EODataTreeStore when loading a Zarr product.

SafeStore and ingestion logic are responsible for populating the
relevant attributes, not applying transformations.

--------------

Store layer evolution
---------------------

Safe products
~~~~~~~~~~~~~

In order to clearly break the API the EOSafeStore has been renamed
EODataTreeSafeStore. However, it is still having the exact same API
unless it returns a DataTree instead of EOProduct/EOContainer

Zarr products
-------------

In order to clearly break the API the EOZarrStore has been renamed
EODataTreeStore. All the CPM V2 specific zarr handling has been removed
in favor of 100% xarray zarr handling. Thus, this store is only
responsible for setting default parameters values and handling delayed
computation in dask.

What You Do *Not* Need to Migrate
---------------------------------

-  Chunking semantics
-  Dask integration
-  Attribute encoding rules (delegated to xarray)
-  Triggering joborders, unless you have specific store parameters
-  EOQC configuration files

--------------

Migration Strategy Recommendations
----------------------------------

1. **Update processor logic** to assume ``DataTree`` values in
   ``MappingDataType``
2. Replace ``EOProduct`` navigation with DataTree paths
3. Move CPM-specific logic to the ``tree.cpm`` accessor
4. Handle collections explicitly when inputs are iterables of
   ``DataTree``
5. Test against CPM V3 release candidates

--------------

Backward Compatibility & Deprecation
------------------------------------

-  CPM V2 and CPM V3 are **not API-compatible**

--------------

Summary
-------

CPM V3 removes custom product abstractions in favor of:

-  A **standards-based DataTree model**
-  A **thin CPM accessor layer**
-  A simpler, more maintainable API surface

This migration enables long-term sustainability while preserving CPM
semantics in a modern, ecosystem-aligned way.
