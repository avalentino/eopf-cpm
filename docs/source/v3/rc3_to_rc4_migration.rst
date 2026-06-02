CPM 3.0.0rc3 to 3.0.0rc4 migration guide
============================================================================

Overview
--------

This guide lists the user-visible changes between ``3.0.0rc3`` and the
current V3 development head, planned as ``3.0.0rc4``.

Most changes are in triggering, observability, secrets and path handling.
Existing CPM V3 processors should usually need only payload updates and small
changes in embedded runner code.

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

``EORunner`` exposes an execution report
----------------------------------------

Embedded Python callers can inspect the latest execution report after
``run`` or ``run_from_file``:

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

Example output:

.. code-block:: text

   Workflow execution report
     workflow_id: demo-run
     status: completed
     dry_run: False
     overall: 18.42s
     input_opening: 2.31s
     processing_units: 12.84s
     output_writing: 1.08s
     output_flush: 0.42s
     errors: 0
     inputs: INPUT_L1
     adfs: DEM
     declared_outputs: OUTPUT_L2
     units:
       - Calibration.1: processing=8.76s, output_writing=0.64s, outputs=slcs
       - ReferenceDEM.2: processing=4.08s, output_writing=0.44s, outputs=DEM
     written_products:
       - OUTPUT_L2: s3://bucket/output/product.zarr (unit=ReferenceDEM.2, output=DEM, engine=zarr, write=1.50s)

Secrets are handled outside ``EOConfiguration``
-----------------------------------------------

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

See :doc:`secrets_migration` for the full migration.

``EOLogging`` was replaced by standard Python logging
----------------------------------------------------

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
