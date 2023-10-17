.. _dask:

##################################
How to configure the Dask Cluster
##################################

Configuration of the dask cluster can be done by using the utility functions provided in :py:class:`~eopf.triggering.dask_configuration.dask_utils`
We provided a dask context manager to be able to use the `with` statement and have a proper load/stop of the dask cluster client.


You can use different way to configure the dask cluster:

    - Use the EOConfiguration by using the dask parameters.
    - Manually instantiate an :py:class:`~eopf.triggering.dask_configuration.dask_context_manager.DaskContext`


Using EOConfiguration
~~~~~~~~~~~~~~~~~~~~~

By using init_from_configuration() in dask_utils it will instanciate a DaskContext.
To do so it will search for those parameters in EOConfiguration ( see :ref:`configuration` ) :

    - dask_context_cluster_type : the cluster type, can be any of the enum :py:class:`~eopf.triggering.dask_configuration.dask_cluster_type.ClusterType`
    - dask_context_addr : only for STR clusters
    - dask_context_cluster_config_* : will recreate a cluster_config dictionary from the parameters starting with this prefix. For example : dask_context_cluster_config_memory_limit
    - dask_context_client_config_* : will recreate a client_config dictionary from the parameters starting with this prefix. For example : dask_context_client_config_timeout

Using DaskContext
~~~~~~~~~~~~~~~~~~

You can instanciate a DaskContext manager

.. code-block::python

    with DaskContext("local") as d:
        print(d)
