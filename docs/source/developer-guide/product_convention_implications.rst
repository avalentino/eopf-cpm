.. _product_convention_implications:

ProductConvention implications
==============================

``ProductConvention`` is the metadata strategy behind the ``DataTree.cpm``
accessor. Processor and library code should treat it as a process-wide
configuration point, not as per-product mutable state.

See :ref:`product_convention` for the user-facing API and examples.

Configure it before products are used
-------------------------------------

The active convention is returned by
``eopf.product.product_convention_provider.get_product_convention()``.
The provider locks itself the first time the convention is requested.
After that point, calling ``configure_product_convention(...)`` raises a
``RuntimeError``.

Configure a custom convention at process startup, before:

- opening products
- constructing processor inputs
- calling ``tree.cpm`` metadata helpers
- running validation
- running EOQC report generation
- using stores that depend on product metadata

This keeps all code in the process on the same metadata semantics.

Write convention-aware code
---------------------------

Processor code should prefer accessor methods:

.. code-block:: python

   tree.cpm.product_type = "S02MSIL2A"
   tree.cpm.processing_version = "1.0.0"
   tree.cpm.declare_as_product()
   product_id = tree.cpm.product_id()

Avoid hard-coding STAC attribute paths in processor logic unless the
processor explicitly depends on the STAC convention. Direct STAC access
is appropriate for code that imports and documents its dependency on
``StacProductConvention``.

Store and validation implications
---------------------------------

``tree.cpm.is_valid(...)`` and ``tree.cpm.validate(...)`` are the
validation entry points for processor code. The CPM accessor determines
whether the root is an EOProduct or EOContainer, then delegates to the
active convention through ``is_valid_product(...)`` or
``is_valid_container(...)``.

``ValidationMode.CONFORMANCE`` is implemented by the active convention.
With the default ``StacProductConvention``, ``CONFORMANCE`` is the STAC
metadata validation mode. Changing the convention can therefore change
which metadata rules are enforced by ``tree.cpm.is_valid(...)`` and
``tree.cpm.validate(...)``.

The lower-level ``datatree_product_validation`` module still provides
structural functions such as ``check_eoproduct_validity``. A custom
``ProductConvention`` that reuses these checks must also implement
``ProductStructureConventionProtocol`` so the structural validator can
retrieve mandatory and optional groups and variable attributes.
``DefaultProductStructureConventionMixin`` provides the default CPM
structure contract.

Some storage paths are intentionally STAC-specific. For example,
``EOSafeStore`` requires ``StacProductConvention`` because SAFE products
are mapped to STAC discovery metadata. A custom convention must be paired
with compatible readers, writers, validators, and EOQC metadata hooks.
