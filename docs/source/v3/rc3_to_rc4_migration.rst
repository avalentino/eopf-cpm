3.0.0rc3 to 3.0.0rc4 migration guide
============================================================================

This guide is based on the changes between the local ``3.0.0rc3`` tag and the
current ``3.0.0rc4`` codebase.

It focuses on user-visible behavior, configuration, and API changes. It is not
a full changelog.

Top-level imports
-----------------

``eopf.__version__`` is now ``3.0.0rc4``.

The package root exports fewer compatibility symbols. Code importing
``EOLogging`` or ``OpeningMode`` from ``eopf`` should be updated.

Before:

.. code-block:: python

   from eopf import EOLogging, OpeningMode

After:

.. code-block:: python

   import logging
   from eopf.common.opening import OpeningMode

   logger = logging.getLogger(__name__)

``OpeningMode`` is now a typing literal alias. Logging is handled through the
standard Python ``logging`` module instead of relying on ``EOLogging`` as a
public root import.

Triggering payload changes
--------------------------

The triggering implementation has been split into smaller modules for input
handling, workflow planning, workflow execution, output writing, callbacks,
progress, validation, and telemetry. Payloads should continue to use the public
``EORunner`` entry point, but code importing internal triggering classes may
need to update imports.

The old top-level ``dask_context`` payload section is deprecated. It is still
accepted in compatibility mode and converted to a context manager declaration,
but new payloads should use ``context_managers``.

Before:

.. code-block:: yaml

   dask_context:
     cluster_type: local
     cluster_config:
       n_workers: 4

After:

.. code-block:: yaml

   context_managers:
     - module: eopf.dask_utils.dask_context_manager
       context_manager: DaskContext
       parameters:
         cluster_type: local
         cluster_config:
           n_workers: 4

``type: filename`` in input and output product declarations is replaced by
``type: file``. Omitted ``type`` values default to ``file``.

Workflow units now support:

- ``active`` as either a boolean or a safe boolean expression;
- ``allowed_to_fail`` for optional units that may fail without failing the
  workflow;
- ``workflow_callbacks`` for external callbacks around workflow events.

Downstream active units cannot use mandatory outputs from an
``allowed_to_fail`` unit. Optional downstream inputs are accepted with a
warning.

Triggering S3 output staging
----------------------------

``3.0.0rc4`` adds optional local staging for workflow outputs targeting
``s3://``:

.. code-block:: yaml

   general_configuration:
     triggering__stage_s3_outputs: true
     triggering__stage_s3_outputs_min_size: 0

When enabled, CPM writes the product to a local temporary path first, then
uploads the staged product to S3. This can be faster than direct S3 writes for
Zarr products with many chunks or metadata files. Use
``triggering__stage_s3_outputs_min_size`` to skip staging below a logical
byte-size threshold. The default is ``0``.

For safer publication, enable the temporary-prefix upload mode:

.. code-block:: yaml

   general_configuration:
     triggering__stage_s3_outputs: true
     triggering__stage_s3_temporary_prefix: true

With this mode, CPM uploads the local staged product to a temporary S3 prefix,
then copies it to the final output prefix and removes the temporary prefix.
This avoids exposing a partially uploaded product during the initial
local-to-S3 upload. The final promotion is still S3 copy-based, not atomic.

For remote Dask schedulers, staged Zarr outputs switch to
``write_by_subdatatree`` when the estimated product size is greater than
``triggering__stage_s3_memory_fit_safety_ratio`` of available runner memory.
The default ratio is ``0.25``. Each DataTree node is computed back to runner
memory and written to the local staged Zarr path before upload.

Configure ``temporary__folder_local`` when the default local temporary
directory is not appropriate for staged output size.

Dask changes
------------

``DaskContext`` is now entered through the generic ``context_managers``
mechanism in triggering payloads.

Worker wait and connection options are CPM ``DaskContext`` parameters and
should be placed beside ``cluster_config``:

.. code-block:: yaml

   context_managers:
     - module: eopf.dask_utils.dask_context_manager
       context_manager: DaskContext
       parameters:
         cluster_type: local
         cluster_config:
           n_workers: 4
         wait_for_workers: true
         wait_timeout: 120
         wait_raises: true
         connect_timeout: 60

The automatic worker garbage-collection plugin remains enabled by default, but
can now be disabled:

.. code-block:: yaml

   context_managers:
     - module: eopf.dask_utils.dask_context_manager
       context_manager: DaskContext
       parameters:
         auto_gc: false

Failure monitoring is scoped more tightly to CPM work. CPM compute helpers
annotate Dask tasks with a per-monitor token so failure reporting does not
collect unrelated tasks submitted by other users or other CPM instances sharing
the same distributed cluster.

Secrets and storage options
---------------------------

Secret resolution moved out of ``EOConfiguration`` into the new
``SecretsManager`` and provider model.

The new public path for programmatic secret handling is:

.. code-block:: python

   from eopf.config.secrets_manager import SecretsManager

S3 storage option resolution now uses ``SecretsManager``. Existing payload
``secret`` sections remain the user-facing way to provide secret files, but
custom code that called ``EOConfiguration.resolve_secret`` should migrate to
``SecretsManager.resolve_secret_name``.

``AnyPath`` now has a clearer distinction between:

- ``url``: user-facing URL, including the protocol when one exists;
- ``fs_path``: path passed to the active fsspec filesystem.

For S3, ``fs_path`` is normalized to ``bucket/key`` while ``url`` remains
``s3://bucket/key``.

Store and writer changes
------------------------

Built-in readers and writers are now registered lazily. This reduces import
cost, but code depending on import-time registry side effects should use the
public dispatchers or explicit registry helpers.

Reader and writer implementations that expose named options after
``filename_or_obj`` should make those options keyword-only. Update positional
calls such as:

.. code-block:: python

   writer.write(dtree, path, 2)

to:

.. code-block:: python

   writer.write(dtree, path, zarr_format=2)

The Zarr writer adds ``write_by_subdatatree``. This writes one DataTree node at
a time. Each node dataset is computed before being written to the target Zarr
group, which is useful when the whole product should not be materialized at
once on the runner.

The CPM Zarr reader no longer explicitly sets xarray CF decoding options such
as ``decode_cf``, ``mask_and_scale``, ``decode_coords`` or ``decode_times``.
Those now follow xarray defaults unless provided by the caller.

Pass decoding options explicitly when your processor depends on a specific
policy:

.. code-block:: python

   product = open_datatree(
       path,
       engine="cpm_zarr",
       decode_cf=False,
       mask_and_scale=False,
   )

Logging changes
---------------

Logging is more standard Python logging oriented. Code that previously relied
on ``EOLogging`` as a root import should use ``logging.getLogger(...)`` or the
documented logging setup helpers.

Triggering payloads can choose between default logging files, custom logging
files, and basic logging. Do not combine incompatible logging setup modes in
the same payload.

Validation, product model, and quality control
----------------------------------------------

The product model and validation internals were reorganized. Product and
container model helpers now live in dedicated modules. Existing public product
validation usage should continue to work, but code importing internal model or
validation classes may need to update imports.

Quality-control files and validation behavior should be checked against the
updated validation and quality-control migration guides when moving processor
test data from ``3.0.0rc3`` to ``3.0.0rc4``.

Installed example payload
-------------------------

The installed triggering example payload now documents:

- ``context_managers`` for Dask;
- workflow callbacks;
- staged S3 output options;
- temporary-prefix S3 upload mode;
- ``auto_gc`` in Dask context parameters.

Use it as the reference payload shape for new ``3.0.0rc4`` workflows.
