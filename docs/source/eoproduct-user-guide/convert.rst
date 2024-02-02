.. _convert:


How to convert products using eopf-cpm
=================================

eopf-cpm provide a mechanism that allow users to convert legacy products to other accepted stores.

* :py:class:`~eopf.store.convert` Function that perform product conversion
* :py:class:`~eopf.store.safe.EOSafeStore` Class that can read legacy SAFE products.
* :py:class:`~eopf.store.zarr.EOZarrStore` Class that can read / write Zarr products.
* :py:class:`~eopf.store.cog.EOCogStore` Class that can read / write COG products.
* :py:class:`~eopf.store.netcdf.EONetCDFStore` Class that can read / write netCDF products.

Converting a legacy product (safe format) into new Zarr format
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
.. code-block:: python

    from eopf.store.safe import EOSafeStore
    from eopf.store.zarr import EOZarrStore
    from eopf.store.conveniences import convert
    safe_store = EOSafeStore('path/to/safe')
    zarr_store = EOZarrStore('path/to/zarr')
    convert(safe_store, zarr_store)

Converting a legacy product stored in a s3 bucket (safe format) into new Zarr format.
In order to establish connection to an S3 bucket, the user must provide credentials in python-like structure. (Dictionary)
Passing the structure to convert method is performed by ``source_kwargs`` and ``target_kwargs`` parameters, depending on usage.
If both source / target interact with S3 bucket, then the structure must be passed for both as in example below.

.. code-block:: python

    S3_CONFIG = dict(key='public_key', secret='secret_key', client_kwargs=dict(endpoint_url='https://endpoint.com', region_name='region_name'))
    from eopf.store.safe import EOSafeStore
    from eopf.store.zarr import EOZarrStore
    from eopf.store.conveniences import convert
    safe_store = EOSafeStore('s3::path/to/safe')
    zarr_store = EOZarrStore('s3::path/to/zarr')
    convert(safe_store, zarr_store, source_kwargs=S3_CONFIG, target_kwargs=S3_CONFIG)

Aside from connection credentials, user can define custom parameters for stores that write product.

.. code-block:: python

    target_store_config = dict(dask_compression='algorithm', dask_comp_level='level', dask_shuffle='shuffle')
    from eopf.store.safe import EOSafeStore
    from eopf.store.zarr import EOZarrStore
    from eopf.store.conveniences import convert
    safe_store = EOSafeStore('s3::path/to/safe')
    zarr_store = EOZarrStore('s3::path/to/zarr')
    convert(safe_store, zarr_store, target_kwargs=target_store_config)

By default eopf-cpm use the following configurations for writing stores:

EOZarrStore
~~~~~~~~~~~

TODO:
dask_compression: algo used for compression
dask_comp_level: how much to compression
dask_shuffle: changes the way data are stored on disk


 =================== ========== ==================================================================
  Parameter           Default    Options
 =================== ========== ==================================================================
  dask_compression    ZSTD       ZSTD, BLOSCLZ, LZ4, LZ4HC, ZLIB, SNAPPY
  dask_comp_level     3          1-9
  dask_shuffle        2          NOSHUFFLE (0), SHUFFLE (1), BITSHUFFLE (2) or AUTOSHUFFLE (-1)
 =================== ========== ==================================================================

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

EONetCDFStore
~~~~~~~~~~~~~

 ===================== ======================= =============
  Parameter             Default                 Options
 ===================== ======================= =============
  netcdf_compression    True (default: zlib)    True/False
  netcdf_comp_level     4                         1-9
  netcdf_shuffle        YES                       YES/NO
 ===================== ======================= =============
