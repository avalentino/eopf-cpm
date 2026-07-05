CPM 3.0.0rc4 to 3.0.0 migration guide
============================================================================

Overview
--------

This guide lists the differences between tag ``3.0.0rc4`` and the current
worktree used to build this documentation.

It has two scopes:

- committed changes between ``3.0.0rc4`` and ``HEAD``;
- additional local worktree changes currently present on top of ``HEAD``.

It is migration-oriented. It does not try to replace the full changelog or the
full Git diff.

Release identity
----------------

``eopf.__version__`` is now ``3.0.0`` instead of ``3.0.0rc4``.

Conversion changes
------------------

Conversion is stricter and less Dask-heavy by default.

- ``store__convert__use_multithreading`` now defaults to ``false`` in the
  default configuration.
- ``eopf convert`` now has an explicit ``--use-multithreading`` flag.
- ``--target-engine`` now refers to an EOPF writer engine such as
  ``cpm_zarr`` or ``cpm_netcdf``.
- ``--target-engine`` is now required when
  ``--naming-strategy PRODUCT_NAME`` or ``PRODUCT_ID`` is used.
- Conversion now resolves built-in writers through the writer dispatcher, which
  makes generated-name conversion work with lazily registered built-in writers.
- When Dask distributed is missing and multithreaded conversion is requested,
  the error message is now explicit.
- The NetCDF writer now accepts ``backend_engine=...`` and forwards it to
  xarray as the actual NetCDF backend engine.

Migration rules:

- If you were using ``zarr`` as a writer engine name in conversion payloads or
  CLI calls, switch to ``cpm_zarr``.
- If you were relying on implicit multithreaded conversion, opt in explicitly
  with ``--use-multithreading`` or
  ``EOConfiguration()['store__convert__use_multithreading'] = True``.

Dask analysis and sizing helpers
--------------------------------

There is a new Dask analysis surface for ``xarray.DataTree`` products.

- New CLI command: ``eopf analyse``.
- New module: ``eopf.dask_utils.datatree_analyser``.
- New helper API in ``eopf.dask_utils.dask_helpers`` to estimate:

  - minimum useful array size;
  - minimum chunk size;
  - maximum chunk size;
  - maximum worker count.

- New Dask documentation page: ``Datatree Analyser``.
- ``DaskContext`` now warns when the dashboard is requested without ``bokeh``
  installed instead of logging a misleading dashboard URL.

If you want chunking validation in CI or before large workflow runs, this is a
new tool to adopt rather than a required migration.

Triggering and workflow changes
-------------------------------

Triggering gained more validation and more explicit experimental writer
behavior.

- Triggering now validates writer options through
  ``writer.validate_write_options(...)`` instead of checking only the writer
  mode.
- Workflow execution reports are now logged as compact single-line JSON instead
  of a multi-line human-oriented text block.
- S3 staged output documentation is more explicit about limitations and failure
  modes.
- Experimental node-by-node Zarr writing now uses dedicated engines:

  - ``cpm_zarr_subdatatree``
  - ``fast_zarr_subdatatree``

- Direct ``s3://`` use with those sub-DataTree writers is rejected.
- S3 staging may switch to those experimental local writers when the staged
  product is estimated too large for normal runner-side materialization.

Migration rules:

- If you were using experimental ``write_by_subdatatree`` writer parameters,
  switch to the explicit writer engines above.
- If you were writing directly to ``s3://`` with node-by-node experimental
  Zarr writing, move to normal writers or use
  ``triggering__stage_s3_outputs``.
- If you parse workflow report logs, update your log consumer for JSON payloads.

Logging changes
---------------

Logging is less implicit.

- eopf-cpm no longer auto-loads a default logging configuration.
- ``setup_basic_logging(...)`` now calls ``logging.basicConfig(..., force=True)``
  so repeated setup calls replace earlier root logger state.
- The logging guide now documents that applications must configure logging
  explicitly.

Migration rule:

- If your application relied on default CPM logging appearing automatically,
  add explicit logging setup.

Store and writer changes
------------------------

The writer layer is more explicit and exposes more validation hooks.

- ``EOWriter`` now provides ``validate_write_options(...)``.
- ``SUPPORTS_WRITE_BY_SUBDATATREE`` is removed from writers.
- Built-in writers are registered lazily through a centralized map in
  ``writer_dispatcher``.
- ``fast_zarr`` is now documented as an experimental narrow performance writer,
  not a stable drop-in replacement for ``cpm_zarr``.
- ``fast_zarr_subdatatree`` was added as an explicit experimental writer.
- ``cpm_zarr_subdatatree`` was added as an explicit experimental writer.
- Zarr format resolution is centralized.

Synthetic processing utilities
------------------------------

``eopf.computing.utils`` now contains built-in synthetic processing units used
by tests and heavy triggering payloads:

- ``EOImageGeneratorUnit``
- ``EOHeavyProcessingUnit``

Heavy triggering test payloads now use those built-in processing units instead
of test-only processor classes.

Product naming and EOQC changes
-------------------------------

- Product filename generation now caps ``sat:relative_orbit`` at ``999`` and
  emits a warning when the value is larger.
- ``COMMON_inspections.json`` now allows ``sat:relative_orbit`` up to ``9999``
  in quality-control validation.

This means validation and filename generation are now intentionally different:
validation can accept larger values, while filename formatting still applies the
three-digit filename constraint.

Dependencies, typing, and CI
----------------------------

The following repo-level support files changed since ``3.0.0rc4``:

- ``pyproject.toml``
- ``requirements.txt``
- ``requirements-dev.txt``
- ``uv.lock``
- ``.mypy.ini``
- ``.gitlab-ci.yml``

Treat this as a dependency and tooling refresh. Rebuild local environments when
moving from ``rc4`` to the current tree.

Additional local worktree changes on top of HEAD
------------------------------------------------

The current worktree also contains uncommitted changes beyond ``HEAD``. These
are migration-relevant because they change payload keys and secrets behavior.

Processing contract naming
^^^^^^^^^^^^^^^^^^^^^^^^^^

The processing-contract toggle and accessor were renamed to avoid the
satellite-domain ambiguity of "processing model".

- ``PROCESSOR_MODEL`` was renamed to ``PROCESSOR_CONTRACT``.
- ``EOProcessingUnit.processing_model()`` was removed.
- ``EOProcessingUnit.processor_contract()`` is now the accessor.

Migration rules for processor classes:

Before:

.. code-block:: python

   class MyProcessor(EOProcessingUnit):
       PROCESSOR_MODEL = True

   model = MyProcessor.processing_model()

After:

.. code-block:: python

   class MyProcessor(EOProcessingUnit):
       PROCESSOR_CONTRACT = True

   model = MyProcessor.processor_contract()

Secrets and storage option handling
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

- ``s3_secret_alias`` in triggering ``*_params`` sections was renamed to
  ``secret_alias``.
- ``secret_alias`` is now generic: it resolves any secret payload, not only S3
  credentials.
- S3-specific formatting is now applied only when the target path starts with
  ``s3://``.
- Non-S3 targets such as ``https://`` now keep their ``storage_options``
  unchanged.
- ``format_s3_cloud_config(...)`` no longer accepts the deprecated flat S3
  shape. S3 settings must use nested ``client_kwargs``.
- Missing S3 fields now emit a warning and fall back to environment/filesystem
  defaults instead of raising immediately.
- S3 warning logs now include secret name and resolved S3 path context.
- ``FileSecretStore.resolve_secret_name(...)`` now normalizes both
  ``s3://bucket/path`` and ``bucket/path`` bindings and picks the longest
  matching binding.
- ``AnyPath`` and temporary folder secret handling only apply S3 formatting in
  actual S3 code paths.
- ``temporary__folder_create_folder`` was removed. Missing temporary base
  folders are now always created automatically. If creation fails, the
  underlying filesystem or object-store error is raised.

Migration rules for the local worktree
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Before:

.. code-block:: yaml

   reader_params:
     s3_secret_alias: common

After:

.. code-block:: yaml

   reader_params:
     secret_alias: common

S3 secret payloads must now use:

.. code-block:: yaml

   common:
     key: KEY
     secret: SECRET
     client_kwargs:
       endpoint_url: URL
       region_name: REGION

Non-S3 payloads may now use generic secret payloads, for example:

.. code-block:: yaml

   adf_params:
     secret_alias: earthdata

with:

.. code-block:: yaml

   earthdata:
     client_kwargs:
       trust_env: true

Remove ``temporary__folder_create_folder`` from configuration files:

.. code-block:: yaml

   general_configuration:
     temporary__folder: /scratch/eopf/tmp

CPM now creates ``temporary__folder`` and ``temporary__folder_local`` when they
are missing.

Current diff scope
------------------

Committed file set since ``3.0.0rc4`` touches these areas:

- CLI and docs:

  - ``docs/source/command-line-tools.rst``
  - ``docs/source/eoproduct-user-guide/convert.rst``
  - ``docs/source/dask/datatree_analyser.rst``
  - ``docs/source/dask/index.rst``
  - ``docs/source/processor-orchestration-guide/triggering-payload-reference.rst``
  - ``docs/source/v3/rc3_to_rc4_migration.rst``
  - ``docs/source/v3/triggering_migration.rst``
  - ``eopf/cli/cli_analyse.py``
  - ``eopf/cli/cli_convert.py``

- Dask and computing:

  - ``eopf/common/functions_utils.py``
  - ``eopf/computing/utils.py``
  - ``eopf/dask_utils/dask_context_manager.py``
  - ``eopf/dask_utils/dask_helpers.py``
  - ``eopf/dask_utils/datatree_analyser.py``

- Store and conversion:

  - ``eopf/store/abstract.py``
  - ``eopf/store/convert.py``
  - ``eopf/store/fast_zarr_writer.py``
  - ``eopf/store/netcdf_writer.py``
  - ``eopf/store/writer_dispatcher.py``
  - ``eopf/store/zarr_writer.py``

- Triggering:

  - ``eopf/triggering/example/trigger.yaml``
  - ``eopf/triggering/parsers.py``
  - ``eopf/triggering/runner.py``
  - ``eopf/triggering/workflow_types.py``
  - ``eopf/triggering/workflow_writer.py``

- Product, QC, config, and release:

  - ``eopf/__init__.py``
  - ``eopf/config/default/eopf.toml``
  - ``eopf/logging/log.py``
  - ``eopf/product/conveniences.py``
  - ``eopf/qualitycontrol/config/COMMON_inspections.json``

- Test and fixture coverage:

  - ``tests/ut/cli/test_cli_convert_without_dask.py``
  - ``tests/ut/dask_utils/test_dask_helpers.py``
  - ``tests/ut/dask_utils/test_datatree_analyser.py``
  - ``tests/ut/store/test_convert_without_dask.py``
  - ``tests/ut/data/triggering/trigger-heavy.yaml``
  - ``tests/ut/data/triggering/trigger-heavy-s3.yaml``
  - plus updates in existing CLI, store, triggering, Dask, and computing
    tests.

The current local worktree additionally changes:

- ``docs/source/logging.rst``
- ``docs/source/processor-orchestration-guide/triggering-payload-reference.rst``
- ``docs/source/secrets.rst``
- ``docs/source/v3/secrets_migration.rst``
- ``docs/source/v3/triggering_migration.rst``
- ``eopf/common/file_utils.py``
- ``eopf/common/temp_utils.py``
- ``eopf/config/secret_providers/file_secret_store.py``
- ``eopf/triggering/example/trigger.yaml``
- ``eopf/triggering/general_utils.py``
- ``eopf/triggering/parsers.py``
- ``tests/ut/cli/test_trigger.py``
- ``tests/ut/common/test_file_utils.py``
- ``tests/ut/triggering/test_triggering.py``

See also
--------

- :doc:`triggering_migration`
- :doc:`secrets_migration`
- :doc:`convert_migration`
- :doc:`store_migration`
