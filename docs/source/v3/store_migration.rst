Store migration guide
============================================================================

Overview
--------

CPM V3 removes the ``EOProductStore`` abstraction and aligns opening and reading
semantics with **Xarray**. This means reader and writers are two distinct implementations.

This affects any code that previously relied on ``EOProductStore`` class implementation such as
EOZarrStore or EOSafeStore.

This also means that you are no longer tied to CPM Reader/Writer and you can use directly Xarray.

For the `zarr` format we mostly provide default parameters values such as encoding and chunk but using directly Xarray is still valid. The cpm engine name is `cpm_zarr` both for open_datatree and write_datatree/cpm.to_zarr.

For `Safe` of course you will need our EODataTreeSafeReader but it is automatically chosen by eopf.open_datatree when the path represent a SAFE product. The engine name for open_datatree is `safe`. No writer is yet available


What changed in MappingFactory
-----------------------------------

MappingFactory no longer accept AnyPath as mapping file or folder. Indeed since mapping should always be local files
it is now requesting pathlib.Path.

What changed in EOAccessors
---------------------------

EOAccessor API has beeen simplified with the removal of the is_group/is_variable/iter as these doesn't match the real usage of the accessor.

EOAccessorFactory has been renamed EOAccessorRegistry


What changed in opening
--------------------------

**Before (CPM V2)**

Opening a product would require accessing the low level Store, opening it and loading a product.
It was not clear at all what was the role of the name in the 'load' function and how the path would be resolved.
There was a store resolving mecanism but that would end up in 20 lines of code to simply open a product.



.. code-block:: python

    from eopf.product import EOProduct
    from eopf.store.zarr import EOZarrStore
    import eopf.common.constants

    # input is a product in zarr format on local disk
    input_product_id = "new_product" # select a name for your product
    input_dir = DIR_TO_WRITE_YOUR_PRODUCT / 'new_zarr_product.zarr'

    with EOZarrStore(url=input_dir).open(
        mode=eopf.common.constants.OpeningMode.OPEN
    ) as st:
        new_eoproduct = st.load(input_product_id)
        # You can now read and use you product
        new_eoproduct.tree()


**After (CPM V3)**

The EOReader resolution is direclty handled internally in open_datatree. If no EOReader is able to read
then it fall back to Xarray own open_datatree version.

.. code-block:: python

   from eopf import open_datatree

   input_dir = DIR_TO_WRITE_YOUR_PRODUCT / 'new_zarr_product.zarr'
   new_eoproduct = open_datatree(input_dir)
   # You can now read and use you product
   new_eoproduct.tree()

You can also precise the engine you want and additional parameters handled by it,
if the engine is not available in CPM EOReaderRegistry it will fall back to Xarray open_datatree:

.. code-block:: python

   from eopf import open_datatree

   input_dir = DIR_TO_WRITE_YOUR_PRODUCT / 'new_zarr_product.zarr'
   new_eoproduct = open_datatree(input_dir, engine="safe")
   # You can now read and use you product
   new_eoproduct.tree()

You can list the available CPM engines:

.. code-block:: python

   from eopf.store.reader_registry import EOReaderRegistry

   print(f"Available engines: {EOReaderRegistry.available()}")

You can implement your own EOReader but inheriting this abstract class and registering it to the EOReaderRegistry using the decorator


.. note::

    By default the reading on an S3 bucket of a Zarr will use obstore. You can deactivate it using the "use_obstore" flag on open_datatree

What changed in writing
--------------------------

**Before (CPM V2)**

Same story as per opening, writing a product would require accessing the low level Store, opening it and writing a product.
It was not clear at all what was the role of the name in the setitem [] function and how the path would be resolved for writing.
There was a store resolving mecanism but that would end up in 20 lines of code to simply write a product.



.. code-block:: python

    import os
    import os.path as osp

    # The first thing to do is importing the desired Store
    from pathlib import Path
    import json
    from eopf.store.zarr import EOZarrStore
    import eopf.common.constants
    from eopf.common.file_utils import AnyPath
    from eopf.common.temp_utils import EOTemporaryFolder

    # Get a temporary folder to work in
    # It will be automatically deleted at the end of execution
    DIR_TO_WRITE_YOUR_PRODUCT = EOTemporaryFolder().get()
    # write an EOProduct in zarr format
    # Edit url with an existing path to make it work
    # Edit the opening mode
    with EOZarrStore(url=DIR_TO_WRITE_YOUR_PRODUCT).open(
        mode=eopf.common.constants.OpeningMode.CREATE_OVERWRITE
    ) as st:
        # Actually write the product to the store in DIR_TO_WRITE_YOUR_PRODUCT/new_zarr_product.zarr
        st["new_zarr_product"] = new_eoproduct
        # the store will be automatically closed as it is a context manager
        # but you can manually use st.close()


**After (CPM V3)**

The EOReader resolution is direclty handled internally in open_datatree. If no EOReader is able to read
then it fall back to Xarray own open_datatree version.

.. code-block:: python

   from eopf import write_datatree

   output_dir = DIR_TO_WRITE_YOUR_PRODUCT / 'new_zarr_product.zarr'
   fut = write_datatree(new_eoproduct,output_dir)

You can also precise the engine you want and additional parameters handled by it,
if the engine is not available in CPM EOReaderRegistry it will fall back to Xarray open_datatree:

.. code-block:: python

   from eopf import write_datatree

   output_dir = DIR_TO_WRITE_YOUR_PRODUCT / 'new_zarr_product.zarr'
   write_datatree(new_eoproduct,output_dir,engine="cpm_zarr")

You can list the available CPM writing engines:

.. code-block:: python

   from eopf.store.writer_registry import EOWriterRegistry

   print(f"Available writer engines: {EOWriterRegistry.available()}")

You can implement your own EOWriter but inheriting this abstract class and registering it to the EOWriterRegistry using the decorator

.. warning::

    The lifecycle of the writing regarding dask (ie if compute=False returning a dask delayed object) is to be handled by the user exactly like in Xarray.
    In CPM V2 it was really badly handled internally by each store with unspecified behaviour at interruption.
    Of course, in the triggering this is handled internally.


Changes in Codecs
-------------------

Codec specification when writing to zarr have significantly changed.
It is now in line with xarray specification:

- If encoding is not provided : Encoding is taken from DataArray attributes
- If encoding is provided : it is a dictionary of "DataArrayPathWithinDataTree":<encoding>. If some encoding are missing for somme array our EOXarrayDataTreeZarrWriter
  will put the default_codec. This default codec can be override in the write_datatree parameters
- If encoding is provided but empty dict {} : All encoding are set to the default_codec one


Zarr V2 and zarr  v3 codecs are not compatible. You have to drop the encoding of a v2 loaded DataTree to use Zarr V3

Thus the encoding parameter in triggering definition have been quite changed:


.. code-block::

      writer_params:
        default_codec: !ZarrCompressor
          cname: "zstd"
          clevel: 3
          shuffle: 2
          blocksize: 0
        # Need an empty encoding to activate encoding params in writer else no encoding is provided and will take the one
        # in the variables attributes
        encoding: { }


CPM provides several tool to automatically create the correct Blosc codec in 'eop.common.type_utils' such as 'get_blosc_codec'
