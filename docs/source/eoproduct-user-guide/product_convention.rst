.. _product_convention:

ProductConvention
=================

CPM V3 uses a ``ProductConvention`` to define how product-level
metadata is read, written, validated, and exposed through the
``DataTree.cpm`` accessor.

The default convention is ``StacProductConvention``. It stores product
metadata in the STAC-oriented ``stac_discovery`` attributes while keeping
the public CPM accessor stable.

What the convention controls
----------------------------

The configured convention is used by ``tree.cpm`` for:

- product identifiers: ``tree.cpm.id`` and ``tree.cpm.product_id(...)``
- product type: ``tree.cpm.product_type``
- product kind: ``tree.cpm.product_kind``, ``declare_as_product()``, and
  ``declare_as_container()``
- processing version: ``tree.cpm.processing_version``
- validation: ``tree.cpm.is_valid(...)`` and ``tree.cpm.validate(...)``
- STAC asset helpers used by readers and writers
- EOQC report metadata

Most users should access these fields through ``tree.cpm`` instead of
editing the underlying attributes directly.

Use the default STAC convention
-------------------------------

No configuration is required for the default behavior:

.. code-block:: python

   from xarray import DataTree

   import eopf.product.datatree_cpm_accessor

   product = DataTree(name="S2_product")
   product.cpm.declare_as_product()
   product.cpm.id = "S2A_MSIL2A_20200101T000000"
   product.cpm.product_type = "S02MSIL2A"
   product.cpm.processing_version = "1.0.0"

With the default convention, the values above are stored in STAC
discovery metadata:

.. code-block:: python

   assert product.attrs["stac_discovery"]["id"] == "S2A_MSIL2A_20200101T000000"
   assert product.attrs["stac_discovery"]["properties"]["product:type"] == "S02MSIL2A"
   assert product.attrs["stac_discovery"]["properties"]["processing:version"] == "1.0.0"

The product identifier remains computed metadata:

.. code-block:: python

   product_id = product.cpm.product_id()
   product.cpm.mission_specific = "CAL"
   cal_product_id = product.cpm.product_id()
   product.cpm.mission_specific = None

``mission_specific`` defaults to ``None``. It is transient accessor state,
not persisted product metadata, and is not guaranteed to survive DataTree
copies, serialization, or reconstruction. Set it on the product instance
before computing its identifier. Do not assign a value to
``product.cpm.product_id`` itself, as that would mask the method.

Processing version validation
-----------------------------

The active ``ProductConvention`` also defines how product
``processing_version`` values are validated and ordered. This matters in
three places:

- assigning ``tree.cpm.processing_version``
- loading product/container validation models
- selecting the latest compatible model for a product type

With the default ``StacProductConvention``, product processing versions
remain semantic versions such as ``"1.0.0"``. A custom convention may
use another version pattern by implementing:

- ``validate_processing_version(value, field_name="processing_version")``
- ``processing_version_key(value)``

``model_version`` remains a semantic version because it versions CPM
model definitions themselves.

Model generation hooks
----------------------

``product_to_model(...)``, ``container_to_model(...)``, and
``model_to_product(...)`` are convention-aware. They use the active
convention for product type and processing version, and they call
optional convention hooks when a convention needs to adapt generated
model attributes:

- ``post_process_generated_model_attrs(attrs)``
- ``post_process_attrs_from_model(attrs)``

The default ``StacProductConvention`` uses these hooks for STAC-specific
metadata such as ``processing:software``. Custom conventions may omit
them; in that case model conversion does not inject STAC attributes.

Add processing software metadata
--------------------------------

Use ``StacProductConvention`` directly for STAC-specific helper methods:

.. code-block:: python

   from eopf.product.product_stac_convention import StacProductConvention

   StacProductConvention.add_processing_software_entry(
       product,
       "MyProcessor",
       "1.0.0",
   )

   software = StacProductConvention.processing_software(product)

The default storage location is:

.. code-block:: python

   product.attrs["stac_discovery"]["properties"]["processing:software"]

These software provenance helpers are not part of the base
``ProductConvention`` protocol. Custom product formats may omit them or
provide their own equivalent API.

The same class also exposes helpers for STAC assets, for example
``set_asset(...)``, ``get_asset(...)``, and
``populate_assets_with_shortnames(...)``. These helpers are useful in
stores and conversion code that needs to synchronize discovery assets
with product content.

Configure another convention
----------------------------

Applications that need another metadata layout can configure their own
``ProductConvention`` implementation.

Configuration is process-wide and must happen before any code asks for
the active convention. The first call to ``get_product_convention()``
locks the provider.

.. code-block:: python

   from eopf.product.product_convention_provider import configure_product_convention

   configure_product_convention(MyProductConvention)

After that, all CPM accessor calls use the configured convention:

.. code-block:: python

   product.cpm.product_type = "CUSTOM_TYPE"
   product.cpm.processing_version = "1.0.0"
   is_valid, anomalies = product.cpm.is_valid()

The configured class must implement the ``ProductConvention`` protocol.
If validation also reuses CPM structural checks such as
``check_eoproduct_validity``, it must also implement
``ProductStructureConventionProtocol``. That protocol supplies the
mandatory and optional groups and variable attributes used by the
structural validator. The default ``StacProductConvention`` inherits
``DefaultProductStructureConventionMixin`` for this purpose.

For each structural element returned by the protocol, ``None`` disables
that validation check. An empty tuple keeps the check enabled with an
empty set, meaning no element is required or allowed for that category.
This applies to mandatory/optional top-level attribute categories,
top-level groups, and variable attributes.

Example: GeoZarr-style convention
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The example below is intentionally minimal. It stores product metadata
under a GeoZarr-style ``geozarr`` attribute, reuses the default CPM
structure contract, and delegates structure validation to CPM's existing
structural checks.

.. code-block:: python

   from typing import Optional

   from xarray import DataTree

   from eopf.common.constants import EOPRODUCT_CATEGORY, ProductKind
   from eopf.product.datatree_product_validation import check_eoproduct_validity
   from eopf.product.datatree_validation import AnomalyDescriptor, ValidationMode
   from eopf.product.structure_convention_protocol import (
       DefaultProductStructureConventionMixin,
   )


   class GeoZarrProductConvention(DefaultProductStructureConventionMixin):
       @staticmethod
       def id(dtree: DataTree) -> Optional[str]:
           return dtree.attrs.get("geozarr", {}).get("id")

       @staticmethod
       def set_id(dtree: DataTree, value: str) -> None:
           dtree.attrs.setdefault("geozarr", {})["id"] = value

       @staticmethod
       def product_type(dtree: DataTree) -> Optional[str]:
           return dtree.attrs.get("geozarr", {}).get("product_type")

       @staticmethod
       def set_product_type(dtree: DataTree, value: str) -> None:
           dtree.attrs.setdefault("geozarr", {})["product_type"] = value.strip()

       @staticmethod
       def product_id(dtree: DataTree, mission_specific: str | None = None) -> str:
           product_type = GeoZarrProductConvention.product_type(dtree)
           if product_type is None:
               raise ValueError("product_type is required to compute product_id")
           suffix = "" if mission_specific is None else f"_{mission_specific}"
           return f"{product_type}_{GeoZarrProductConvention.id(dtree)}{suffix}"

       @staticmethod
       def product_kind(dtree: DataTree) -> ProductKind:
           return dtree.attrs.get("geozarr", {}).get("kind", EOPRODUCT_CATEGORY)

       @staticmethod
       def set_product_kind(dtree: DataTree, value: ProductKind) -> None:
           dtree.attrs.setdefault("geozarr", {})["kind"] = value

       @staticmethod
       def processing_version(dtree: DataTree) -> Optional[str]:
           return dtree.attrs.get("geozarr", {}).get("processing_version")

       @staticmethod
       def set_processing_version(dtree: DataTree, value: str) -> None:
           GeoZarrProductConvention.validate_processing_version(value)
           dtree.attrs.setdefault("geozarr", {})["processing_version"] = value

       @staticmethod
       def validate_processing_version(
           value: str,
           field_name: str = "processing_version",
       ) -> None:
           if not isinstance(value, str) or not value.strip():
               raise ValueError(f"{field_name} cannot be empty")

       @staticmethod
       def processing_version_key(value: str) -> object:
           return value


       @staticmethod
       def is_valid_product(
           product: DataTree,
           validation_mode: Optional[ValidationMode] = None,
       ) -> tuple[bool, list[AnomalyDescriptor]]:
           anomalies: list[AnomalyDescriptor] = []
           mode = validation_mode or ValidationMode.STRUCTURE

           if ValidationMode.STRUCTURE in mode:
               check_eoproduct_validity(product, anomalies, logger=None)

           if ValidationMode.METADATA in mode:
               geozarr = product.attrs.get("geozarr", {})
               if "id" not in geozarr:
                   anomalies.append(
                       AnomalyDescriptor(
                           category="METADATA",
                           description="Missing GeoZarr product id",
                       ),
                   )

           return len(anomalies) == 0, anomalies

       @staticmethod
       def is_valid_container(
           container: DataTree,
           validation_mode: Optional[ValidationMode] = None,
       ) -> tuple[bool, list[AnomalyDescriptor]]:
           return True, []

       @staticmethod
       def eoqc_report_additional_info(dtree: DataTree) -> dict[str, str]:
           return dict(dtree.attrs.get("geozarr", {}).get("quality", {}))

Register the convention before any product metadata is accessed:

.. code-block:: python

   from eopf.product.product_convention_provider import configure_product_convention

   configure_product_convention(GeoZarrProductConvention)

   product.cpm.id = "example-product"
   product.cpm.product_type = "GEOZARR_DEMO"
   product.cpm.processing_version = "1.0.0"

   is_valid, anomalies = product.cpm.is_valid(
       validation_mode=ValidationMode.STRUCTURE | ValidationMode.METADATA,
   )

Configuration lifetime
----------------------

Only configure the convention once, during application startup or before
test setup creates or opens products:

.. code-block:: python

   from eopf.product.product_convention_provider import (
       configure_product_convention,
       get_product_convention,
   )

   configure_product_convention(MyProductConvention)
   assert get_product_convention() is MyProductConvention

Calling ``configure_product_convention(...)`` after the convention has
already been requested raises a ``RuntimeError``. This avoids mixed
metadata semantics inside a single process.

Compatibility notes
-------------------

``EOSafeStore`` currently requires ``StacProductConvention`` because
SAFE reading and writing populate STAC discovery metadata. Configure a
custom convention only for workflows that can read, write, and validate
that convention consistently.

Validation mode ``METADATA`` is convention-aware. With the default
convention, ``METADATA`` is the STAC validation mode: it validates
STAC metadata, mandatory core extensions, declared extension usage, and
CPM metadata rules.
