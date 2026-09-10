.. _dask_context_migration:

######################
Dask Context Migration
######################

This guide covers the breaking changes affecting ``DaskContext`` and how
to update existing CPM configurations.

Supported cluster types
=======================

``DaskContext`` now supports only the cluster types that match the CPM
runtime model:

- ``local``
- ``gateway``
- ``address``

The following cluster types were removed from the CPM Dask context API:

- ``ssh``
- ``kubernetes``
- ``pbs``
- ``sge``
- ``lsf``
- ``slurm``
- ``yarn``
- ``custom``
- ``disabled``


Why this changed
================

Those backends are cluster provisioning mechanisms, not normal
application-side connection modes.

In practice CPM users usually need one of these workflows:

- start a local cluster for development or small runs
- create or reuse a cluster through Dask Gateway
- connect to an already running scheduler

Keeping provisioning-specific backends in ``DaskContext`` made the API
look more generic than the real supported usage.


What to do instead
==================

If your platform already creates the cluster for you, switch to
``address``.

If your platform exposes Dask Gateway, switch to ``gateway``.

If you only need a local execution environment, switch to ``local``.

If the run should stay outside distributed execution entirely or use a
plain Dask scheduler, do not configure ``dask_context``. Put config-only
keys in the top-level triggering payload ``dask_config`` section, a
Dask ``dask.yaml`` file, or ``DASK_*`` environment variables.


Python migration examples
=========================

Removed direct provisioning style:

.. code-block:: python

    from eopf.dask_utils.dask_cluster_type import ClusterType
    from eopf.dask_utils.dask_context_manager import DaskContext

    with DaskContext(
        cluster_type=ClusterType.SLURM,
        cluster_config={
            "queue": "normal",
            "cores": 4,
            "memory": "16GB",
        },
    ) as ctx:
        ...

Recommended replacement when the scheduler already exists:

.. code-block:: python

    from eopf.dask_utils.dask_cluster_type import ClusterType
    from eopf.dask_utils.dask_context_manager import DaskContext

    with DaskContext(
        cluster_type=ClusterType.ADDRESS,
        client_config={"address": "tcp://scheduler-host:8786"},
    ) as ctx:
        ...

Recommended replacement when the platform uses Dask Gateway:

.. code-block:: python

    from eopf.dask_utils.dask_cluster_type import ClusterType
    from eopf.dask_utils.dask_context_manager import DaskContext

    with DaskContext(
        cluster_type=ClusterType.GATEWAY,
        cluster_config={
            "address": "https://gateway.example/services/dask-gateway",
            "n_workers": 4,
        },
        client_config={},
    ) as ctx:
        ...

Recommended replacement when distributed execution is not needed, but the run still needs Dask config:

.. code-block:: python

    import dask.config

    with dask.config.set({"scheduler": "threads"}):
        ...


Triggering payload migration
============================

.. warning::

    The top-level ``dask_context`` payload section is **strongly deprecated**.
    It is accepted only for backward compatibility and emits a deprecation
    warning. Migrate existing payloads to ``context_managers`` and use that
    syntax for all new distributed execution configurations. The Python
    ``DaskContext`` API itself is not deprecated.

See :ref:`triggering_dask_context_migration` for the full parameter migration.

Old style (deprecated section and removed cluster type):

.. code-block:: yaml

    dask_context:
      cluster_type: slurm
      cluster_config:
        queue: normal
        cores: 4
        memory: 16GB

Replacement when connecting to an existing scheduler:

.. code-block:: yaml

    context_managers:
      - module: eopf.dask_utils.dask_context_manager
        context_manager: DaskContext
        parameters:
          cluster_type: address
          client_config:
            address: tcp://scheduler-host:8786

Replacement when using Dask Gateway:

.. code-block:: yaml

    context_managers:
      - module: eopf.dask_utils.dask_context_manager
        context_manager: DaskContext
        parameters:
          cluster_type: gateway
          cluster_config:
            address: https://gateway.example/services/dask-gateway
            n_workers: 4
          client_config: {}

When distributed execution is not needed, keep configuration-only settings in
the supported top-level ``dask_config`` section. No ``DaskContext`` entry in
``context_managers`` is needed:

.. code-block:: yaml

    dask_config:
      scheduler: threads


Impact on validation
====================

Old payloads or configuration values using removed cluster types will
now fail during cluster type parsing. Update them to ``local``,
``gateway`` or ``address`` before running CPM, and declare the triggering
``DaskContext`` under ``context_managers`` as shown above. If no distributed client
is needed, remove ``dask_context`` and use top-level ``dask_config`` or
standard Dask configuration instead.


Worker wait and connection options moved out of ``cluster_config``
=================================================================

``wait_for_workers``, ``wait_timeout``, ``wait_raises`` and
``connect_timeout`` are now explicit ``DaskContext`` keyword arguments. In
previous releases they were tolerated inside ``cluster_config`` and popped
before forwarding the remaining keys to the cluster constructor. There is no
compatibility shim: payloads that still nest them inside ``cluster_config``
now forward them as-is to :class:`dask.distributed.LocalCluster` or
:meth:`dask_gateway.Gateway.new_cluster`, which raise
``TypeError: unexpected keyword argument``.

Before:

.. code-block:: yaml

    dask_context:
      cluster_type: local
      cluster_config:
        n_workers: 4
        wait_for_workers: true
        wait_timeout: 120
        wait_raises: true
        connect_timeout: 60

After (Python API):

.. code-block:: python

    with DaskContext(
        cluster_type=ClusterType.LOCAL,
        cluster_config={"n_workers": 4},
        wait_for_workers=True,
        wait_timeout=120,
        wait_raises=True,
        connect_timeout=60,
    ) as ctx:
        ...

After (triggering payload, through ``context_managers``):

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
