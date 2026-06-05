.. _dask_python_usage:

######################
Dask Usage from Python
######################

This page shows how to use the CPM Dask layer from Python. It does not
document the triggering payload format.


Two common entry points
=======================

There are two common ways to use the CPM Dask layer from Python:

1. build the Dask context from EOConfiguration
2. instantiate :py:class:`~eopf.dask_utils.dask_context_manager.DaskContext`
   directly


Instantiate a Dask context from EOConfiguration
===============================================

Use :py:meth:`~eopf.dask_utils.dask_context_utils.init_from_eo_configuration`
when your code already relies on EOConfiguration and you want to switch
contexts by changing configuration values.

The EOConfiguration keys are:

- ``dask_context__cluster_type``
- ``dask_context__addr`` for ``address`` clusters
- ``dask_context__cluster_config__*``
- ``dask_context__client_config__*``
- ``dask_context__performance_report_file``
- ``dask_context__memory_sampler_file``
- ``dask_context__memory_sampler_config__*``
- ``dask_context__forward_worker_logger``
- ``dask_context__forward_worker_logger_level``
- ``dask_context__wait_for_workers``
- ``dask_context__wait_timeout``
- ``dask_context__wait_raises``
- ``dask_context__connect_timeout``

Example:

.. code-block:: python

    import eopf
    from eopf.dask_utils.dask_context_utils import init_from_eo_configuration

    eopf.EOConfiguration().load_default_file()
    eopf.EOConfiguration()["dask__export_graphs"] = "./graphs/"

    eopf.EOConfiguration().load_dict(
        {
            "dask_context": {
                "cluster_type": "local",
                "performance_report_file": "./report.html",
                "memory_sampler_file": "./memory.csv",
                "memory_sampler_config": {
                    "interval": 0.5,
                    "measures": ["process", "managed"],
                },
                "forward_worker_logger": "distributed.worker",
                "forward_worker_logger_level": 20,
                "wait_for_workers": True,
                "wait_timeout": 120,
                "wait_raises": True,
                "connect_timeout": 60,
                "cluster_config": {
                    "n_workers": 5,
                    "memory_limit": "2GiB",
                },
                "client_config": {},
            }
        }
    )

    with init_from_eo_configuration() as ctx:
        print(ctx.cluster)
        print(ctx.client.dashboard_link)

``init_from_eo_configuration()`` expects ``dask_context__cluster_type`` to be
available in EOConfiguration. Load the default configuration or provide this
parameter explicitly before calling it.


Instantiate DaskContext directly
================================

Use this approach when writing Python code directly and you want full
control without going through EOConfiguration.

Local cluster example:

.. code-block:: python

    from eopf.dask_utils.dask_cluster_type import ClusterType
    from eopf.dask_utils.dask_context_manager import DaskContext

    with DaskContext(
        cluster_type=ClusterType.LOCAL,
        cluster_config={
            "n_workers": 5,
            "memory_limit": "2GiB",
        },
        client_config={},
        performance_report_file="./report.html",
        memory_sampler_file="./memory.csv",
        memory_sampler_config={
            "interval": 0.5,
            "measures": ["process", "managed"],
        },
        forward_worker_logger="distributed.worker",
        forward_worker_logger_level=20,
    ) as ctx:
        print(ctx.client.dashboard_link)

Gateway example:

.. code-block:: python

    from eopf.dask_utils.dask_cluster_type import ClusterType
    from eopf.dask_utils.dask_context_manager import DaskContext

    with DaskContext(
        cluster_type=ClusterType.GATEWAY,
        cluster_config={
            "address": "<gateway-url>",
            "auth": {
                "type": "jupyterhub",
                "api_token": "<token>",
            },
            "n_workers": 5,
        },
        client_config={},
    ) as ctx:
        print(ctx.client.dashboard_link)

Address example:

.. code-block:: python

    from eopf.dask_utils.dask_cluster_type import ClusterType
    from eopf.dask_utils.dask_context_manager import DaskContext

    with DaskContext(
        cluster_type=ClusterType.ADDRESS,
        client_config={
            "address": "tcp://scheduler-host:8786",
        },
    ) as ctx:
        print(ctx.client.dashboard_link)

Plain Dask config example without distributed:

.. code-block:: python

    import dask.config

    with dask.config.set({"scheduler": "threads"}):
        ...
