.. _convert:


How to convert products using eopf-cpm ?
========================================

eopf-cpm provides a high-level conversion mechanism to transform legacy
products into supported DataTree-backed storage formats.

* :py:func:`~eopf.store.convert.convert` function that performs product conversion
* :py:class:`~eopf.store.safe_reader.EODataTreeSafeReader` Class that can read legacy SAFE products.
* :py:class:`~eopf.store.zarr_reader.EODataTreeZarrReader` Class that can read Zarr products.
* :py:class:`~eopf.store.zarr_writer.EODataTreeZarrWriter` Class that can write Zarr products.



Dask resources configuration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

For pure I/O conversion using input SAFE without further computation we discourage the use of Dask cluster (even local one)
as the overhead of small conversion task can be pretty big.

If the ``store__convert__use_multithreading`` EOConfiguration is set to ``True`` (default: ``False``), the Dask cluster will be initialized
within :py:class:`~eopf.dask_utils.dask_context_manager.DaskContext` using :py:func:`~eopf.dask_utils.dask_context_utils.init_from_eo_configuration`.
See :ref:`dask_python_usage` for examples of configuring Dask from
Python and EOConfiguration.
The ``eopf convert`` CLI enables this mode with ``--use-multithreading``.
If no dask configuration is already loaded, call
``EOConfiguration().load_default_file()`` or provide ``dask_context`` values
explicitly before conversion.



Converting a local legacy product (safe format) into new format
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Conversion of a product stored locally:**

We provide below an example of a S3B_OL_2_LFR product conversion from safe to zarr format:

.. jupyter-execute::

    import os
    import os.path as osp
    from eopf.config import EOConfiguration
    from eopf.store.convert import convert

    EOConfiguration().load_default_file()
    EOConfiguration()["store__convert__use_multithreading"] = False

    path_to_safe  = os.path.join(os.getcwd(), 'docs', \
    'source', '_data', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3')
    path_to_zarr = os.path.join(os.getcwd(), 'docs', 'build', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.zarr')
    # Add this parameter if you want to overwrite the output of the conversion if it already exists
    target_store_config = dict(mode="w")

    # Apply conversion
    result = convert(path_to_safe, path_to_zarr, target_store_kwargs=target_store_config)

.. note::

    convert function provides an additional `naming_strategy` to define the naming strategy of the output product parameter
    with the following possibilities:

        - GIVEN : keep origin target_path.
        - PRODUCT_NAME : target_path / product.name + engine extension ( engine parameter is then mandatory in target_store_kwargs)
        - PRODUCT_ID: target_path / product.id + engine extension ( engine parameter is then mandatory in target_store_kwargs)

    The ``engine`` value in ``target_store_kwargs`` is an EOPF writer engine
    such as ``cpm_zarr`` or ``cpm_netcdf``. It is used to select the EOPF
    writer and, with ``PRODUCT_NAME`` or ``PRODUCT_ID``, to resolve the output
    extension. It is not an xarray backend engine.


.. note::

   With the exception of Sentinel 1 and Sentinel 2 L0 products, the conversion is done entirely via EOPF-CPM; no need for
   external dependencies. Nevertheless, for the aforementioned product types one needs to install the L0 Processor
   `L0 Processor <https://gitlab.eopf.copernicus.eu/L0/l0>`__ together with EOPF-CPM. The version L0 Processor should
   be greater than 1.4.2 or at least commit a2ca54c5755de61fe401a09f112a69c1c2f98fde.

.. jupyter-execute::

    import os
    import os.path as osp
    from eopf.config import EOConfiguration
    from eopf.store.convert import convert
    from eopf.common.opening import OpeningMode
    from eopf.common.file_utils import AnyPath

    EOConfiguration().load_default_file()
    EOConfiguration()["store__convert__use_multithreading"] = False

    path_to_safe  = os.path.join(os.getcwd(), 'docs', \
    'source', '_data', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3')
    folder_to_write = os.path.join(os.getcwd(), 'docs', 'build')
    # Add this parameter if you want to overwrite the output of the conversion if it already exists
    target_store_config = dict(mode="w",engine="cpm_zarr")

    # Apply conversion
    convert(path_to_safe, folder_to_write, naming_strategy="PRODUCT_ID", target_store_kwargs=target_store_config)

    # List product, should have the PRODUCT_ID filenaming convention : S03OLCLFR_20230724T155518_0019_B097_SXXX.zarr
    AnyPath.cast(folder_to_write).glob("S03OLCLFR*")[0].fs_path

.. note::

   The attributes "stac_discovery/id" will be computed using the default\_filename\_convention of PDFS. In case it
   case some requested attributes to build it are missing a warning will be logged and the 'id' will be the one
   from the mapping metadata section.

**Converting a legacy product stored in a s3 bucket (safe format) into new Zarr format:**

The conversion supports conversion both from local and remote s3 storage, from SAFE/SEN3/zip legacy zip formats.
However, some limitations apply:
- For Sentinel-2 products on remote s3 storage, the convert function will download the product automatically in a temporary folder;
due to current limitations of rasterio on reading large JP2000 from s3. Make sure enough space is available on your computer under /tmp/eopf_<>.
- All products in zip format, either stored locally or on remote storage, will be decompressed in a temporary folder; due to limitations
of reading various data formats from zip format. Make sure enough space is available on your computer under /tmp/eopf_<>.


For Sentinel-1 and Sentinel-3 products we provide the user the ability to read products directly from s3 storage, via direct_read parameter.
Nevertheless, the parameter is set by default to False, as directly reading from s3 storage can result in longer conversion times.
To demonstrate this, we have tested various product types' conversion from local storage, s3 storage with temporary download (indirect read),
s3 direct read, and s3 indirect read from zip format; see table below for results. Note, the remote storage was located more than 1000km away
from the computer carrying in the conversion. With indirect reading, the convert will first download and the product, under /tmp/eopf_<>,
unzip if necessary and then carry the conversion starting from the local copies.

============== ====================== ========================= ====================== =========================
 Product type   local convert (safe)   s3 indirect read (safe)   s3 direct read (safe)  s3 indirect read zipped
============== ====================== ========================= ====================== =========================
 S03OLCL0\_.    ``*24s``                58s                       136s                   na
 S03SLSRBT      ``*340s``               351s                      559s                   413s
 S03OLCLFR      9s                     ``*7s``                    14s                    11s
 S01SEWRAW      137s                   ``*134s``                  614s                   251s
 S01SSMGRD      ``*13s``                26s                       80s                    55s
 S01SSMOCN      ``*6s``                 10s                       24s                    8s
============== ====================== ========================= ====================== =========================

As one can see in the above table, directly reading from s3 storage takes up to 5 times longer; even slower than indirect reading a zipped product.
Nevertheless, if the the remote s3 storage is located in the near vicinity of the conversion computer, i.e. same cluster, we expect the conversion
times to be more favourable.


In order to establish connection to an S3 bucket, you must provide credentials in python-like structure. (Dictionary)
Passing the structure to convert method is performed by ``source_kwargs`` (if the source path is an s3 bucket) and
``target_kwargs`` (if the target path is an s3 bucket) parameters, depending on usage.
If both source / target interact with S3 bucket, both parameters must be filled as in example below.

.. note::

   If your source file is a zip file, you can add the ``zip::`` prefix before your path. However, the detection of zip format
   is now done automatically, based on the ``.zip`` extension.

   - For a local path, use: ``zip::/path/to/your/local/file.zip``
   - For a path on an s3 bucket, here is an example: ``s3://eopf-public/S1SEWRAW_20230103T225516_0038_A003_T950.zarr``

.. jupyter-execute::
    :hide-code:

    # Check that the environment variables are defined
    s3_key = os.environ.get('S3_KEY')
    s3_secret = os.environ.get('S3_SECRET')
    if s3_key is None or s3_secret is None:
        raise TypeError(f"Failed because one of the environment variables S3_KEY or S3_SECRET (for access to bucket dpr-cpm-input) is not set. Please set these variables")

.. jupyter-execute::

   from eopf.config import EOConfiguration

   # EDIT WITH YOUR PATHS
   path_to_safe = "s3://dpr-cpm-input/cpm/unit_test_data/S3B_OL_1_ERR____20230506T015316_20230506T015616_20230711T065804_0179_079_117______LR1_D_NR_003.SEN3"
   path_to_zarr = os.path.join(os.getcwd(), 'docs', 'build', 'S3B_OL_1_ERR____20230506T015316_20230506T015616_20230711T065804_0179_079_117______LR1_D_NR_003.zarr')

   # DEFINE CONFIGURATION TO ACCESS DATA FROM YOUR S3 BUCKET
   S3_CONFIG = {
       "key": os.environ.get("S3_KEY"), # EDIT WITH YOUR S3 KEY
       "secret": os.environ.get("S3_SECRET"), # EDIT WITH YOUR S3 SECRET KEY
       "client_kwargs": { "endpoint_url": "https://s3.sbg.perf.cloud.ovh.net/", "region_name": "sbg"} # EDIT WITH YOUR CLIENT_KWARGS
   }
   # Add this parameter if you want to overwrite the output of the conversion if it already exists
   target_store_config = dict(mode="w")
   source_store_config = {"storage_options" :S3_CONFIG}
   EOConfiguration()["store__convert__use_multithreading"] = False

   # For the zarr store we don't need to add the storage_options argument because we want to write the target product locally
   result = convert(path_to_safe, path_to_zarr, target_store_kwargs=target_store_config,source_store_kwargs=source_store_config)

.. note::

   One can pass any parameter accepted by the underlying Reader. For Zarr since it is Xarray open_datatree/to_zarr you can pass any parameter accepted by it.


**Use custom store parameters:**

Aside from connection credentials, you can define custom parameters for stores that write product.

.. jupyter-execute::

    from eopf.config import EOConfiguration

    path_to_safe  = os.path.join(os.getcwd(), 'docs', 'source', '_data', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3')
    path_to_zarr = os.path.join(os.getcwd(), 'docs', 'build', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.zarr')
    EOConfiguration()["store__convert__use_multithreading"] = False

    # ADD YOUR CUSTOM CONFIGURATION
    from eopf.common.type_utils import get_blosc_codec
    from numcodecs import Blosc
    target_store_config = dict(
        mode="w",
        encoding={},
        default_codec=get_blosc_codec(
            zarr_format=3,
            cname="zstd",
            clevel=3,
            shuffle=Blosc.BITSHUFFLE,
        )
    )

    # Apply conversion
    result = convert(path_to_safe, path_to_zarr, target_store_kwargs=target_store_config)

By default, eopf-cpm use the following configurations for writing stores:

.. note::

   Please note the following limitations on the current version of the EOPF-CPM conversion
    - If you want to use an archive as input of the conversion, please note that only ``.zip`` extension is handled (not ``.tar.gz``).
    - Conversion does not handle the generation of output archives. In other words, you can specify a path to a zip file
      or to a normal file for the input_path of the conversion, and only a path to a normal (non zipped) file for the
      output_path of the conversion.

EODataTreeZarrWriter
~~~~~~~~~~~~~~~~~~~~

EODataTreeZarrWriter has a ``default_codec`` parameter to set the default codec to use. In order for the writer to
take it into account you also have to set encoding to something else than None (for ex {})

The default codec have the params :
 =================== ========== ==================================================================
  Parameter           Default    Options
 =================== ========== ==================================================================
  codec               ZSTD       ZSTD, BLOSCLZ, LZ4, LZ4HC, ZLIB, SNAPPY
  comp_level          3          1-9
  shuffle             2          NOSHUFFLE (0), SHUFFLE (1), BITSHUFFLE (2) or AUTOSHUFFLE (-1)
 =================== ========== ==================================================================

The parameters mentioned above are used by the `numcodecs  <https://numcodecs.readthedocs.io/en/stable/>`_ library:
it is a Python package providing buffer compression and transformation codecs for use in data storage and communication
applications. Among these codecs, we use one called `Blosc  <https://numcodecs.readthedocs.io/en/stable/blosc.html>`_
which allow to compress data using the Blosc meta-compressor.

Parameters in the table above correspond to the parameters to provide to Blosc in order to apply compression
(the names in brackets are the original parameter names in the Blosc library):

Please consult `Blosc  <https://numcodecs.readthedocs.io/en/stable/blosc.html>`_ to have the full list of possible values
for each parameter.

.. note::

    Zarr V3 have completely changed their codec stac thus product read with old codecs have to drop their internal encoding attributes.

.. The parameters in the below tables need some special attention
   to not be considered misspellings. They are therefore excluded
   from the checks.

.. spelling:word-list::

   netcdf
   num
   zlib
