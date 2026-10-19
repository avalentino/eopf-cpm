Triggering module migration guide
============================================================================

Overview
--------

CPM V3 has some changes regarding the triggering module.


What changed in the triggering payload
--------------------------------------

If you look at the example provided in eopf/triggering/example you can see that:

- No longer generic 'store_params' everywhere replace by context named 'reader_params'/'adf_params' ...
- No more store_type: replaced by engine, can be "cpm_zarr"/"cpm_safe" for reading and "cpm_zarr" for writing
- Input and output can now omit the engine as it will be deduced from the path, still needed for output folder type
- no more opening mode in output definition: you can pass the "mode" parameter directly in writer_params
- zarr is written eagerly, if you want it lazily you have to set compute=False in the writer_params
- report_path in eoqc is renamed report_folder
- S3 workflow outputs can optionally be staged locally before upload with
  ``triggering__stage_s3_outputs``. For safer publication, set
  ``triggering__stage_s3_temporary_prefix`` to upload the local staged product
  to a temporary S3 prefix before copying it to the final output prefix. The
  final promotion is S3 copy-based and is not atomic. S3 output staging is
  experimental and its behavior may still change.
  With a remote Dask scheduler, staged Zarr outputs switch to the experimental
  sub-DataTree writer when the estimated product size is greater than 25% of
  available runner memory. This writer is synchronous and does not support
  ``compute=False``. It is intended for local filesystem Zarr targets, and
  direct ``s3://`` targets are rejected. S3 staging uses it only for the local
  temporary product before uploading the completed Zarr directory.
  ``use_obstore`` is supported with S3 staging: it is not forwarded to the
  local staged write and selects obstore (default) or fsspec for the final
  upload to S3.
- The top-level ``dask_context`` section is **strongly deprecated** and
  accepted only for backward compatibility with a deprecation warning. Use the generic
  ``context_managers`` section and declare
  ``eopf.dask_utils.dask_context_manager.DaskContext`` there instead.
- ``type: filename`` in input and output product declarations is renamed to ``type: file``.
  Omitted ``type`` values also default to ``file``.
- Iterable workflow outputs are now consumed according to
  ``triggering__output_generator_consumption``. The default is
  ``round_robin``. Set ``output_order`` to consume one item per output in
  declaration order, or ``exhaustive`` to consume one output generator fully
  before the next.
- Workflow units can set ``processor_version`` as a safety check. When present,
  it must match the imported processing unit class ``PROCESSOR_VERSION`` exactly.
  Old payloads without this field keep the previous behavior.

  Before:

  .. code-block:: yaml

     io:
       output_products:
         - id: output
           path: output.zarr
           type: filename

  After:

  .. code-block:: yaml

     io:
       output_products:
         - id: output
           path: output.zarr
           type: file


.. _triggering_dask_context_migration:

Dask context migration
----------------------

.. warning::

   The top-level ``dask_context`` payload section is **strongly deprecated**.
   Migrate existing payloads to ``context_managers`` and use that syntax for
   all new distributed execution configurations. The Python ``DaskContext``
   API itself is not deprecated.

Runtime contexts are now declared in the ordered top-level
``context_managers`` list. This makes Dask just one context manager among
others that can be entered around the workflow run.

Old payloads using ``dask_context`` are still accepted in compatibility mode
and emit a deprecation warning. They are converted to a ``DaskContext`` item in
``context_managers``.

See :ref:`dask_context_migration` for supported cluster types and replacement
examples using an existing scheduler or Dask Gateway.

Before:

.. code-block:: yaml

   dask_context:
     cluster_type: local
     cluster_config:
       n_workers: 6
       threads_per_worker: 1
       wait_for_workers: true
       wait_timeout: 120
       wait_raises: true
       connect_timeout: 60
     client_config: {}
     performance_report_file: report.html
     task_stream_file: task-stream.html
     memory_sampler_file: memory.csv
     memory_sampler_config:
       interval: 0.5
       measures: [process, managed]
     forward_worker_logger: distributed.worker
     forward_worker_logger_level: 20

After:

.. code-block:: yaml

   context_managers:
     - module: eopf.dask_utils.dask_context_manager
       context_manager: DaskContext
       parameters:
         cluster_type: local
         cluster_config:
           n_workers: 6
           threads_per_worker: 1
         client_config: {}
         wait_for_workers: true
         wait_timeout: 120
         wait_raises: true
         connect_timeout: 60
         performance_report_file: report.html
         task_stream_file: task-stream.html
         memory_sampler_file: memory.csv
         memory_sampler_config:
           interval: 0.5
           measures: [process, managed]
         forward_worker_logger: distributed.worker
         forward_worker_logger_level: 20

The values that used to be directly under ``dask_context`` move
unchanged under the ``parameters`` mapping. The ``module`` and
``context_manager`` fields tell triggering what to import and instantiate.

The worker wait options and gateway connection timeout are no longer accepted
inside ``cluster_config``. Move ``wait_for_workers``, ``wait_timeout``,
``wait_raises`` and ``connect_timeout`` next to ``cluster_config`` and
``client_config`` under ``parameters``. They are CPM ``DaskContext`` options,
not Dask cluster constructor options. ``wait_timeout`` controls the worker
readiness wait after client creation; ``connect_timeout`` controls Dask Gateway
cluster creation or connection.

The top-level ``dask_config`` section is unchanged. It is still entered
before ``context_managers``, so Dask configuration values are visible
while ``DaskContext`` creates or connects to the distributed client.

Config-only Dask payloads should continue to use ``dask_config`` without
declaring a ``DaskContext`` item:

.. code-block:: yaml

   dask_config:
     scheduler: threads
     distributed.worker.local_directory: /tmp/eopf-worker


Generic context manager declarations
------------------------------------

Each item in ``context_managers`` has this shape:

.. code-block:: yaml

   context_managers:
     - module: package.module
       context_manager: ContextManagerClassOrFactory
       parameters:
         option: value
       active: true

Triggering imports ``package.module``, gets
``ContextManagerClassOrFactory``, calls it as
``ContextManagerClassOrFactory(**parameters)``, and enters the returned
context manager around the workflow. Items are entered in list order and
exited in reverse order. Set ``active: false`` to keep an item in the
payload while disabling it.

Internally
-----------

Path that should always be local or treated with pathlib.Path and no longer AnyPath.
This concerns the logging path, configuration or secrets.

All paths, parameters and storage_options are forwarded to eopf.open_datatree or eopf.write_datatree

``*_params`` sections now use ``secret_alias`` when they need to resolve
storage options from the secrets manager. The former ``s3_secret_alias`` key is
gone. S3-specific configuration validation is only applied when the target path
starts with ``s3://``.

As said in the store migration guide the lifecycle of the delayed writing is now handled in triggering and no longer in the
stores
