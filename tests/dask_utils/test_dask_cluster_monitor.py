import time

import dask.array as da
import pytest

from eopf.dask_utils import ClusterType, DaskContext, dask_helpers
from eopf.dask_utils.dask_cluster_monitor import ClusterState, DaskClusterMonitor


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
    fufut = dask_helpers.compute(da.random.randint(0, 100, size=(500, 500), chunks=(125, 125)))
    assert monitor.check() == ClusterState.RUNNING
    dask_helpers.wait_and_get_results(fufut)
    assert monitor.check() == ClusterState.RUNNING


@pytest.mark.unit
def test_failures(dask_local):
    monitor = DaskClusterMonitor(grace_period=15)
    monitor.check()
    fufut = dask_helpers.compute(da.random.randint(0, 100, size=(500000, 500000), chunks=(125000, 125000)))
    assert monitor.check() == ClusterState.RUNNING
    found = False
    for i in range(600):
        print(monitor.check())
        if ClusterState.FAILURES in monitor.check():
            found = True
            break
        time.sleep(1)
    dask_helpers.cancel_futures(fufut)
    assert found
