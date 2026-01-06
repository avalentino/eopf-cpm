.. _convert:


How to convert products using eopf-cpm ?
========================================

eopf-cpm provide a mechanism that allow users to convert legacy products to other accepted stores.

* :py:class:`~eopf.store.conveniences.convert` Function that perform product conversion
* :py:class:`~eopf.store.safe.EOSafeStore` Class that can read legacy SAFE products.
* :py:class:`~eopf.store.zarr.EOZarrStore` Class that can read / write Zarr products.
* :py:class:`~eopf.store.cog.EOCogStore` Class that can read / write COG products ( No yet available ).
* :py:class:`~eopf.store.netcdf.EONetCDFStore` Class that can read / write netCDF products ( No yet available ).



Dask resources configuration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

If the store__convert__use_multithreading EOConfiguration is set ( default to True) the dask cluster will be initialized
within :py:class:`~eopf.dask_utils.dask_context_manager.DaskContext` using :py:func:`~eopf.dask_utils.dask_context_utils.init_from_eo_configuration`.

See :ref:`dask_setup_eo_conf` to get the possibility to configure dask.

If no dask configuration is provided it will use the default : local cluster using all CPUs.



Converting a local legacy product (safe format) into new Zarr format (EOZarrStore)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Conversion of a product stored locally:**

We provide below an example of a S3B_OL_2_LFR product conversion from safe to zarr format:

.. jupyter-execute::

    import os
    import os.path as osp
    from eopf.store.safe import EOSafeStore
    from eopf.store.zarr import EOZarrStore
    from eopf.store.convert import convert
    from eopf.common.constants import OpeningMode
    from eopf.common.file_utils import AnyPath

    path_to_safe  = os.path.join(os.getcwd(), 'docs', \
    'source', '_data', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3')
    path_to_zarr = os.path.join(os.getcwd(), 'docs', 'build', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.zarr')
    # Add this parameter if you want to overwrite the output of the conversion if it already exists
    target_store_config = dict(mode=OpeningMode.CREATE_OVERWRITE)

    # Apply conversion
    result = convert(path_to_safe, path_to_zarr, target_store_kwargs=target_store_config)

.. note::

   If the target_path path, path_to_zarr in the above example, does not contain an extension of the new EO formats (.zarr, .nc, .cog),
   conversion will consider that the target_path is an output directory, and the converted product shall be placed under this directory.
   The name of the converted product will be automatically compiled, following EOPF naming schema (see example below). Otherwise said, if one wants to name
   the converted product to a custom name it will have to provide a target_path with supported extensions; Otherwise, the conversion will
   name the output product and place it under the target_path.

.. note::

   With the exception of Sentinel 1 and Sentinel 2 L0 products, the conversion is done entirely via EOPF-CPM; no need for
   external dependencies. Nevertheless, for the aforementioned product types one needs to install the L0 Processor
   `L0 Processor <https://gitlab.eopf.copernicus.eu/L0/l0>`__ together with EOPF-CPM. The version L0 Processor should
   be greater than 1.4.2 or at least commit a2ca54c5755de61fe401a09f112a69c1c2f98fde.

.. jupyter-execute::

    import os
    import os.path as osp
    from eopf.store.safe import EOSafeStore
    from eopf.store.zarr import EOZarrStore
    from eopf.store.convert import convert
    from eopf.common.constants import OpeningMode
    from eopf.common.file_utils import AnyPath

    path_to_safe  = os.path.join(os.getcwd(), 'docs', \
    'source', '_data', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3')
    folder_to_write = os.path.join(os.getcwd(), 'docs', 'build')
    # Add this parameter if you want to overwrite the output of the conversion if it already exists
    target_store_config = dict(mode=OpeningMode.CREATE_OVERWRITE)

    # Apply conversion
    convert(path_to_safe, folder_to_write, target_store_kwargs=target_store_config)

    # List product, should have the default filenaming convention : S03OLCLFR_20230724T155518_0019_B097_SXXX.zarr
    AnyPath.cast(folder_to_write).glob("S03OLCLFR*")[0].path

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
 S03OLCL0\_.    *24s                   58s                       136s                   na
 S03SLSRBT      *340s                  351s                      559s                   413s
 S03OLCLFR      9s                     *7s                       14s                    11s
 S01SEWRAW      137s                   *134s                     614s                   251s
 S01SSMGRD      *13s                   26s                       80s                    55s
 S01SSMOCN      *6s                    10s                       24s                    8s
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
   is now done automatically, based on the ``.zip` extension.

   - For a local path, use: ``zip::/path/to/your/local/file.zip``
   - For a path on an s3 bucket, here is an example: ``zip::s3://eopf-public/S1SEWRAW_20230103T225516_0038_A003_T950.zarr.zip``

.. jupyter-execute::
    :hide-code:

    # Check that the environment variables are defined
    s3_key = os.environ.get('S3_KEY')
    s3_secret = os.environ.get('S3_SECRET')
    if s3_key is None or s3_secret is None:
        raise TypeError(f"Failed because one of the environment variables S3_KEY or S3_SECRET (for access to bucket dpr-cpm-input) is not set. Please set these variables")

.. jupyter-execute::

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
   target_store_config = dict(mode=OpeningMode.CREATE_OVERWRITE)

   # For the zarr store we don't need to add the storage_options argument because we want to write the target product locally
   result = convert(AnyPath(path_to_safe, **S3_CONFIG), path_to_zarr, target_store_kwargs=target_store_config)

.. note::

   One can use the ``mask_and_scale`` parameter (boolean) to specify whether masking and scaling (in this order) should be applied.
   By default the value of ``mask_and_scale`` is retrieved via EOConfiguration from the parameter ``product__mask_and_scale``.
   However, by setting a boolean value to ``mask_and_scale`` the default value is overridden.


**Use custom store parameters:**

Aside from connection credentials, you can define custom parameters for stores that write product.

.. jupyter-execute::

    path_to_safe  = os.path.join(os.getcwd(), 'docs', 'source', '_data', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3')
    path_to_zarr = os.path.join(os.getcwd(), 'docs', 'build', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.zarr')

    # ADD YOUR CUSTOM CONFIGURATION
    target_store_config = dict(
        mode=OpeningMode.CREATE_OVERWRITE,
        dask_compression='algorithm',
        dask_comp_level='level',
        dask_shuffle='shuffle'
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

EOZarrStore
~~~~~~~~~~~

 =================== ========== ==================================================================
  Parameter           Default    Options
 =================== ========== ==================================================================
  dask_compression    ZSTD       ZSTD, BLOSCLZ, LZ4, LZ4HC, ZLIB, SNAPPY
  dask_comp_level     3          1-9
  dask_shuffle        2          NOSHUFFLE (0), SHUFFLE (1), BITSHUFFLE (2) or AUTOSHUFFLE (-1)
 =================== ========== ==================================================================

The parameters mentioned above are used by the `numcodecs  <https://numcodecs.readthedocs.io/en/stable/>`_ library:
it is a Python package providing buffer compression and transformation codecs for use in data storage and communication
applications. Among these codecs, we use one called `Blosc  <https://numcodecs.readthedocs.io/en/stable/blosc.html>`_
which allow to compress data using the Blosc meta-compressor.

Parameters in the table above correspond to the parameters to provide to Blosc in order to apply compression
(the names in brackets are the original parameter names in the Blosc library):

- **dask_compression (cname):** name of the compression algorithm to use
- **dask_comp_level (clevel):** compression level
- **dask_shuffle (shuffle):** shuffle filter to use for compression. A shuffle filter allows to reorganise input data in different ways
  (shuffle, bitshuffle,...) in order to to compress this data more efficiently (for more details, you can consult the
  `Blosc2 presentation  <https://www.blosc.org/docs/Blosc2-Intro-PyData-Global-2021.pdf>`_)


Please consult `Blosc  <https://numcodecs.readthedocs.io/en/stable/blosc.html>`_ to have the full list of possible values
for each parameter.

.. The parameters in the below tables need some special attention
to not be considered misspellings. They are therefore excluded
from the checks.

.. spelling:word-list::

   netcdf
   num
   zlib

EOCogStore
~~~~~~~~~~

 ================== ========== ===================================================================
  Parameter          Default    Options
 ================== ========== ===================================================================
  cog_lock           False      True/False
  cog_predictor      YES        YES/NO
  cog_compression    DEFLATE    NONE/LZW/JPEG/DEFLATE/ZSTD/WEBP/LERC/LERC_DEFLATE/
                                LERC_ZSTD/LZMA
  cog_num_threads    ALL_CPUS   VALUE/ALL_CPUS
 ================== ========== ===================================================================

The following parameters are described below (the names in brackets are the original parameter names in the cog library):

- **cog_predictor (predictor):** Defaults to NO. Set the predictor for LZW, DEFLATE and ZSTD compression. If YES is specified,
  then standard predictor (Predictor=2) is used for integer data type, and floating-point predictor (Predictor=3) for floating
  point data type (in some circumstances, the standard predictor might perform better than the floating-point one on floating-point data).
  STANDARD or FLOATING_POINT can also be used to select the precise algorithm wished.
- **cog_compression (compress):** NONE/LZW/JPEG/DEFLATE/ZSTD/WEBP/LERC/LERC_DEFLATE/LERC_ZSTD/LZMA]: Defaults to LZW.
  Set the compression to use. Defaults to LZW starting with GDAL 3.4 (default in previous version is NONE).
- **cog_num_threads (num_threads):**  Enable multi-threaded compression by specifying the number of worker threads.
  Default is compression in the main thread.

Fore more details on each parameter, please consult: `Gdal COG documentation  <https://gdal.org/drivers/raster/cog.html>`_

EONetCDFStore
~~~~~~~~~~~~~

 ===================== ======================= =============
  Parameter             Default                 Options
 ===================== ======================= =============
  netcdf_compression    True (default: zlib)    True/False
  netcdf_comp_level     4                         1-9
  netcdf_shuffle        YES                       YES/NO
 ===================== ======================= =============

Please consult the ``EOZarrStore`` section above to have more information on each of these parameters.
