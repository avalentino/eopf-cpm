Roadmap to CPM V3: A New Foundation
===================================

The Vision
----------

CPM V3 represents a fundamental transformation of the CPM library—a
strategic refactoring designed to ensure long-term maintainability,
broader ecosystem compatibility, and a streamlined developer experience.

At its core, this release embraces a pivotal shift: **CPM V3 is retiring
it’s custom data structures (EOProduct, EOContainer, EOGroup,
EOVariable) in favor of the widely-adopted xarray DataTree.**

This isn’t just a technical change—it’s a commitment to interoperability
and sustainability.

--------------

What’s Changing
---------------

DataTree-First Architecture

~~~~~~~~~~~~~~~~~~~~~~~~~~~

Processors will now receive and produce **xarray DataTree** objects
directly. This applies across the entire pipeline, including EOQC (Earth
Observation Quality Control), which will also operate natively on
DataTrees.

To preserve the powerful CPM-specific functionality you rely on, CPM V3
is introducing **xarray CPM accessors** that maintains seamless access
to:

-  Short names
-  Container management
-  Product IDs
-  Processing history
-  And more…

--------------

API Simplifications
-------------------

Data Management
~~~~~~~~~~~~~~~~~~

| **Out:** ``EOContainer``,``EOProduct``,``EOVariable``,``EOGroup`` classes
| **In:** Xarray ``Datatree``,``DataSet``,``DataArray``


Opening Modes
~~~~~~~~~~~~~

| **Out:** ``OpeningInfo`` class
| **In:** Standard Python conventions — ``'r'``, ``'w'``, ``'a'``, and
  so on for triggering file, stores and accessors

Zarr Handling
~~~~~~~~~~~~~

| **Out:** Custom in-house Zarr handler
| **In:** ``EOZarrStore`` becomes ``EODataTreeStore`` a thin wrapper around xarray’s native
  Zarr reader/writer

Zarr V3 Compatibility (not yet implemented)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

CPM V3 will support **Zarr V3**. Note: As we rely on xarray, we inherit
its current Zarr limitations and will evolve alongside the xarray
ecosystem.

Masking & Scaling
~~~~~~~~~~~~~~~~~

| **Out:** CPM-managed masking and scaling
| **In:** Delegated entirely to xarray (see CF Conventions). SafeStore
  will populate the relevant attributes based on mapping but will not apply transformations automatically.

Attribute Management
~~~~~~~~~~~~~~~~~~~~

| **Out:** Dual attribute dictionaries
| **In:** Single, unified attribute storage within native xarray
  structures

--------------

Why This Matters
----------------

========================== ================================
Before (V2)                After (V3)
========================== ================================
Custom EOProduct hierarchy Native xarray DataTree
Proprietary data handling  Ecosystem-standard patterns
Complex internal state     Simplified, predictable behavior
Maintenance overhead       Long-term sustainability
========================== ================================

--------------

Migration Path
--------------

We are committed to providing comprehensive migration guides, tooling,
and support to help you transition your existing processors and
workflows to CPM V3.

**Stay tuned for:**

-  Detailed migration documentation
-  Code examples and best practices
-  Deprecation timeline and compatibility notes

--------------

Release Strategy
----------------

To ensure stability, transparency, and early feedback, CPM V3 will
follow a release-candidate–based process.

Before each official CPM V3 release, we will publish one or more release
candidates (e.g. v3.0.0-rc1). These RCs are intended to:

-  Validate architectural changes (DataTree-first design, xarray
   accessor, Zarr V3 support)
-  Allow downstream teams to test real workflows early
-  Identify integration issues before final release
-  Reduce risk for operational adoption

Release candidates may evolve iteratively based on feedback, with fixes
and adjustments incorporated before the final tagged release. Once a
release candidate is deemed stable and validated, it will be promoted to
a final release without further API-breaking changes.

Get Involved
------------

Your feedback shapes CPM’s future. Join the conversation:

-  Review the technical proposals
-  Test early releases
-  Share your migration experiences
