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


.. jupyter-execute::

    from eopf.store.abstract import EOWriter
    from eopf.store.writer_registry import EOWriterRegistry
    from xarray import DataTree
    # List available writers:
    print(f"Available writers: {EOWriterRegistry.available()}")


    @EOWriterRegistry.register("custom")
    class EOCustomWriter(EOWriter):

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


.. _Zarr: https://zarr.readthedocs.io/en/stable/
