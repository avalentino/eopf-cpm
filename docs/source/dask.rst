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

.. code-block::python

    # example on how to instanciate a local cluster
    import eopf
    from eopf.daskconfig.dask_utils import init_from_eo_configuration
    eopf.EOConfiguration().load_dict({"dask_context" : {"cluster_type": "local", "cluster_config" : {"n_workers" : 5, "memory_limit" : 0.1}}})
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
    with DaskContext(cluster_type=eopf.daskconfig.ClusterType.LOCAL, cluster_config = {"n_workers" : 5, "memory_limit" : 0.1}) as d:
        print(d)
    # connect to a gateway, considering that the configuration have been done by sysadmin
    with DaskContext(cluster_type=eopf.daskconfig.ClusterType.GATEWAY, cluster_config = {"workers" : 5, "worker_memory" : 1.0}) as d:
        print(d)
        # print the gateway available options
        print(d.cluster.gateway.cluster_options())
