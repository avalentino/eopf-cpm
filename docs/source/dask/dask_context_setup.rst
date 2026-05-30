.. _dask_context_setup:

##################
Dask Context Setup
##################

This page documents the CPM Dask context structure. It focuses on the
meaning of the fields and on how CPM maps them to Dask.
``DaskContext`` manages a ``dask.distributed`` client/cluster lifecycle.
It requires the optional ``parallel`` dependencies.
For plain Dask configuration without distributed, use the standard Dask
configuration mechanisms or the top-level triggering payload
``dask_config`` section.


Upstream references
===================

For the full list of valid forwarded parameters, use the official Dask
and Dask Gateway references:

- :py:class:`~distributed.Client`:
  https://distributed.dask.org/en/stable/api.html#distributed.Client
- :py:class:`~distributed.LocalCluster`:
  https://distributed.dask.org/en/stable/api.html#distributed.LocalCluster
- Dask Gateway client API:
  https://gateway.dask.org/api-client.html
- Dask Gateway authentication:
  https://gateway.dask.org/authentication.html


Configuration structure
=======================

The Dask context is split into the following parts:

- ``cluster_type``: selects which cluster backend CPM should use
- ``cluster_config``: mostly passed to the cluster constructor
- ``client_config``: mostly passed to :py:class:`~distributed.Client`
- ``performance_report_file``: CPM convenience to activate a Dask
  performance report
- ``memory_sampler_file``: CPM convenience to export distributed memory
  samples to a CSV file
- ``memory_sampler_config``: parameters forwarded to
  ``distributed.diagnostics.memory_sampler.MemorySampler.sample(...)``.
  For multiple measures you can set ``measures`` and CPM will write one
  CSV file per measure with the pattern "{self._memory_sampler_file.stem}_{measure}{self._memory_sampler_file.suffix}".
  If not provided default Dask sampler will be used.
- ``forward_worker_logger``: CPM convenience to call
  ``Client.forward_logging(...)`` for this logger after the Dask client
  starts
- ``forward_worker_logger_level``: logging level passed to
  ``Client.forward_logging(...)``
- ``wait_for_workers``: CPM wait policy after client creation
- ``wait_timeout``: timeout used when waiting for workers
- ``wait_raises``: whether a worker wait timeout raises
- ``connect_timeout``: timeout used when creating or connecting to a
  Dask Gateway cluster

As a rule of thumb:

- put scheduler or cluster creation parameters in ``cluster_config``
- put client connection parameters in ``client_config``
- put CPM ``DaskContext`` behavior parameters such as
  ``wait_for_workers``, ``wait_timeout``, ``wait_raises``,
  ``connect_timeout``, ``performance_report_file``,
  ``memory_sampler_file`` and ``forward_worker_logger`` directly in the
  Dask context parameters
- put Dask configuration keys in the top-level triggering payload
  ``dask_config``, or in Dask's normal ``dask.yaml`` / ``DASK_*``
  environment variables


CPM-specific parameters
=======================

The following parameters are interpreted directly by ``eopf-cpm``.

Top level of the Dask context:

- ``cluster_type``: cluster backend to use
- ``performance_report_file``: output path for a Dask performance report
- ``memory_sampler_file``: output path for sampled cluster memory CSV
- ``forward_worker_logger``: logger name to forward from distributed
  workers to the local process
- ``forward_worker_logger_level``: logging level used when forwarding
  worker logs
- ``wait_for_workers``: wait for the minimum workers to be available
  before resuming. The minimum is computed from the actual cluster
  setup:

  - local cluster: the final ``cluster_config.n_workers`` value after
    CPM has possibly recomputed it from ``memory_limit``, available
    memory, CPU count, and any explicit ``n_workers`` cap
  - gateway cluster with ``n_workers`` as an integer: that integer
  - gateway cluster with ``n_workers`` as a scaling dictionary: the
    ``minimum`` field

  If that computed minimum is ``0``, the wait step is skipped.
- ``wait_timeout``: timeout used when waiting for workers
- ``wait_raises``: raise an exception if the timeout is reached before
  enough workers are ready

These wait options are not ``cluster_config`` entries. ``cluster_config``
is forwarded to Dask cluster constructors, so CPM-only options must be
declared alongside ``cluster_config`` and ``client_config``.


Supported cluster types
=======================

The CPM Dask layer supports the cluster types exposed by
:py:class:`~eopf.dask_utils.dask_cluster_type.ClusterType`.
The most common ones are:

- ``local``: start a local distributed cluster
- ``gateway``: create or reuse a Dask Gateway cluster
- ``address``: connect a client to an existing scheduler address

These are now the only supported CPM Dask context backends. CPM no
longer provisions jobqueue, Kubernetes, SSH, Yarn, or custom cluster
classes directly from ``DaskContext``.

``DaskContext`` no longer has a disabled/config-only mode. If the
processing run only needs to override Dask configuration, use the
top-level triggering payload ``dask_config`` section, a Dask
``dask.yaml`` file, or ``DASK_*`` environment variables.


Specific local cluster handling
===============================

In a local cluster configuration, Dask does not automatically validate
whether the requested number of workers and the requested memory per
worker are coherent with the available machine resources.

``eopf-cpm`` adds a helper behavior to compute a more realistic number
of workers when ``memory_limit`` is provided.

To activate it:

- set ``cluster_config.memory_limit`` to the requested memory per worker
- optionally set ``cluster_config.n_workers``

The final number of workers is the minimum of:

- the CPU count
- the number of workers allowed by the available memory
- the explicit ``n_workers`` value, if provided

.. warning::

    As per Dask documentation, ``memory_limit`` is per worker, not per
    thread. If you set ``threads_per_worker=4`` and
    ``memory_limit=4GiB``, each thread shares that worker memory budget.


Specific gateway handling
=========================

When connecting to a Dask Gateway, ``cluster_config`` is handled
differently.

Common gateway keys are:

- ``auth``: authentication parameters used by Dask Gateway. Use ``type`` for
  the Dask Gateway authentication type, for example ``jupyterhub``; remaining
  keys are forwarded as authentication keyword arguments.
- ``n_workers``: number of workers, or a scaling dictionary
- ``address``: gateway URL
- ``reuse_cluster``: reuse an existing cluster if possible

The remaining gateway keys are forwarded to the Dask Gateway cluster
creation logic. Their exact meaning depends on the Gateway deployment
and its configured cluster options.

Use the explicit ``wait_timeout`` DaskContext option to control the
timeout for waiting for workers after client creation. Use the explicit
``connect_timeout`` DaskContext option to control the timeout for
creating or connecting to a Dask Gateway cluster.

JupyterHub-backed deployments commonly provide the gateway address and
authentication information through environment variables such as
``DASK_GATEWAY__ADDRESS``, ``JUPYTERHUB_API_TOKEN`` or ``JUPYTER_TOKEN``. Dask
Gateway can usually discover these values itself. If the environment is already
configured, omit ``address`` and ``auth`` from ``cluster_config``:

.. code-block:: yaml

   cluster_type: gateway
   cluster_config:
     n_workers: 4

Reference the environment variables explicitly only when you need to override
the discovered values or when discovery is not available:

.. code-block:: yaml

   cluster_type: gateway
   cluster_config:
     address: $DASK_GATEWAY__ADDRESS
     auth:
       type: jupyterhub
       api_token: $JUPYTERHUB_API_TOKEN
     n_workers: 4


Parameter mapping cheatsheet
============================

Use this table when you need to decide where to put a parameter:

- ``cluster_type``:
  CPM selection of the backend
- ``performance_report_file``:
  CPM helper to use the performance report from dask distributed
- ``memory_sampler_file``:
  CPM helper
- ``memory_sampler_config``:
  forwarded to ``MemorySampler.sample(...)`` when memory sampling is
  enabled
- ``forward_worker_logger``:
  CPM helper to use ``Client.forward_logging(...)`` on workers
- ``forward_worker_logger_level``:
  CPM helper to set the forwarding level used by
  ``Client.forward_logging(...)``
- ``dask_config``:
  top-level triggering payload section forwarded to
  ``dask.config.set(...)`` before creating any distributed cluster/client
- ``cluster_config``:
  mostly forwarded to the selected cluster constructor
- ``client_config``:
  mostly forwarded to :py:class:`~distributed.Client`

Typical examples:

- ``n_workers`` on a local cluster: ``cluster_config``
- ``threads_per_worker``: ``cluster_config``
- ``memory_limit``: ``cluster_config``
- ``timeout`` for :py:class:`~distributed.Client`: ``client_config``
- ``wait_for_workers`` / ``wait_timeout`` / ``wait_raises``:
  top-level ``DaskContext`` parameters
- ``connect_timeout`` for Dask Gateway creation/connection:
  top-level ``DaskContext`` parameter
- distributed config keys such as local directories:
  top-level ``dask_config``


Memory sampler output
=====================

Set ``memory_sampler_file`` to ask CPM to export sampled distributed
memory usage to CSV when the context exits.

Use ``memory_sampler_config`` to tune the underlying
``MemorySampler.sample(...)`` call. Typical keys are:

- ``interval``: sampling interval in seconds
- ``measure``: one Dask memory measure such as ``process`` or
  ``managed``
- ``measures``: list of Dask memory measures to export

When ``measures`` is used, CPM starts one sampler per requested measure
and writes one CSV file per measure. The requested
``memory_sampler_file`` is used as the base name and CPM appends the
measure label before the suffix : "{self._memory_sampler_file.stem}_{measure_name}{self._memory_sampler_file.suffix}".


Additional functionality
========================

Some additional functionality can be activated using EOConfiguration
parameters:

- ``dask__export_graphs``: export variable graphs to this folder before
  writing to disk. The filename is
  ``<dask__export_graphs>/product.name__var.path.svg``.
