.. _dask_setup:

######################
Use Dask with eopf-cpm
######################


What is Dask and how to use it in eopf-cpm ?
============================================

Dask is a Python library allowing to achieve parallel computation. Dask can run on a local or a remote Dask cluster to parallelize
some processes. |br|
In the frame of eopf-cpm, all underneath computations are done using Dask as backend to allow multi-thread/multi-node computation:
for example, Dask can be used in order to parallelize the different sub-units of a processor (EOProcessingunits).


.. figure:: ../_static/dask_eopf_cpm.png
    :width: 400
    :height: 600
    :align: center
    :alt: eopf.product module

    Dask workflow in eopf-cpm


This diagram shows a typical Dask workflow on eopf-cpm: here a process (part of a whole processor) is applied on some EOVariables
of an EOProduct.  If an EOVariable is a numpy array, it can be defined as a Dask array which allows to split this array
into chunks: in this way, each chunk of the grid can be processed in parallel by a specific Dask worker.

When a specific map_block or compute is called, the Dask client triggers the parallelized calculation by calling the Dask scheduler.
The scheduler then distributes the calculations to be performed in parallel among the various workers. Once the computations have been done,
each worker send its results back to the scheduler, and the final result is finally sent back to the client.


**Default Dask behaviour:**

By default, Dask provides a simple local cluster with only one worker in case no specific option is provided.

How to configure a Dask Cluster ?
=================================

One can configure a Dask cluster context in different ways:

#. Use eopf-cpm method :py:meth:`~eopf.dask_utils.dask_context_utils.init_from_eo_configuration`
   in :py:class:`~eopf.dask_utils.dask_helpers`: this method instantiates a DaskContext using the Dask parameters available in EOConfiguration.
   This method is best suited to easily switch from one context to another (e.g. from a local cluster to a remote cluster): in this case, one just needs to load the adapted EOConfiguration.

#. Manually instantiate an eopf-cpm :py:class:`~eopf.dask_utils.dask_context_manager.DaskContext`.
   This method is the most suitable for a developer who wants to quickly execute tests with DaskContext without having to use a configuration file.

#. Use one of the decorators :py:meth:`~eopf.dask_utils.dask_context_utils.remote_dask_cluster_decorator` and :py:meth:`~eopf.dask_utils.dask_context_utils.local_dask_cluster_decorator`

#. Otherwise, one can also setup a Dask context following the Dask documentation https://tutorial.dask.org/00_overview.html

The first two methods are explained below.

.. note::

   In all cases except Gateway mode all the cluster_config parameters will go directly to the cluster constructor while the client_config will go to the client constructor

Specific local cluster parameters handling
-------------------------------------------

In a local cluster configuration:

 - Dask doesn't validates that you have at least a minimum memory per worker to process, thus it can start worker with less RAM than you need to compute a chunk ( basically size_chunk*nb_chunk_input + size_output_chunk).
 - Dask takes your memory_limit by the word and applies it, even if it will overload your computer capabilities.

So we implement a specific mode to compute the real number of worker your computer can support.

To activate it you have to:

  - Put a "memory_limit" string parameter such as "2GiB" to set your worker requested memory
 - [Optional] Put a number of worker "n_workers" in the configuration. Final "n_workers" will be the minimum between the CPU_COUNT, the possible workers for the available memory and your number

.. warning::

    As per Dask documentation "memory_limit" is per worker, not per thread. This means that if you put "threads_per_worker"=4 and "memory_limit"=4GiB each thread will only have "1GiB" available






Specific gateway parameters handling
---------------------------------------

When connecting to a gateway the cluster_config parameters are handled differently.
Here are the several parameters and their means:

#. "auth" : will provide the authentication parameters to pass to dask_gateway.get_auth
#. "n_workers" :  Number of worker to scale the cluster, can be dict[minimum, maximum, active] to activate dynamic scaling
#. "address" : gateway url
#. "reuse_cluster" : To reuse an existing cluster on the gateway, if not available will throw a ClusterNotFoundException
#. "connect_timeout" : Timeout on the connect/new_cluster function as dask doesn't provides them, default 60
#. all the remaining cluster_config parameters : passed to the gateway.new_cluster/connect


Other cluster_config parameters added by CPM
-----------------------------------------------

Some additional cluster parameters to be put in cluster_config are available on top of those provided by dask :

#. "wait_workers" : Wait for workers to be available before resuming, default True
#. "wait_timeout" : Timeout to wait for the workers to be available before giving up, default 999
#. "wait_raises" : Raise or not an exception when timeout occurred and the number of minimum workers is not reached. Default True


.. _dask_setup_eo_conf:

Instantiate a Dask context Using :py:meth:`~eopf.dask_utils.dask_context_utils.init_from_eo_configuration` and EOConfiguration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

To instantiate a Dask cluster, one can use the eopf-cpm :py:meth:`~eopf.dask_utils.dask_context_utils.init_from_eo_configuration` method located in
:py:class:`~eopf.dask_utils.dask_helpers`: this method instantiates a Dask context manager
(:py:class:`~eopf.dask_utils.dask_context_manager.DaskContext` built-in class) which automatically manages the creation and then the
closure of the Dask cluster. To do so, this method searches for the following parameters in the EOConfiguration
( see :ref:`configuration` ) :

- dask_context__cluster_type : the cluster type can be any of the enum :py:class:`~eopf.dask_utils.dask_cluster_type.ClusterType`. Only LOCAL and GATEWAY should be normally used
  as others use a cluster (PBS/SLURM) on the local machine that might not be compatible.
- dask_context__addr : only for ADDRESS clusters, connect directly the client to this address
- dask_context__cluster_config__* : recreate a cluster_config dictionary from the parameters starting with this prefix. For example : dask_context_cluster_config_memory_limit
- dask_context__client_config__*: recreate a client_config dictionary from the parameters starting with this prefix. For example : dask_context_client_config_timeout
- dask_context__performance_report_file : Activate the performance report file and publish it to the file pointed by this parameter


Use the following snippet to instantiate the Dask context (examples for both local and remote cluster are provided):

.. code-block:: python

    import eopf
    from eopf.dask_utils.dask_context_utils import init_from_eo_configuration

    # Activate graph exporting in ./graphs folder for each written zarr array in EODataTreeStore
    eopf.EOConfiguration()["dask__export_graphs"] = "./graphs/"

    # 1- Instantiate a local Dask cluster
    # Load the configuration
    eopf.EOConfiguration().load_dict({"dask_context" : {"performance_report_file" : "./report.html", "cluster_type": "local", "cluster_config" : {"n_workers" : 5, "memory_limit" : 0.1}}})
    with init_from_eo_configuration() as ctx:
        print(ctx.cluster)
        # Apply the Dask computations inside the 'with' statement

    # 2 - Connect to a remote cluster using a Dask gateway
    # In order to connect to the gateway of the remote cluster, the configuration has already been done
    # by a system administrator
    eopf.EOConfiguration().load_dict({"dask_context" : {"cluster_type": "gateway", "cluster_config" : {"auth" : {"auth" : "jupyterhub"} , "n_workers" : 5, "worker_memory" : 10.0}}})
    with init_from_eo_configuration() as ctx:
        print(ctx)
        # print the gateway available options
        print(ctx.cluster.gateway.cluster_options())

        # Monitor the process using the Dask dashboard
        log.info(f"Link to the Dask dashboard: {ctx.client.dashboard_link}")
        # Apply the Dask computations inside the 'with' statement

The :py:meth:`~eopf.dask_utils.dask_context_utils.init_from_eo_configuration` method then reads the parameters from the configuration and
instantiates the corresponding :py:class:`~eopf.dask_utils.dask_context_manager.DaskContext` for the remote Dask cluster.
If no Dask parameters have been specified in the configuration file, a :py:class:`~eopf.dask_utils.dask_context_manager.DaskContext` for a
default local Dask cluster is implemented.

The :py:class:`~eopf.dask_utils.dask_context_manager.DaskContext` object works with the 'with' statement: it means that the Dask cluster
and client are created at the beginning of this statement and are closed at the end: thus, all the Dask processes have to be put inside this 'with' statement.

Furthermore, one can monitor the status of the computation using the Dask dashboard: on the above snippet, the
``dask_context.client.dashboard_link`` generates a link to access the Dask dashboard.


Manually instantiate the Dask context using a DaskContext manager
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

To manually instantiate a Dask context, use the following snippet:

.. code-block:: python

    import eopf
    import eopf.dask_utils

    # local cluster
    with DaskContext(
        cluster_type=eopf.dask_utils.ClusterType.LOCAL,
        cluster_config={"n_workers": 5, "memory_limit": 0.1},
        performance_report_file="./report.html",
    ) as d:
        print(d)

    # connect to a gateway, considering that the auth configuration has been done by sysadmin
    with DaskContext(
        cluster_type=eopf.dask_utils.ClusterType.GATEWAY,
        cluster_config={"address": "<IP>", "n_workers": 5, "worker_memory": 1.0},
    ) as d:
        print(d)
        # print the gateway available options
        print(d.cluster.gateway.cluster_options())
        # print the gateway available clusters
        print(d.cluster.gateway.list_clusters())

    # connect to a gateway and create a new cluster, setup the auth manually,
    with DaskContext(
        cluster_type=eopf.dask_utils.ClusterType.GATEWAY,
        cluster_config={
            "auth": {"auth": "jupyterhub", "api_token": "<token>"},
            "address": "<IP>",
            "n_workers": 5,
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
        cluster_type=eopf.dask_utils.ClusterType.GATEWAY,
        cluster_config={
            "reuse_cluster": "<previous_cluster>",
            "auth": {"auth": "jupyterhub", "api_token": "<token>"},
            "address": "<IP>",
            "n_workers": {"minimum" : 0, "maximum" : 5},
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

**"dask__export_graphs"**: Activate the export of variable graphs to this folder before writing to disk. Filename is **"<dask__export_graphs>/product.name__var.path.svg"**


**Remark:** There are no specific limitations concerning the type of Dask cluster one can setup in the
frame of eopf-cpm (local, Kubernetes, Slurm,...)

.. |br| raw:: html

      <br>
