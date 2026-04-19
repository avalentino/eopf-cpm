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

Example:

.. code-block:: python

    import eopf
    from eopf.dask_utils.dask_context_utils import init_from_eo_configuration

    eopf.EOConfiguration()["dask__export_graphs"] = "./graphs/"

    eopf.EOConfiguration().load_dict(
        {
            "dask_context": {
                "cluster_type": "local",
                "performance_report_file": "./report.html",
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

If no Dask parameters have been specified in EOConfiguration,
``init_from_eo_configuration()`` falls back to the default behavior of
:py:class:`~eopf.dask_utils.dask_context_manager.DaskContext`.


Instantiate DaskContext directly
================================

Use this approach when writing Python code directly and you want full
control without going through EOConfiguration.

Local cluster example:

.. code-block:: python

    import eopf.dask_utils
    from eopf.dask_utils import DaskContext

    with DaskContext(
        cluster_type=eopf.dask_utils.ClusterType.LOCAL,
        cluster_config={
            "n_workers": 5,
            "memory_limit": "2GiB",
        },
        client_config={},
        performance_report_file="./report.html",
    ) as ctx:
        print(ctx.client.dashboard_link)

Gateway example:

.. code-block:: python

    import eopf.dask_utils
    from eopf.dask_utils import DaskContext

    with DaskContext(
        cluster_type=eopf.dask_utils.ClusterType.GATEWAY,
        cluster_config={
            "address": "<gateway-url>",
            "auth": {
                "auth": "jupyterhub",
                "api_token": "<token>",
            },
            "n_workers": 5,
        },
        client_config={},
    ) as ctx:
        print(ctx.client.dashboard_link)

Address example:

.. code-block:: python

    import eopf.dask_utils
    from eopf.dask_utils import DaskContext

    with DaskContext(
        cluster_type=eopf.dask_utils.ClusterType.ADDRESS,
        client_config={
            "address": "tcp://scheduler-host:8786",
        },
    ) as ctx:
        print(ctx.client.dashboard_link)
