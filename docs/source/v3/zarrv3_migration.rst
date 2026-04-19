Zarr V3 Migration Guide
=========================

Overview
----------

CPM now supports both **Zarr V2 and Zarr V3**.

Zarr V3 introduces a **major redesign of the storage and I/O model**, with a strong focus on:

* asynchronous I/O (async-first architecture)
* improved cloud-native layouts
* reduced metadata overhead

Because of these deep changes, CPM relies on **xarray** as the abstraction layer for all Zarr interactions.

Key Design Decision in CPM
-----------------------------------

Use of Xarray as the I/O layer
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

All Zarr reads/writes are now delegated to Xarray:

* Ensures compatibility with both Zarr V2 and V3
* Handles async/sync bridging internally
* Provides a stable API for `DataTree` products

As a consequence:

> **Direct filesystem abstractions such as AnyPath have been removed from product I/O**

Reason:

* They rely on synchronous patterns
* They are not compatible with Xarray’s internal async handling
* They introduce subtle inconsistencies with Zarr V3 stores

Compatibility
-----------------------------------

* CPM is compatible with both:

  * Zarr V2
  * Zarr V3

* The dependency is **not pinned** to a specific Zarr version

.. warning::

    > You **cannot read/write Zarr V3 data with Zarr V2 installed**, and vice versa.


Selecting the Zarr Format
-----------------------------------

The format is controlled through Xarray:

```python
to_zarr(..., zarr_format=2)  # Zarr V2
to_zarr(..., zarr_format=3)  # Zarr V3
```

This applies to both `Dataset` and `DataTree`.

---

Structural Changes in Zarr V3
-----------------------------------

Zarr V3 introduces a completely different on-disk structure.

👉 Full specification:
[https://zarr-specs.readthedocs.io/en/latest/v3/core/index.html](https://zarr-specs.readthedocs.io/en/latest/v3/core/index.html)

Major differences
~~~~~~~~~~~~~~~~~~~~~~

1. Async-first storage model
++++++++++++++++++++++++++++++++++++++

* All stores are designed for asynchronous access
* Sync usage is now a compatibility layer

2. Metadata layout
++++++++++++++++++++++++++++++++++++++

* Far fewer metadata files
* Typically **one JSON per group**
* Reduced filesystem pressure (important for object storage)

3. Native dimension handling
++++++++++++++++++++++++++++++++++++++

* Dimensions are now a first-class concept in Zarr
* No longer encoded implicitly as in V2

4. Sharding support
++++++++++++++++++++++++++++++++++++++

* Multiple chunks can be stored in a single object
* Drastically reduces:

  * number of files
  * S3/object storage operations

5. Cloud-native hierarchy
++++++++++++++++++++++++++++++++++++++

* Layout optimized for high-latency storage (S3, GCS, etc.)
* Avoids small-file explosion seen in V2

6. Consolidation
++++++++++++++++++++++++++++++++++++++

* Not yet implemented in Xarray for V3
* You cannot rely on `.zmetadata` workflows for now

Impact on CPM Processing Code
-------------------------------------

Good news: almost no changes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~


From a **processor / DataTree perspective**, very little changes:

* Xarray abstracts Zarr differences
* Same code works for both formats in most cases

Required adjustments
~~~~~~~~~~~~~~~~~~~~~~


Codecs
++++++

Zarr V3 introduces a **new codec pipeline**:

* V2 codecs (e.g. Blosc configurations) are **not directly reusable**
* Encoding must be adapted to the new specification

.. warning::

    Any hardcoded V2 encoding must be removed or rewritten

---

Impact on Storage & Performance
-------------------------------------

Zarr V3 significantly improves storage behavior:

+------------------+----------------------------------------+
| Feature          | Impact                                 |
+==================+========================================+
| Sharding         | Fewer files, better throughput         |
+------------------+----------------------------------------+
| Reduced metadata | Faster listing, less overhead          |
+------------------+----------------------------------------+
| Async design     | Better scalability with cloud storage  |
+------------------+----------------------------------------+
| Layout redesign  | More efficient object storage usage    |
+------------------+----------------------------------------+

This is especially beneficial for:

* S3 workflows
* large EO products
* HPC → object storage pipelines

---

Custom Stores / Advanced Usage
-------------------------------------

If you manually implement or provide a Zarr store:

Be aware:

> Zarr V3 introduces **new store interfaces and behavior**

Migration guide:
[https://zarr.readthedocs.io/en/stable/user-guide/v3_migration/](https://zarr.readthedocs.io/en/stable/user-guide/v3_migration/)

Key changes:

* Async store API
* Different key layout
* New expectations on metadata handling


Summary
-------------------------------------

* CPM now supports both Zarr V2 and V3
* Xarray is the mandatory abstraction layer
* Minimal changes for processors
* Major improvements for storage and cloud workflows
* Encoding/codecs require attention
