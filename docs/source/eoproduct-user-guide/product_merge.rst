.. _product_merge:

How to merge multiple products
===============================

.. spelling:word-list::

    meteo


A merging tool have been developed with the first aim of merging S2 L1C and L2A products.
Indeed, these products represent in the legacy processor a single UTM tile while in the new EOPF environment we target a much wider area.

This tool can be either use as a command line tool see :ref:`command` or inside python code using :py:func:`~eopf.computing.merge.open_and_combine_tiles`

In any cases you have to provide a folder containing the products you want to merge in a zarr format.


.. warning::

    This tool have primarily been developed and tested for S2 L1C and S2 L2A tile


Usage example
~~~~~~~~~~~~~~

This section shows how to merge a set of tiled Zarr products into a single combined
product using the merging utilities.

Typical input layout
--------------------------

The input directory is expected to contain one subdirectory per tile:

.. code-block:: text

/data/S2_L1C_tiles/
├── T30UXC.zarr
├── T30UXD.zarr
├── T30UYC.zarr
└── T30UYD.zarr

Each `.zarr` directory represents a spatial tile of the same product.

Basic merge
--------------------------

To combine all tiles into a single product:

.. code-block:: python

    from eopf.computing.merge import open_and_combine_tiles
    combined = open_and_combine_tiles(
        input_dir="/data/S2_L1C_tiles"
    )

The returned object is a single hierarchical product that contains all tiles stitched
together.

Allowing missing tiles
--------------------------

In some operational contexts, not all tiles may be available.
You can allow missing tiles and fill gaps with default values:

.. code-block:: python

    combined = open_and_combine_tiles(
        input_dir="/data/S2_L1C_tiles",
        allow_missing_tiles=True
        )

Missing floating-point data is filled with NaNs, while integer data uses a placeholder
fill value.

Controlling attribute recomputation
-----------------------------------

By default, product-level attributes are updated after the merge.
If you want to skip or minimise this step:

.. code-block:: python

    combined = open_and_combine_tiles(
        input_dir="/data/S2_L1C_tiles",
        update_mode=False
        )

This can be useful when you want to inspect raw merged data without triggering
product-specific metadata updates.

Accessing merged data
-------------------------

The result is an :class:`xarray.DataTree`. You can access groups and datasets as follows:

.. code-block:: python

    # print datatree
    print(combined)
    # Access a specific group
    ds = combined["/measurements"]
    # Access a data variable
    reflectance = ds["B04"]
    # Trigger computation if using lazy loading
    reflectance.compute()

Writing the merged product
---------------------------

The merged product can be written back to disk using standard xarray / DataTree
mechanisms:

.. code-block:: python

    combined.to_zarr("/data/S2_L1C_merged.zarr", mode="w")

This produces a single Zarr product that can be reopened later as a unified dataset.

Optional validation
--------------------------

To verify that the merged product is consistent with the original tiles, you can run
a sanity check:

.. code-block:: python

    from eopf.computing.merge import sanity_check
    sanity_check(
        input_dir="/data/S2_L1C_tiles",
        dt=combined
        )

This step is recommended during development and testing to detect unexpected merge
behaviour early.

End-to-end workflow summary
------------------------------

A typical workflow looks like:

1. Collect tile products in a directory
2. Call `open_and_combine_tiles`
3. Optionally run a sanity check
4. Write the merged product to Zarr
5. Use the merged product for downstream processing or analysis



.. _data-merging-strategies:

Data merging strategies
~~~~~~~~~~~~~~~~~~~~~~~~~

This module merges several tile datasets (for example Sentinel-2 tiled Zarr products)
into a single, consistent product represented as a hierarchical :class:`xarray.DataTree`.

The goal is to:

* stitch spatial tiles together without overlaps or gaps where possible,
* keep non-spatial metadata and ancillary groups consistent,
* optionally tolerate missing tiles by filling missing values,
* produce a merged output that remains efficient to read (chunked).

What the merge produces
-------------------------

The output is a single :class:`xarray.DataTree` containing the same groups as an input
tile (for example geometry, measurements, conditions), but with data combined across
all tiles.

Some groups can be intentionally skipped (see below).

Tile discovery
-------------------------

The merge expects an input directory containing multiple Zarr tile folders.
All entries in that directory are treated as tiles to combine.

Groups that are skipped
-------------------------

Some groups are excluded from the merge entirely because they are not meant to be
spatially stitched, or because their content is handled elsewhere.

Examples include meteorology / meteo related groups.

Non-spatial groups
-------------------------

Some groups are considered *non-spatial*: they contain information that does not form a
tile mosaic (for example global or sparse ancillary data).

For these groups:

* the merge uses a more permissive strategy when values differ between tiles,
* the goal is to keep a usable combined result rather than enforcing strict identity.

Spatial groups
-------------------------

Most groups are treated as *spatial* and are merged by stitching tile grids together.

To do this safely, the merge:

* determines how each tile is positioned in the overall grid using its spatial coordinates,
* applies small spatial trims at tile edges where needed to avoid overlaps,
* combines the trimmed tiles into a single continuous grid.

This helps produce a clean mosaic even when tile boundaries are not perfectly aligned.

Handling multiple resolutions
-----------------------------

Some products contain variables at different spatial resolutions (for example 10m, 20m, 60m).

The merge combines data separately per resolution so that:

* 10m data is stitched with 10m coordinates,
* 20m data is stitched with 20m coordinates,
* and so on.

This avoids mixing incompatible grids and keeps each resolution internally consistent.

Missing tiles and fill values
-----------------------------

The merge can run in two modes:

* **Strict mode** (default): missing tiles are not tolerated. Data must be present.
* **Allow-missing mode**: missing data is filled with default values.

When allow-missing mode is enabled:

* floating-point variables use NaN for missing values,
* unsigned integer variables use a placeholder fill value (since NaN is not representable).

This is useful for operational pipelines where tile completeness may vary, but it should
be enabled deliberately because it may hide upstream acquisition or delivery issues.

Attributes and metadata
-------------------------

Attribute merging is handled separately from data merging and follows the module-wide
“conservative merge” approach:

* attributes are combined across tiles using known rules for important fields,
* ambiguous cases are avoided rather than guessed,
* and product-specific attribute updates may be applied after the merge.

(See :ref:`attributes-merging-strategies` for the attribute policy.)

Performance and chunking
-------------------------

After merging, datasets are rechunked using the “preferred chunking” information
available in the tile metadata. This aims to keep:

* storage efficient,
* access patterns fast (especially for cloud / object storage),
* compatibility with lazy reading and distributed computation.

Sanity checks
-------------------------

A validation utility is provided to compare the merged product against the original
tiles and detect unexpected inconsistencies.

The sanity checks are designed to ensure:

* each tile matches the corresponding region in the merged product,
* dimensions and coordinates remain consistent,
* variable types remain unchanged,
* selected metadata fields match (while ignoring known “expected-to-differ” fields).

This is intended as a quality gate to catch merging regressions early in development
and testing.

Summary of design intent
-------------------------

The data merge aims to be:

* **structure-preserving**: keep the same group layout as input tiles,
* **geometrically safe**: avoid overlaps and inconsistent grids,
* **resolution-aware**: merge each resolution on its own grid,
* **configurable**: strict by default, optionally tolerant to missing tiles,
* **operationally robust**: includes sanity checks and conservative metadata handling.



.. _attributes-merging-strategies:

Attribute merging strategies
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When multiple tiles or sub-products are combined into a single product, their metadata
attributes must also be merged in a consistent and predictable way.
This module defines how attributes are merged, which fields receive special handling,
and which situations are considered unsafe or ambiguous.

General principles
--------------------------

The attribute merge follows a few guiding rules:

* Only attributes that are present in **all input tiles** are merged.
* Attributes are merged **recursively**, preserving nested structure.
* Known geospatial and metadata fields use **explicit, well-defined strategies**.
* When no safe merge is possible, the system prefers to **drop or neutralise** values
  rather than produce misleading metadata.

If only a single tile is provided, its attributes are reused without modification.

Recursive merging
--------------------------

Attributes structured as dictionaries are merged recursively.
This means that nested metadata (for example STAC-like structures) is preserved and
combined field by field, following the same rules at every level.

Missing attributes
--------------------------

If an attribute is missing from at least one tile, it is not included in the merged
result.

This avoids partial or inconsistent metadata when inputs do not fully agree on their
attribute content.

Special handling for known attributes
--------------------------------------

Some attributes have a well-defined semantic meaning and therefore require explicit
merging rules:

* **Spatial extent**

  * `bbox`
  * `proj:bbox`
    These are merged to represent the overall spatial coverage of the combined product.

* **Spatial reference and transforms**

  * `proj:transform`
    Merged to ensure the resulting product has a consistent georeferencing.

* **Creation time**

  * `created`
    Consolidated into a single, meaningful creation timestamp.

* **Coordinates metadata**

  * `coordinates`
    Merged to preserve a valid coordinate declaration.

* **Ignored attributes**

  * `history`
  * `proj:wkt2`
    These attributes are intentionally ignored during merging to avoid uncontrolled growth
    or inconsistent representations.

Generic attributes
--------------------------

For attributes that are not explicitly listed above:

* If all tiles provide the same value, that value is kept.
* If values differ and no clear merge strategy exists, the system applies conservative
  rules to avoid introducing incorrect metadata.

List-valued attributes
--------------------------

Lists are merged cautiously:

* If all tiles contain **identical lists**, the list is kept unchanged.
* If lists differ and no safe merge is known, the attribute is cleared rather than
  guessing how to combine values.
* Lists of structured elements (for example lists of dictionaries) are merged
  element-by-element, preserving their overall structure.

This approach prioritises correctness and transparency over completeness.

Post-merge attribute updates
----------------------------

After attributes are merged, additional updates may be applied depending on the product
type.

For example, some Sentinel-2 products require recomputation of derived metadata once
tiles have been combined. These updates:

* Are applied only when relevant for the product type
* May optionally perform more expensive calculations when explicitly requested

This separation ensures that:

* Attribute merging remains generic and predictable
* Product-specific logic is applied only where it is meaningful

Design philosophy
--------------------------

The overall philosophy of attribute merging is:

* **Be conservative**: do not invent metadata
* **Be explicit**: special cases are clearly defined
* **Be safe**: prefer missing or empty attributes over incorrect ones
* **Be extensible**: new product types and merge strategies can be added without
  changing existing behavior

This makes the merging process suitable for operational production environments where
metadata integrity is critical.
