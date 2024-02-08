.. _dask:

##################################
 Dask
##################################

Why do you need Dask Capabilities
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

All underneath computations are done using dask as backend to allow multithread/multi-nodes computation.
Default dask behaviour is to provide a simple local cluster with only one worker in case you don't provide other
options.

How to configure the Dask Cluster
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

You can setup your own dask context folowing the dask documentation https://tutorial.dask.org/00_overview.html

Configuration of the dask cluster can also be done by using the utility functions provided in :py:class:`~eopf.daskconfig.dask_utils`
We provide a dask context manager to be able to use the `with` statement and have a proper load/stop of the dask cluster and client.


You can use different way to configure this dask cluster context:

    - Use init_from_configuration() in dask_utils it will instantiate a DaskContext by using the dask parameters available in EOConfiguration.
    - Manually instantiate an :py:class:`~eopf.daskconfig.dask_context_manager.DaskContext`


Using EOConfiguration
~~~~~~~~~~~~~~~~~~~~~

By using init_from_configuration() in dask_utils it will instantiate a DaskContext.
To do so it will search for those parameters in EOConfiguration ( see :ref:`configuration` ) :

    - dask_context__cluster_type : the cluster type, can be any of the enum :py:class:`~eopf.daskconfig.dask_cluster_type.ClusterType`. Only LOCAL and GATEWAY should be normaly used
      as others will instance a cluster (PBS/SLURM) on the local machine that might not be compatible.
    - dask_context__addr : only for STR clusters
    - dask_context__cluster_config__* : will recreate a cluster_config dictionary from the parameters starting with this prefix. For example : dask_context_cluster_config_memory_limit
    - dask_context__client_config__*: will recreate a client_config dictionary from the parameters starting with this prefix. For example : dask_context_client_config_timeout
    - dask_context__performance_report_file : Activate the performance report file and publish it to the file pointed by this parameter

.. code-block::python

    # example on how to instanciate a local cluster
    import eopf
    from eopf.daskconfig.dask_utils import init_from_eo_configuration
    eopf.EOConfiguration().load_dict({"dask_context" : {"performance_report_file" : "./report.html", "cluster_type": "local", "cluster_config" : {"n_workers" : 5, "memory_limit" : 0.1}}})
    with init_from_eo_configuration() as ctx:
        print(ctx.cluster)

    # connect to a dask gateway
    eopf.EOConfiguration().load_dict({"dask_context" : {"cluster_type": "gateway", "cluster_config" : {"auth" : {"auth" : "jupyterhub"} , "workers" : 5, "worker_memory" : 10.0}}})
    with init_from_eo_configuration() as ctx:
        print(ctx)
        # print the gateway available options
        print(ctx.cluster.gateway.cluster_options())

Using DaskContext
~~~~~~~~~~~~~~~~~~

You can instantiate a DaskContext manager

.. code-block::python

    import eopf
    import eopf.daskconfig

    # local cluster
    with DaskContext(
        cluster_type=eopf.daskconfig.ClusterType.LOCAL,
        cluster_config={"n_workers": 5, "memory_limit": 0.1},
        performance_report_file="./report.html",
    ) as d:
        print(d)

    # connect to a gateway, considering that the auth configuration have been done by sysadmin
    with DaskContext(
        cluster_type=eopf.daskconfig.ClusterType.GATEWAY,
        cluster_config={"address": "<IP>", "workers": 5, "worker_memory": 1.0},
    ) as d:
        print(d)
        # print the gateway available options
        print(d.cluster.gateway.cluster_options())
        # print the gateway available clusters
        print(d.cluster.gateway.list_clusters())

    # connect to a gateway and create a new cluster, setup the auth manually
    with DaskContext(
        cluster_type=eopf.daskconfig.ClusterType.GATEWAY,
        cluster_config={
            "auth": {"auth": "jupyterhub", "api_token": "<token>"},
            "address": "<IP>",
            "workers": 5,
            "worker_memory": 1.0,
        },
    ) as d:
        print(d)
        # print the gateway available options
        print(d.cluster.gateway.cluster_options())
        # print the gateway available clusters
        print(d.cluster.gateway.list_clusters())

    # connect to a gateway and connect to an existing cluster, setup the auth manually, adapt cluster size
    with DaskContext(
        cluster_type=eopf.daskconfig.ClusterType.GATEWAY,
        cluster_config={
            "reuse_cluster": "<previous_cluster>",
            "auth": {"auth": "jupyterhub", "api_token": "<token>"},
            "address": "<IP>",
            "workers": {"minimum" : 0, "maximum" : 5},
            "worker_memory": 1.0,
        },
    ) as d:
        print(d)
        # print the gateway available options
        print(d.cluster.gateway.cluster_options())
        # print the gateway available clusters
        print(d.cluster.gateway.list_clusters())


Additional functionality
~~~~~~~~~~~~~~~~~~~~~~~~

Some additional functionality can be activated using EOConfiguration parameters:

* **"dask__export_graphs"**: Activate the export of variable graphs to this folder before writing to disk. Filename will be **"<dask__export_graphs>/product.name__var.path.svg"**
