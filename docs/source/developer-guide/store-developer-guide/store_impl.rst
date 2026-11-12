.. _store_impl:

The reading and writing in CPM have been separated into two different abstraction to mimics the Xarray way of doing and
to be more in line with the DataTree spirit : load a standalone product then write it.


EOReader
========

EOReader is the base class for implementing a DataTree reader.

A reader implementation must provide:

* ``open_datatree``: the function responsible for opening a product and
  returning a ``DataTree``.
* ``guess_can_open``: a lightweight heuristic used during automatic reader
  discovery. This method must not perform filesystem existence checks or
  expensive I/O operations.

Readers are discovered through Python entry points. To make a reader available
to ``eopf.open_datatree()``, implement a subclass of ``EOReader`` and expose it
through the ``eopf_readers`` entry-point group in your package configuration.

Example entry-point declaration:

.. code-block:: toml

    [project.entry-points.eopf_readers]
    custom = "my_package.reader:EOCustomReader"

The referenced object must be an ``EOReader`` subclass.

Use ``EOReaderRegistry.registered()`` to list all discovered readers and
``EOReaderRegistry.available()`` to list enabled readers.

A discovered reader can be disabled or enabled at runtime with
``EOReaderRegistry.disable(name)`` and
``EOReaderRegistry.enable(name)``.

Disabled readers are ignored during automatic discovery and cannot be selected
explicitly via the ``engine`` argument.

Reader discovery accepts an optional priority. Matching readers are tried in
descending priority order. Readers with equal priority preserve discovery
order.

Use ``discoverable_by_target=False`` when a reader must only be selected
explicitly through ``engine=...``. Such readers remain available but are
excluded from automatic target discovery.

Automatic reader discovery may return multiple matching readers. This is
intentional because ``guess_can_open()`` is only a heuristic. Matching readers
are tried sequentially until one successfully opens the product.

Writer discovery follows a stricter rule: multiple matching writers raise an
ambiguity error rather than attempting multiple writes, because writing has side
effects and must select a single output format deterministically. Select a
writer explicitly with ``engine=...`` when needed.

The CPM Zarr reader uses ``get_xarray_zarr_read_kwargs`` to build its read
options. With Dask available, ``chunks={}`` is the default and preserves the
storage chunking. Without Dask, it defaults to ``chunks=None`` and uses
non-Dask backend arrays. Explicit reader keyword arguments override these
defaults. Pass ``chunks="auto"`` to use xarray's automatic chunking mode
(requires Dask):

.. code-block:: python

    from eopf import open_datatree

    product = open_datatree(
        "/path/to/product.zarr",
        engine="cpm_zarr",
        chunks="auto",
    )


.. jupyter-execute::

    from pathlib import Path
    from typing import Any

    from eopf.store.abstract import EOReader
    from eopf.store.reader_registry import EOReaderRegistry
    from xarray import DataTree


    # List available readers discovered through entry points.
    print(f"Available readers: {EOReaderRegistry.available()}")


    class EOCustomReader(EOReader):

        def open_datatree(
            self,
            filename_or_obj: str | Path | Any,
            **kwargs: Any,
        ) -> DataTree:
            """
            Open a DataTree.

            Parameters
            ----------
            filename_or_obj
                Path, URL, store, or file-like object to open.

            **kwargs
                Additional keyword arguments forwarded unchanged to the
                selected backend.

                Notes
                -----
                Accepted keyword arguments depend on the selected reader/backend.
                Reader-specific defaults, validation, and interpretation are
                handled by the underlying reader implementation, not by this
                interface.
            """
            return DataTree()

        @classmethod
        def guess_can_open(
            cls,
            filename_or_obj: str | Path | Any,
        ) -> bool:
            """
            Test whether this reader can likely open the given target.

            No filesystem
            """
            return False

EOWriter
=========

EOWriter are the base class used to implement a DataTree writer.

A writer implementation must provide:

* ``write``: the actual writing implementation.
* ``guess_can_write``: a lightweight capability check used during automatic
  discovery. This method must **not** perform file existence checks or modify
  the target.

Writers are discovered through Python entry points in the
``eopf_writers`` group. Writer implementations are discovered lazily and loaded
only when required.

A writer class should define:

* ``WRITER_NAME``
* ``DISCOVERABLE_BY_TARGET``
* ``PRIORITY``

Writers with ``DISCOVERABLE_BY_TARGET = True`` participate in automatic target
selection when ``write_datatree(..., engine=None)`` is used.

During automatic writer discovery, the registry evaluates
``guess_can_write`` for all enabled and discoverable writers. Unlike reader
selection, writer selection must resolve to exactly one writer because writing
has side effects. If multiple matching writers share the same highest priority,
an ambiguity error is raised.

Use ``DISCOVERABLE_BY_TARGET = False`` when a writer must only be selected
explicitly through the ``engine`` argument.

A registered writer can be disabled with
``EOWriterRegistry.disable(name)``. Disabled writers remain registered but are
hidden from ``available()``, ignored during automatic target discovery and
rejected when selected explicitly by engine name.

Use ``EOWriterRegistry.registered()`` to list all registered writers,
including disabled ones.

Use ``EOWriterRegistry.available()`` to list currently enabled writers.

Example:

.. code-block:: python

    from pathlib import Path
    from typing import Any

    from eopf.store.abstract import EOWriter
    from xarray import DataTree


    class EOCustomWriter(EOWriter):

        WRITER_NAME = "custom"
        DISCOVERABLE_BY_TARGET = True
        PRIORITY = 0

        # Set this to True if write() supports returning a lazy result and
        # accepts compute=True to complete the write synchronously.
        SUPPORTS_ASYNC_WRITE = False

        def write(
            self,
            dtree: DataTree,
            filename_or_obj: str | Path | Any,
            **kwargs: Any,
        ) -> Any:
            pass

        @classmethod
        def guess_can_write(
            cls,
            filename_or_obj: str | Path | Any,
        ) -> bool:
            """
            Test if the target looks compatible with this writer.
            No existence check is performed.

            Parameters
            ----------
            filename_or_obj : path/obj to test

            Returns
            -------
            bool
            """
            return False

Register the writer through the package entry points:

.. code-block:: toml

    [project.entry-points."eopf_writers"]
    custom = "my_package.writer:EOCustomWriter"

To register a writer that must be selected explicitly:

.. code-block:: python

    class EOCustomFastWriter(EOWriter):

        WRITER_NAME = "custom_fast_writer"
        DISCOVERABLE_BY_TARGET = False
        PRIORITY = 100

        ...

.. code-block:: toml

    [project.entry-points."eopf_writers"]
    custom_fast_writer = "my_package.writer:EOCustomFastWriter"

.. code-block:: python

    write_datatree(dtree, "product.zarr", engine="fast_zarr", compute=True)

With ``compute=False``, metadata is created immediately and the returned value
is the pending Dask store operation for array chunks, matching xarray-style
lazy write scheduling. ``compute=False`` is not supported by the
``fast_zarr_subdatatree`` writer.

Use ``fast_zarr`` only for full-product Zarr writes where the direct Zarr path
is acceptable and metadata creation cost dominates the write time.

The supported API is intentionally restricted:

* ``mode``: only ``"w"`` and ``"w-"`` are supported.
* ``compute``: supported. With ``compute=False``, metadata is created
  immediately and array writes are returned as a Dask operation.
* ``cpm_fast_zarr_subdatatree``: experimental. Supported only with
  ``compute=True``; Dask-backed arrays are flushed after each DataTree node.
  Treat this writer as local-filesystem-only. Direct ``s3://`` targets are
  rejected; S3 staging uses it only for the local temporary product before
  uploading the completed Zarr directory.
* ``group``, ``consolidated``, ``storage_options``, ``default_codec`` and
  ``zarr_format``: supported.
* ``use_obstore``: supported for S3-backed Zarr stores. By default, it's True.
  it selects obstore (``true``) or fsspec (``false``) for the final upload to S3.
* ``encoding``: only ``chunks``, ``dtype``, ``_FillValue``, ``fill_value``,
  ``compressor`` and ``compressors`` are supported.

Unsupported xarray features are rejected explicitly with
``NotImplementedError`` instead of being silently ignored. This includes append
dimensions, ``mode="a"``, ``mode="r+"``, region writes, safe chunk validation,
coordinate/CF encoding logic such as ``scale_factor`` and ``add_offset``,
and backend-specific xarray keyword arguments outside the list above. For Zarr
v2, ``compute=False`` with ``consolidated=True`` returns a Dask operation that
consolidates metadata after delayed array writes complete. Zarr v3 does not use
the same consolidated metadata model, and ``consolidated=True`` is rejected for
``zarr_format=3``. Use ``cpm_zarr`` when full xarray write semantics are
required.

For workflows that produce very large or deeply nested Zarr products, the
experimental sub-DataTree writers can reduce peak scheduler and runner memory
pressure by flushing one DataTree node before moving to the next one:

Such writers remain available through:
.. code-block:: python

    write_datatree(
        dtree,
        "product.custom",
        engine="custom_fast_writer",
    )

but are never selected automatically from the target path.

.. jupyter-execute::

    from eopf.store.writer_registry import EOWriterRegistry

    print(f"Available writers: {EOWriterRegistry.available()}")

    print(f"Registered writers: {EOWriterRegistry.registered()}")

Use these writers only for local filesystem targets. For S3 outputs, enable
triggering S3 staging and keep the declared output engine as ``cpm_zarr`` or
``cpm_fast_zarr``; triggering will use the sub-DataTree writer only against the
local staged product when needed. ``use_obstore`` can still be set in this
case: it applies to the final upload of the staged product to S3.
}")


.. _Zarr: https://zarr.readthedocs.io/en/stable/
