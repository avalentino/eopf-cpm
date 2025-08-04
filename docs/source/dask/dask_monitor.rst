.. _dask_monitor:

######################
Dask monitor
######################


The class DaskClusterMonitor in :py:class:`~eopf.daskconfig.dask_cluster_monitor.DaskClusterMonitor` provides a
way of analysing programmatically the state of the dask cluster. It relies on API provided by the distributed client
thus it only works in a dask distributed environment ( local or distributed).

Through the check() call it provide a ClusterState Flag value reflecting the state of the cluster.
It is a Flag this mean that it can contains multiple state at a time such as 'STUCK_SPILL | STUCK_MEMORY'.
To prevent unexpected statue spikes a grace period (default 30sec) is set. This means that for a status to be
set the cluster must be at leat 'grace_period' seconds in this state. However the 'OFFLINE', 'FAILURES' and 'NO_WORKER'
don't have this grace period as these are not inferred status from heuristics but direct status from the cluster.

Current states are:

 - 'RUNNING' : Normal status
 - 'OFFLINE' : No distributed client
 - 'NO_WORKERS' : No workers attached to the cluster. Be cautious in adaptative cluster this might be normal
 - 'FAILURES' : Failures detected at scheduler side. Be cautious if multiple client attached to this scheduler these might not be your computations
 - 'PAUSED' : All workers are in 'paused' status, probably spilling to disc but can't process any task
 - 'STUCK_SPILL' : All workers are stucked in spilling state, computed with heuristics on the spill volume and processing tasks
 - 'STUCK_PROCESSING' : All workers are in heavy CPU processing
 - 'STUCK_MEMORY' : All workers are using more than 90% of their limit memory
