.. _dask:

######################
Use Dask with eopf-cpm
######################


What is Dask and why use it in eopf-cpm ?
=========================================

Dask is a Python library allowing to achieve parallel computation. Dask can run on a local or a remote Dask cluster to parallelize
some processes. |br|
In the frame of eopf-cpm, all underneath computations are done using Dask as backend to allow multithread/multi-nodes computation:
for example, Dask can be used in order to parallelize the different sub-units of a processor (EOProcessingunits and EOProcessingSteps).


.. figure:: _static/dask_eopf_cpm.png
    :width: 400
    :height: 600
    :align: center
    :alt: eopf.product module

    Dask workflow in eopf-cpm


This diagram shows a typical Dask workflow on eopf-cpm: here we want to apply a process (part of a whole processor) on some EOVariables
of an EOProduct.  If we have an EOVariable that is a numpy array, we can define it as a Dask array which will allow to split this array
into chunks: in this way, each chunk of the grid can be processed in parallel by a specific Dask worker.

When a specific EOProcessingStep is called, the Dask client triggers the parallelized calculation by calling the Dask scheduler.
The scheduler then distributes the calculations to be performed in parallel among the various workers. Once the computations have been done,
each worker send its results back to the scheduler, and the final result is finally sent back to the client.


**Default Dask behaviour:**

By default, Dask provides a simple local cluster with only one worker in case you don't provide specific options.

How to configure a Dask Cluster ?
=================================

You can configure your Dask cluster context in different ways:

#. You can use eopf-cpm method :py:meth:`~eopf.daskconfig.dask_utils.init_from_eo_configuration`
   in :py:class:`~eopf.daskconfig.dask_utils`: this method will instantiate a DaskContext using the Dask parameters available in EOConfiguration.
   This method is best suited if you want to easily switch from one context to another (e.g. from a local cluster to a remote cluster): in this case you just need to load the EOconfiguration adapted to your needs.

#. Another way is to manually instantiate an eopf-cpm :py:class:`~eopf.daskconfig.dask_context_manager.DaskContext`.
   This method is most suitable if you are a developer and want to quickly run tests with your DaskContext without having to use a configuration file.

#. Otherwise, you can also setup your own Dask context following the Dask documentation https://tutorial.dask.org/00_overview.html

The first two methods are explained below.


Instantiate your Dask context Using :py:meth:`~eopf.daskconfig.dask_utils.init_from_eo_configuration` and EOConfiguration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

To instantiate a Dask cluster, you can use the eopf-cpm :py:meth:`~eopf.daskconfig.dask_utils.init_from_eo_configuration` method located in
:py:class:`~eopf.daskconfig.dask_utils`: this method will instantiate a Dask context manager
(:py:class:`~eopf.daskconfig.dask_context_manager.DaskContext` built-in class) which will automatically manage the creation and then the
closing of your Dask cluster. To do so, this method will search for the following parameters in your EOConfiguration
( see :ref:`configuration` ) :

- dask_context__cluster_type : the cluster type, can be any of the enum :py:class:`~eopf.daskconfig.dask_cluster_type.ClusterType`. Only LOCAL and GATEWAY should be normaly used
  as others will instance a cluster (PBS/SLURM) on the local machine that might not be compatible.
- dask_context__addr : only for ADRESS clusters, connect direclty the client to this adress
- dask_context__cluster_config__* : will recreate a cluster_config dictionary from the parameters starting with this prefix. For example : dask_context_cluster_config_memory_limit
- dask_context__client_config__*: will recreate a client_config dictionary from the parameters starting with this prefix. For example : dask_context_client_config_timeout
- dask_context__performance_report_file : Activate the performance report file and publish it to the file pointed by this parameter


Use the following snippet to instantiate your Dask context (examples for both local and remote cluster are provided):

.. code-block:: python

    import eopf
    from eopf.daskconfig.dask_utils import init_from_eo_configuration

    # 1- Instantiate a local Dask cluster
    # Load your configuration
    eopf.EOConfiguration().load_dict({"dask_context" : {"performance_report_file" : "./report.html", "cluster_type": "local", "cluster_config" : {"n_workers" : 5, "memory_limit" : 0.1}}})
    with init_from_eo_configuration() as ctx:
        print(ctx.cluster)
        # Apply your Dask computations inside the 'with' statement

    # 2 - Connect to a remote cluster using a Dask gateway
    # Load your configuration

    # In order to connect to the gateway of your remote cluster, we assume that the configuration have already been done by a system
    # administrator
    eopf.EOConfiguration().load_dict({"dask_context" : {"cluster_type": "gateway", "cluster_config" : {"auth" : {"auth" : "jupyterhub"} , "workers" : 5, "worker_memory" : 10.0}}})
    with init_from_eo_configuration() as ctx:
        print(ctx)
        # print the gateway available options
        print(ctx.cluster.gateway.cluster_options())

        # Monitor your process using the Dask dashboard
        log.info(f"Link to the Dask dashboard: {ctx.client.dashboard_link}")
        # Apply your Dask computations inside the 'with' statement

The :py:meth:`~eopf.daskconfig.dask_utils.init_from_eo_configuration` method will then read the parameters from your configuration and will
instantiate the corresponding :py:class:`~eopf.daskconfig.dask_context_manager.DaskContext` for your remote Dask cluster.
If no Dask parameters have been specified in the configuration file, a :py:class:`~eopf.daskconfig.dask_context_manager.DaskContext` for a
default local Dask cluster will be implemented.

The :py:class:`~eopf.daskconfig.dask_context_manager.DaskContext` object works with the 'with' statement: it means that the Dask cluster
and client will be created at the beginning of this statement and will be closed at the end: thus, you have to put all of your Dask processes inside this 'with'statement.

What's more, you can monitor the state of your computation using the Dask dashboard: on the above snippet, the
``dask_context.client.dashboard_link`` will generate a link you can click on to access the Dask dashboard.


Manually instantiate your Dask context Using a DaskContext manager
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

To manually instantiate a Dask context, use the following snippet:

.. code-block:: python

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

    # connect to a gateway and create a new cluster, setup the auth manually,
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


**Remark:** There are no specific limitations concerning the type of Dask cluster you can setup  in the
frame of eopf-cpm (local, Kubernetes, Slurm,...)

.. |br| raw:: html

      <br>
