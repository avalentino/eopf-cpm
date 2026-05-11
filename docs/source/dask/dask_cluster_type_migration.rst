.. _dask_cluster_type_migration:

###########################
Dask Cluster Type Migration
###########################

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

Removed style:

.. code-block:: yaml

    dask_context:
      cluster_type: slurm
      cluster_config:
        queue: normal
        cores: 4
        memory: 16GB

Replacement when connecting to an existing scheduler:

.. code-block:: yaml

    dask_context:
      cluster_type: address
      client_config:
        address: tcp://scheduler-host:8786

Replacement when using Dask Gateway:

.. code-block:: yaml

    dask_context:
      cluster_type: gateway
      cluster_config:
        address: https://gateway.example/services/dask-gateway
        n_workers: 4
      client_config: {}

Replacement when distributed execution is not needed:

.. code-block:: yaml

    dask_config:
      scheduler: threads


Impact on validation
====================

Old payloads or configuration values using removed cluster types will
now fail during cluster type parsing. Update them to ``local``,
``gateway`` or ``address`` before running CPM. If no distributed client
is needed, remove ``dask_context`` and use top-level ``dask_config`` or
standard Dask configuration instead.
