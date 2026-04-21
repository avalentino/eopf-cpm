.. _dask_cluster_type_migration:

###########################
Dask Cluster Type Migration
###########################

``DaskContext`` now supports only the cluster types that match the CPM
runtime model:

- ``local``
- ``gateway``
- ``address``
- ``disabled``

The following cluster types were removed from the CPM Dask context API:

- ``ssh``
- ``kubernetes``
- ``pbs``
- ``sge``
- ``lsf``
- ``slurm``
- ``yarn``
- ``custom``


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

If the run should stay outside distributed execution entirely or use the dask internal scheduler, switch to
``disabled`` and set the dask_config accordingly.


Python migration examples
=========================

Removed direct provisioning style:

.. code-block:: python

    from eopf.dask_utils import ClusterType, DaskContext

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

    from eopf.dask_utils import ClusterType, DaskContext

    with DaskContext(
        cluster_type=ClusterType.ADDRESS,
        client_config={"address": "tcp://scheduler-host:8786"},
    ) as ctx:
        ...

Recommended replacement when the platform uses Dask Gateway:

.. code-block:: python

    from eopf.dask_utils import ClusterType, DaskContext

    with DaskContext(
        cluster_type=ClusterType.GATEWAY,
        cluster_config={
            "address": "https://gateway.example/services/dask-gateway",
            "n_workers": 4,
        },
        client_config={},
    ) as ctx:
        ...

Recommended replacement when distributed execution must be disabled, but still want to set dask_config:

.. code-block:: python

    from eopf.dask_utils import ClusterType, DaskContext

    with DaskContext(
        cluster_type=ClusterType.DISABLED,
    ) as ctx:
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

Replacement when distributed execution must be disabled:

.. code-block:: yaml

    dask_context:
      cluster_type: disabled


Impact on validation
====================

Old payloads or configuration values using removed cluster types will
now fail during cluster type parsing. Update them to ``local``,
``gateway``, ``address`` or ``disabled`` before running CPM.
