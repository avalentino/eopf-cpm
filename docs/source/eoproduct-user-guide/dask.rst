.. _dask:

######################
Use Dask with EOPF-CPM
######################


What is Dask and why use it in eopf-cpm ?
=========================================

Dask is a Python library allowing to achieve parallel computation. Dask can run on a local or a remote Dask cluster to parallelize some processes.
|
In the frame of eopf-cpm, Dask can be used in order to parallelize the different sub-units of a processor (EOProcessingSteps).

.. figure:: ../_static/dask_eopf_cpm.png
    :width: 400
    :height: 600
    :align: center
    :alt: eopf.product module

    Dask workflow in eopf-cpm


This diagram shows a typical Dask workflow on eopf-cpm: here we want to apply a process (part of a whole processor) on some EOVariables 
of an EOProduct.  If we have an EOariable that is a numpy array, we can define it as a Dask array which will allow to split this array 
into chunks: in this way, each chunl of the grid can be processed in parallel by a specific Dask worker.

When a specific EOProcessingStep is called, the Dask client triggers the parallelized calculation by calling the Dask scheduler.
The scheduler then distributes the calculations to be performed in parallel among the various workers. Once the computations have been done, 
each worker send its results back to the scheduler, and the final result is finally sent back to the client.


How to configure a Dask Cluster ?
===================================

Instanciate a default local Dask cluster
----------------------------------------

The configuration of the Dask cluster can be done by using the utility functions provided in :py:class:`~eopf.daskconfig.dask_utils`

To instanciate a default Dask local cluster, you can use the :py:meth:`~eopf.daskconfig.dask_utils.init_from_eo_configuration` method in 
:py:class:`~eopf.daskconfig.dask_utils`: this method will instantiate a Dask context manager 
(:py:class:`~eopf.daskconfig.dask_context_manager.DaskContext` built-in class) which will automatically manage the creation and then the 
closing of your Dask cluster. 
The following code line shows how to do it:

.. code-block:: python

    from dask.distributed import LocalCluster

    # Create a Dask context with a default local Dask cluster
    with init_from_eo_configuration() as dask_context:
        ... # Apply your Dask computations inside the 'with' statement

The :py:class:`~eopf.daskconfig.dask_context_manager.DaskContext` object works with the 'with' statement: it means that the Dask cluster and client
will be created at the beginning of this stetement and will be closed at the end: thus, you have to put all of your Dask processes inside this 'with'
statement.

Use a remote Dask cluster
-------------------------

If you want to use a remote Dask cluster, you will need to specify the following parameters in the eopf configuration file (
see :ref:`configuration`).

- **dask_context_cluster_type :** the cluster type. Here is a list of the supported cluster types 
  :py:class:`~eopf.daskconfig.dask_cluster_type.ClusterType`
- **dask_context_addr :** only for STR clusters
- **dask_context_cluster_config_ :** will recreate a cluster_config dictionary from the parameters starting with this prefix. 
  For example : dask_context_cluster_config_memory_limit
- **dask_context_client_config_ :** will recreate a client_config dictionary from the parameters starting with this prefix. 
  For example : dask_context_client_config_timeout

The :py:meth:`~eopf.daskconfig.dask_utils.init_from_eo_configuration` method will then read these parameters from your configuration and will 
instanciate the corresponding :py:class:`~eopf.daskconfig.dask_context_manager.DaskContext` for your remote Dask cluster.

If no Dask parameters have been specified in the configuration file, a :py:class:`~eopf.daskconfig.dask_context_manager.DaskContext` 
for a default local Dask cluster will be implemented. 

If you need additional information to instanciate a remote Dask cluster, please refer to the official Dask documentation: 
`Dask documentation  <https://docs.dask.org/en/stable/>`_ 



Monitor your Dask process
-------------------------

Once you have created your Dask context (see previous steps), you can monitor the state of your computation by using the Dask dashboard:

.. code-block:: python

    from dask.distributed import LocalCluster

    # Create a Dask context with a default local Dask cluster
    with init_from_eo_configuration() as dask_context:
        log.info(f"Link to the Dask dashboard: {dask_context.client.dashboard_link}")
        ... # Apply your Dask computations inside the 'with' statement

Once you've run these lines, click on the url displayed by the log to access the Dask dashboard. 
