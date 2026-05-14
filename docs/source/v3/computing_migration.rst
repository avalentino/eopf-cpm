Computing migration guide
============================================================================

Overview
--------

CPM V3 has some changes regarding the computing model.

Types moved to a dedicated file
----------------------------------------

Base types such as ADF and TypeAlias have been moved to eopf.computing.types

What changed in ADF handling
-----------------------------

**Before (CPM V2)**

ADF internal path was automatically turned into an AnyPath.

**After (CPM V3)**

ADF path is a string. It is up to the user to decide how to handle it.
'store_param' have been renamed 'adf_params'. 'storage_options' will be provided in adf_params if any.

What changed in Processing Model
--------------------------------

- Processing model has been upgraded with new capabilities to validate Adf and Parameters passed in kwargs.
- 'can_be_iterable' has been renamed 'is_iterable' as an input is either iterable or not, but can't be both for API clarity.
- Iterable are not consumed because they can be one shot generators

See :ref:`processing_model`

What changed in EOTemporaryFolder
---------------------------------

EOTemporaryFolder still returns an AnyPath.
In order to use it in a store you have to get the xarray form for url and options:

.. code-block:: python

    from eopf.common.temp_utils import EOTemporaryFolder

    any = EOTemporaryFolder().get()
    xarray_url, xarray_kwargs = any.get_url_and_params()

``AnyPath.path`` has been removed. Use ``AnyPath.fs_path`` when you need the
path inside the current fsspec filesystem namespace, for example for local file
APIs or direct filesystem operations:

.. code-block:: python

    any = EOTemporaryFolder().get()
    local_or_fs_path = any.fs_path

``AnyPath.original_url`` has also been removed. Use ``AnyPath.url`` when you
need the user-facing URL, including the protocol when one exists. For S3, this
is the value to pass to APIs that expect ``s3://bucket/key`` rather than the
fsspec-internal ``bucket/key`` path.

.. code-block:: python

    from eopf.common.file_utils import AnyPath

    any = AnyPath.cast("s3://bucket/product.zarr", anon=True)
    zarr_url = any.url

For S3 paths, ``fs_path`` is normalized to the fsspec form ``bucket/key`` even
when a listing or glob operation returns paths relative to the searched prefix.
``url`` remains the external ``s3://bucket/key`` form.

Migration summary:

- Replace ``any_path.path`` with ``any_path.fs_path``.
- Replace ``any_path.original_url`` with ``any_path.url``.
- Prefer ``any_path.get_url_and_params()`` when passing an ``AnyPath`` to
  Xarray/Zarr-style APIs that also need storage options.


What changed in EOConfiguration/logging
---------------------------------------

The path provided when registering a configuration file should be a
``pathlib.Path`` and no longer an ``AnyPath``.

Logging no longer uses the ``EOLogging`` singleton. Runtime code should use
standard Python logging directly:

.. code-block:: python

    import logging

    logger = logging.getLogger(__name__)

For modules and classes, define the logger at module level rather than in
``__init__``.

**Before (CPM V2)**

.. code-block:: python

    from eopf.logging import EOLogging

    class MyProcessor:
        def __init__(self) -> None:
            self._logger = EOLogging().get_logger("my.processor")

        def run(self) -> None:
            self._logger.info("Starting")

**After (CPM V3)**

.. code-block:: python

    import logging

    logger = logging.getLogger(__name__)


    class MyProcessor:
        def run(self) -> None:
            logger.info("Starting")

Logging configuration is now explicit helper functions in
``eopf.logging``:

.. code-block:: python

    from eopf.logging import (
        configure_logging_from_default,
        configure_logging_from_file,
        reset_logging,
        setup_basic_logging,
    )

    setup_basic_logging(level="INFO")
    configure_logging_from_default()
    configure_logging_from_file("logging.json")
    reset_logging()

``logging__level`` is no longer enforced globally. Setting
``EOConfiguration().logging__level`` or payload
``general_configuration.logging.level`` does not change existing loggers and
does not override levels loaded from JSON/YAML logging configuration files. It
is only consumed by triggering when ``triggering__use_basic_logging`` is true,
where the value is passed to ``setup_basic_logging``.

``logging__dask_level`` follows the same explicit model. It is applied by the
triggering runner, but outside triggering setting
``EOConfiguration().logging__dask_level`` does nothing by itself. Non-triggering
code must call ``set_dask_log_level(...)`` explicitly:

.. code-block:: python

    from eopf import EOConfiguration
    from eopf.logging import set_dask_log_level

    if EOConfiguration().has_value("logging__dask_level"):
        set_dask_log_level(EOConfiguration().logging__dask_level)

For triggering payloads, choose exactly one logging setup mode:

- ``general_configuration.triggering__use_basic_logging: true`` for
  ``logging.basicConfig`` style logging.
- ``general_configuration.triggering__load_default_logging: true`` to load the
  default logging files shipped with eopf-cpm.
- a top-level ``logging`` list to load custom JSON/YAML logging configuration
  files.

Do not combine ``triggering__use_basic_logging`` with
``triggering__load_default_logging`` or with top-level ``logging`` files.
