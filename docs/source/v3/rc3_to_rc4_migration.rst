CPM 3.0.0rc3 to 3.0.0rc4 migration guide
============================================================================

Overview
--------

This guide lists the user-visible changes between ``3.0.0rc3`` and the current
V3 development head, planned as ``3.0.0rc4``. It focuses on behavior,
configuration, and API changes. It is not a full changelog.

Most changes are in triggering, observability, secrets, path handling, and store
I/O. Existing CPM V3 processors should usually need only payload updates and
small changes in embedded runner code.

Triggering iterable output consumption
--------------------------------------

Iterable workflow outputs are no longer always consumed exhaustively in the
first matched output before moving to the next one. The
``triggering__output_generator_consumption`` configuration controls how several
active output generators are consumed:

- ``round_robin``: randomly select the next active output generator. This is
  the default.
- ``output_order``: consume one item per active output generator in output
  declaration order.
- ``exhaustive``: consume one output generator fully before moving to the next.

Use ``exhaustive`` if you need the previous behavior.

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

Triggering regex inputs now use real regular expressions
--------------------------------------------------------

``io.input_products[*].type: regex`` now applies a Python regular expression.
It is no longer interpreted as a shell glob.

Before ``rc4``, payloads often used glob-like patterns:

.. code-block:: yaml

   io:
     input_products:
       - id: INPUT_L1
         path: /data/products
         type: regex
         regex: "S2*_MSIL2A*.SAFE"
         multiplicity: exactly_one

In ``rc4``, use regular expression syntax:

.. code-block:: yaml

   io:
     input_products:
       - id: INPUT_L1
         path: /data/products
         type: regex
         regex: "S2.*_MSIL2A.*\\.SAFE"
         multiplicity: exactly_one

Migration rules:

- Replace ``*`` with ``.*`` when it means "any characters".
- Escape literal dots as ``\\.`` when needed.
- Use alternatives with ``(...)|(...)`` or ``(a|b|c)``.
- Use ``.*/pattern`` when products may be below nested folders.

Example with explicit product alternatives:

.. code-block:: yaml

   regex: "S01SIWSLC_(20260327T174632_0026_C132_TF72|20260408T174632_0026_C132_TFC6|20260420T055953_0026_D110_TD47)"

Regex inputs include matching directories. This is important for product
folders such as ``.SAFE`` and ``.zarr``.

Workflow unit names may contain dots
------------------------------------

Workflow dependencies now resolve unit references by matching known unit
identifiers, not by splitting at the first dot. Unit names such as
``Calibration.1`` therefore work correctly.

This payload is valid:

.. code-block:: yaml

   workflow:
     - name: Calibration.1
       processing_unit: Calibration
       outputs:
         slcs: slcs

     - name: ReferenceDEM.2
       processing_unit: ReferenceDEM
       inputs:
         slcs: Calibration.1.slcs

No payload migration is required if you were already using dotted unit names as
``step.output`` references. Payloads that worked around this by renaming units
to ``Calibration_1`` can keep doing so; the workaround is no longer required.

``type: filename`` is now ``type: file``
----------------------------------------

Triggering input and output product declarations use ``type: file`` for a
single product. Older payloads using ``type: filename`` should be updated.

Before:

.. code-block:: yaml

   io:
     input_products:
       - id: INPUT_L1
         path: input.zarr
         type: filename
     output_products:
       - id: OUTPUT_L2
         path: output.zarr
         type: filename

After:

.. code-block:: yaml

   io:
     input_products:
       - id: INPUT_L1
         path: input.zarr
         type: file
     output_products:
       - id: OUTPUT_L2
         path: output.zarr
         type: file

Omitting ``type`` still defaults to ``file``.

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

Workflow units now support:

- ``active`` as either a boolean or a safe boolean expression;
- ``allowed_to_fail`` for optional units that may fail without failing the
  workflow;
- ``workflow_callbacks`` for external callbacks around workflow events.

Downstream active units cannot use mandatory outputs from an
``allowed_to_fail`` unit. Optional downstream inputs are accepted with a
warning.

``EORunner`` exposes an execution report
----------------------------------------

Embedded Python callers can inspect the latest execution report after ``run``
or ``run_from_file``:

.. code-block:: python

   from eopf.triggering import EORunner

   runner = EORunner()
   runner.run_from_file("payload.yaml")

   report = runner.get_report()
   print(report.status)
   print(report.overall_seconds)
   print(report.written_product_paths())

The report contains:

- overall workflow duration
- input opening time
- per-processing-unit timings
- output writing and flush timings
- declared input, ADF and output ids
- written product paths
- failure status and exception information when available

``get_report()`` returns only the latest run. The report is reset at the
beginning of each ``run`` call, including runs that fail before the workflow is
created.

For logging or notebooks:

.. code-block:: python

   print(report.format())

Triggering S3 output staging
----------------------------

``3.0.0rc4`` adds optional local staging for workflow outputs targeting
``s3://``:

.. warning::

   S3 output staging and temporary-prefix promotion are experimental. Their
   behavior, configuration, and failure recovery may still change.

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

For remote Dask schedulers, staged Zarr outputs switch to the experimental
sub-DataTree writer when the estimated product size is greater than
``triggering__stage_s3_memory_fit_safety_ratio`` of available runner memory.
The default ratio is ``0.25``. The sub-DataTree writer is experimental and is
intended for local filesystem Zarr targets only. It does not support
``compute=False``. Direct ``s3://`` sub-DataTree writes are rejected. Each
DataTree node is computed back to runner memory and written to the local staged
Zarr path before upload.

Configure ``temporary__folder_local`` when the default local temporary
directory is not appropriate for staged output size.

For large Zarr workflow outputs on S3, use staging with the normal output
engine declaration:

.. code-block:: yaml

   general_configuration:
     triggering__stage_s3_outputs: true
     triggering__stage_s3_memory_fit_safety_ratio: 0.25
     triggering__stage_s3_temporary_prefix: true

   io:
     output_products:
       - id: OUTPUT_L2
         path: s3://bucket/products/output.zarr
         type: file
         engine: cpm_zarr
         writer_params:
           mode: "w"
           compute: true

Do not declare ``engine: cpm_zarr_subdatatree`` or
``engine: fast_zarr_subdatatree`` with a direct ``s3://`` path. Those writers
are intended for local filesystem targets; triggering uses them internally for
the local staged product when staging decides node-by-node writing is needed.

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

.. warning::

   In rc3, ``wait_for_workers``, ``wait_timeout``, ``wait_raises`` and
   ``connect_timeout`` could also be nested *inside* ``cluster_config:``.
   They were popped from the dict before forwarding the remaining keys to
   the cluster factory.

   Starting with rc4 they are explicit ``DaskContext`` keyword arguments
   and there is no compatibility shim. Leaving them inside ``cluster_config``
   now forwards them as-is to :class:`dask.distributed.LocalCluster` or
   :meth:`dask_gateway.Gateway.new_cluster`, which will raise
   ``TypeError: unexpected keyword argument``. Move them up one level as
   shown above.

The automatic worker garbage-collection plugin remains enabled by default, but
can now be disabled:

.. code-block:: yaml

   context_managers:
     - module: eopf.dask_utils.dask_context_manager
       context_manager: DaskContext
       parameters:
         auto_gc: false

Setting ``auto_gc: false`` prevents this context from registering the plugin.
It does not disable the plugin if another job has already enabled it on the
same shared cluster.

Failure monitoring is scoped more tightly to CPM work. CPM compute helpers
annotate Dask tasks with a per-monitor token so failure reporting does not
collect unrelated tasks submitted by other users or other CPM instances sharing
the same distributed cluster.

Secrets and storage options
---------------------------

Secrets are no longer regular ``EOConfiguration`` values. Use
``SecretsManager`` providers for credentials and keep ``EOConfiguration`` for
non-secret runtime configuration.

Before:

.. code-block:: python

   from eopf.config import EOConfiguration

   EOConfiguration().load_file("secrets.yaml")
   key = EOConfiguration().my_s3_key

After:

.. code-block:: python

   from eopf.config.secrets_manager import SecretsManager
   from eopf.config.secret_providers.file_secret_store import FileSecretStore

   SecretsManager().add_provider(FileSecretStore("secrets.yaml"))
   credentials = SecretsManager().secrets("common")

Triggering payload ``secret`` sections continue to load secret files for the
run. Direct Python integrations should register providers explicitly.

S3 storage option resolution now uses ``SecretsManager``. Existing payload
``secret`` sections remain the user-facing way to provide secret files, but
custom code that called ``EOConfiguration.resolve_secret`` should migrate to
``SecretsManager.resolve_secret_name``.

**New in rc4: auto-loading a default secret file**

Instead of registering a provider in code, you can now set ``secrets__file``
in any EOPF configuration file and the provider will be loaded automatically
the first time a secret is requested:

.. code-block:: toml

   # eopf.toml or any registered configuration file
   [secrets]
   file = "/etc/eopf/secrets.yaml"

Or via environment variable (``EOPF_`` prefix maps to ``EOConfiguration``
after stripping the prefix and lowercasing):

.. code-block:: bash

   export EOPF_SECRETS__FILE=/etc/eopf/secrets.yaml

This is a drop-in replacement for the manual ``add_provider`` call. It is
particularly useful for deployments where the secret file path comes from a
configuration file or environment variable rather than code.

See :doc:`secrets_migration` for the full migration.

Path handling changes
---------------------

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

The CPM and fast Zarr writers have experimental sub-DataTree variants
(``cpm_zarr_subdatatree`` and ``fast_zarr_subdatatree``). They write one
DataTree node at a time, which is useful when the whole product should not be
materialized at once on the runner. Treat them as local-filesystem-only; S3
staging uses them only for the local temporary product before uploading the
completed Zarr directory. They do not support ``compute=False``.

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

Runtime code should no longer use the old ``EOLogging`` singleton. Use the
standard :mod:`logging` package directly and configure logging explicitly with
the helpers from :mod:`eopf.logging`.

Before:

.. code-block:: python

   from eopf.logging import EOLogging

   logger = EOLogging().get_logger("my.processor")
   logger.info("Starting processor")

After:

.. code-block:: python

   import logging

   logger = logging.getLogger("my.processor")
   logger.info("Starting processor")

If your application configures logging itself, keep doing so with normal
Python logging configuration. If you want CPM helper functions:

.. code-block:: python

   from eopf.logging import (
       configure_logging_from_default,
       configure_logging_from_file,
       reset_logging,
       setup_basic_logging,
       set_dask_log_level,
   )

   setup_basic_logging(level="INFO")
   configure_logging_from_file("logging.yaml")
   set_dask_log_level("WARNING")

Important behavior changes:

- ``EOConfiguration().logging__level`` is no longer enforced globally.
- ``general_configuration.logging.level`` in triggering payloads is only used
  when ``triggering__use_basic_logging`` is true.
- JSON/YAML logging configuration files keep their own logger and handler
  levels; ``logging__level`` does not override them.
- ``EOConfiguration().logging__dask_level`` is only applied automatically by
  triggering. Non-triggering code must call ``set_dask_log_level`` explicitly.
- ``EORunner(clean=True)`` resets Python logging before loading a payload.
  Use ``EORunner(clean=False)`` only when embedding CPM in a process that owns
  logging setup.

For triggering payloads, choose exactly one logging mode:

.. code-block:: yaml

   # basic logging
   general_configuration:
     logging:
       level: INFO
     triggering__use_basic_logging: true

or:

.. code-block:: yaml

   # CPM default logging configuration
   general_configuration:
     triggering__load_default_logging: true

or:

.. code-block:: yaml

   # custom Python logging configuration files
   logging:
     - ./logging.yaml

Do not combine ``triggering__use_basic_logging`` with
``triggering__load_default_logging`` or with top-level ``logging`` files.

See :doc:`computing_migration` and :doc:`../logging` for the full logging
migration guidance.

Triggering lifecycle and cleanup are stricter
---------------------------------------------

Triggering now owns more of the workflow lifecycle:

- pending output writes are flushed before teardown callbacks
- pending writes are cancelled on keyboard interruption
- Dask clients and clusters are stopped during cleanup
- stale Dask clients are cleaned more reliably
- workflow teardown metadata and the execution report include failure details

Processors should avoid managing triggering-owned output write jobs directly.
Use workflow outputs, callbacks and the runner report instead.

OpenTelemetry workflow callbacks
--------------------------------

The triggering workflow can emit OpenTelemetry spans through workflow
callbacks. If your deployment already configures the OpenTelemetry SDK, keep
CPM from owning the process-global SDK configuration by setting:

.. code-block:: yaml

   general_configuration:
     triggering__opentelemetry_configure_sdk: false

Use this in environments started with ``opentelemetry-instrument`` or a
platform-managed tracing bootstrap.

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

Payload compatibility checklist
-------------------------------

When migrating a ``3.0.0rc3`` payload to ``rc4``:

- Replace glob-like regex inputs with Python regex syntax.
- Keep ``type: file`` for single products; do not reintroduce
  ``type: filename``.
- Keep Dask runtime setup under ``context_managers`` with ``DaskContext``.
- Keep secrets in secret files/providers, not in regular configuration files.
- If using dotted workflow unit names, remove any workaround that rewrote
  references as external output ids only to avoid dots.
- If using ``EORunner`` directly, use ``runner.get_report()`` instead of
  scraping logs for timings and written output paths.
