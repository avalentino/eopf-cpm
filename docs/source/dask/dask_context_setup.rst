.. _dask_context_setup:

##################
Dask Context Setup
##################

This page documents the CPM Dask context structure. It focuses on the
meaning of the fields and on how CPM maps them to Dask.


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
- ``dask_config``: passed to ``dask.config.set(...)`` before the cluster
  and client are created
- ``performance_report_file``: CPM convenience to activate a Dask
  performance report

As a rule of thumb:

- put scheduler or cluster creation parameters in ``cluster_config``
- put client connection parameters in ``client_config``
- put Dask configuration keys in ``dask_config``


CPM-specific parameters
=======================

The following parameters are interpreted directly by ``eopf-cpm``.

Top level of the Dask context:

- ``cluster_type``: cluster backend to use
- ``dask_config``: applied with ``dask.config.set(...)``
- ``performance_report_file``: output path for a Dask performance report

Additional CPM keys in ``cluster_config``:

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

- ``auth``: authentication parameters used by Dask Gateway
- ``n_workers``: number of workers, or a scaling dictionary
- ``address``: gateway URL
- ``reuse_cluster``: reuse an existing cluster if possible
- ``connect_timeout``: timeout for creating or connecting to the cluster

The remaining gateway keys are forwarded to the Dask Gateway cluster
creation logic. Their exact meaning depends on the Gateway deployment
and its configured cluster options.


Parameter mapping cheatsheet
============================

Use this table when you need to decide where to put a parameter:

- ``cluster_type``:
  CPM selection of the backend
- ``performance_report_file``:
  CPM helper
- ``dask_config``:
  forwarded to ``dask.config.set(...)``
- ``cluster_config``:
  mostly forwarded to the selected cluster constructor
- ``client_config``:
  mostly forwarded to :py:class:`~distributed.Client`

Typical examples:

- ``n_workers`` on a local cluster: ``cluster_config``
- ``threads_per_worker``: ``cluster_config``
- ``memory_limit``: ``cluster_config``
- ``timeout`` for :py:class:`~distributed.Client`: ``client_config``
- distributed config keys such as local directories:
  ``dask_config``


Additional functionality
========================

Some additional functionality can be activated using EOConfiguration
parameters:

- ``dask__export_graphs``: export variable graphs to this folder before
  writing to disk. The filename is
  ``<dask__export_graphs>/product.name__var.path.svg``.
