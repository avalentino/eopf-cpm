import time

import dask.array as da
import pytest

from eopf.daskconfig import ClusterType, DaskContext, dask_utils
from eopf.daskconfig.dask_cluster_monitor import ClusterState, DaskClusterMonitor


@pytest.fixture
def dask_local():
    with DaskContext(
        cluster_type=ClusterType.LOCAL,
        cluster_config={
            "memory_limit": "1GiB",
            "n_workers": 2,
            "threads_per_worker": 1,
            "processes": True,
        },
        client_config={"timeout": "320s"},
    ) as ctx:
        print(f"DASK Context : {ctx}")
        yield ctx


@pytest.mark.unit
def test_nominal(dask_local):
    monitor = DaskClusterMonitor()
    monitor.check()
    fufut = dask_utils.compute(da.random.randint(0, 100, size=(500, 500), chunks=(125, 125)))
    assert monitor.check() == ClusterState.RUNNING
    dask_utils.wait_and_get_results(fufut)
    assert monitor.check() == ClusterState.RUNNING


@pytest.mark.unit
def test_stuck_spill(dask_local):
    monitor = DaskClusterMonitor(grace_period=15)
    monitor.check()
    fufut = dask_utils.compute(da.random.randint(0, 100, size=(500000, 50000), chunks=(1250, 1250)))
    assert monitor.check() == ClusterState.RUNNING
    found = False
    for i in range(600):
        print(monitor.check())
        if ClusterState.STUCK_SPILL in monitor.check():
            found = True
            break
        time.sleep(1)
    dask_utils.cancel_futures(fufut)
    assert found
