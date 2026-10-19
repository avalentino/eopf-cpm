.. _store_impl:

The reading and writing in CPM have been separated into two different abstraction to mimics the Xarray way of doing and
to be more in line with the DataTree spirit : load a standalone product then write it.


EOReader
=========

EOReader are the base class to implement a DataTree reader.
They request to implement:

  - open_datatree : the reading function
  - guess_can_open : semantic guessing of the capability to open the path : Absolutely no file exist check in this !!!!

Then by adding the EOReaderRegistry.register annotation you can enlist your reader to be available when using eopf.open_datatree function

Use ``EOReaderRegistry.registered()`` to list all registered readers and
``EOReaderRegistry.available()`` to list enabled readers. A registered reader
can be disabled or enabled at runtime with ``EOReaderRegistry.disable(name)``
and ``EOReaderRegistry.enable(name)``. Disabled readers are ignored during
automatic target discovery and rejected when selected by engine name.

Reader registration accepts an optional ``priority`` (default ``0``). Automatic
discovery returns matching readers in descending priority order. Equal reader
priorities are allowed and retain registration order.

Use ``discoverable_by_target=False`` when a reader must only be selected by an
explicit ``engine=...`` argument. Such readers remain registered and available,
but are excluded from automatic target discovery.

Automatic reader discovery may return multiple matches. This is intentional:
``guess_can_open`` is only a heuristic, so readers are tried in registry order
until one opens the product successfully. Writer discovery follows a stricter
rule: multiple matching writers raise an ambiguity error instead of trying
multiple writes, because writing has side effects and must select one output
format deterministically. Select a writer explicitly with ``engine=...`` when
needed.

The CPM Zarr reader uses ``get_xarray_zarr_read_kwargs`` to build its read
options. With Dask available, ``chunks={}`` is the default and preserves the
storage chunking. Without Dask, it defaults to ``chunks=None`` and uses
non-Dask backend arrays. Explicit reader keyword arguments override these
defaults. Pass ``chunks="auto"`` to use xarray's automatic chunking mode
(requires Dask):

.. code-block:: python

    from eopf import open_datatree

    product = open_datatree("/path/to/product.zarr", engine="cpm_zarr", chunks="auto")


.. jupyter-execute::

    from pathlib import Path
    from typing import Any
    from eopf.store.abstract import EOReader
    from eopf.store.reader_registry import EOReaderRegistry
    from xarray import DataTree
    # List available readers:
    print(f"Available readers: {EOReaderRegistry.available()}")


    @EOReaderRegistry.register("custom")
    class EOCustomReader(EOReader):

        def open_datatree(
            self,
            filename_or_obj: str | Path | Any,
            **kwargs: Any,
        ) -> "DataTree":
            """
            Open a DataTree .

            Parameters
            ----------
            filename_or_obj
                Path, URL, store, or file-like object to open.

            **kwargs
                Additional keyword arguments forwarded unchanged to the selected backend.

                Notes
                -----
                Accepted keyword arguments depend on the selected reader/backend.
                Reader-specific defaults, validation, and interpretation are handled
                by the underlying reader implementation, not by this interface.
            """
            return DataTree()

        @classmethod
        def guess_can_open(cls, filename_or_obj: str | Path | Any) -> bool:
            """
            Test if this reader can likely open the given path.
            No existence check is performed.
            """
            # We don't want this engine to be selected
            return False

    print(f"Available readers after register: {EOReaderRegistry.available()}")


EOWriter
=========

EOWriter are the base class to implement a DataTree writer.
They request to implement:

  - write : the reading function
  - guess_can_write : semantic guessing of the capability to write the product path : Absolutely no file exist check in this !!!!

Then by adding the EOWriterRegistry.register annotation you can enlist your writer to be available when using
eopf.write_datatree function.

Writers registered with the default ``discoverable_by_target=True`` participate in target-based discovery when
``write_datatree(..., engine=None)`` is used. In that case, the registry calls ``guess_can_write`` on registered
discoverable writers and raises an ambiguity error if more than one writer matches the target.

Writers registered with ``discoverable_by_target=False`` are excluded from automatic target discovery, but remain
available by explicit engine name. This is useful for specialized or limited writers that should only be selected on
purpose.

Writer registration also accepts an optional ``priority`` (default ``0``). When
several enabled, discoverable writers match a target, only the unique
highest-priority writer is selected. Equal highest priorities raise an ambiguity
error. A priority of ``0`` is therefore valid for a single matching writer, but
multiple unprioritized matching writers are ambiguous.

After registration, a writer can be disabled with ``EOWriterRegistry.disable(name)``. A disabled writer remains
registered, but is hidden from ``available()``, ignored during target discovery, and rejected when selected by engine
name. Use ``EOWriterRegistry.registered()`` to list all registered writers, including disabled ones. It can be
enabled again with ``EOWriterRegistry.enable(name)``. This availability control is separate from
``discoverable_by_target``, which only controls automatic selection from a target filename.

.. code-block:: python

    @EOWriterRegistry.register("custom")
    class EOCustomWriter(EOWriter):
        ...

    EOWriterRegistry.disable("custom")
    EOWriterRegistry.enable("custom")
    write_datatree(dtree, "product.custom", engine="custom")

The ``engine`` argument of ``write_datatree`` is an EOPF writer registry key,
not an xarray backend engine. For example, ``engine="cpm_netcdf"`` selects the
EOPF NetCDF writer. To select the xarray NetCDF backend used internally by that
writer, pass ``backend_engine``:

.. code-block:: python

    write_datatree(
        dtree,
        "product.nc",
        engine="cpm_netcdf",
        backend_engine="h5netcdf",
    )

``backend_engine`` is forwarded as ``DataTree.to_netcdf(engine=...)`` by the
``cpm_netcdf`` writer. It is not an EOPF writer selection key and it is not
used by ``eopf convert``.


.. jupyter-execute::

    from eopf.store.abstract import EOWriter
    from eopf.store.writer_registry import EOWriterRegistry
    from xarray import DataTree
    # List available writers:
    print(f"Available writers: {EOWriterRegistry.available()}")


    @EOWriterRegistry.register("custom")
    class EOCustomWriter(EOWriter):

        # Set this to true if write() supports returning a lazy result and
        # accepts compute=True to complete the write synchronously.
        SUPPORTS_ASYNC_WRITE = False

        def write(
            self,
            dtree: "DataTree",
            filename_or_obj: str | Path | Any,
            **kwargs: Any,
        ) -> Any:
            """

            Parameters
            ----------
            dtree
            filename_or_obj
            kwargs
            """
            ...
            pass

        @classmethod
        def guess_can_write(cls, filename_or_obj: str | Path | Any) -> bool:
            """
            Test if the filename looks compatible with this writer.
            No existence check is performed.

            Parameters
            ----------
            filename_or_obj : path/obj to test

            Returns
            -------
            bool
            """
            return False

    print(f"Available writers after register: {EOWriterRegistry.available()}")


To register a writer that must be selected explicitly:

.. code-block:: python

    @EOWriterRegistry.register("custom_fast_writer", discoverable_by_target=False)
    class EOCustomFastWriter(EOWriter):
        ...

    write_datatree(dtree, "product.zarr", engine="custom_fast_writer")

The built-in ``fast_zarr`` writer follows this pattern. Inspired by the ACRI-ST
FastZarrStore idea, it writes DataTree products through direct Zarr API calls
and is intended for metadata-heavy products where xarray metadata creation
dominates the write time. It is not selected from the ``.zarr`` target
extension; select it explicitly:

.. warning::

   ``fast_zarr`` is experimental. It is a narrow performance path, not a stable
   replacement for ``cpm_zarr``. Its supported API and behavior may still
   change.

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
* ``fast_zarr_subdatatree``: experimental. Supported only with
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

.. code-block:: python

    write_datatree(dtree, "product.zarr", engine="cpm_zarr_subdatatree", compute=True)
    write_datatree(dtree, "product.zarr", engine="fast_zarr_subdatatree", compute=True)

Use these writers only for local filesystem targets. For S3 outputs, enable
triggering S3 staging and keep the declared output engine as ``cpm_zarr`` or
``fast_zarr``; triggering will use the sub-DataTree writer only against the
local staged product when needed. ``use_obstore`` can still be set in this
case: it applies to the final upload of the staged product to S3.


.. _Zarr: https://zarr.readthedocs.io/en/stable/
