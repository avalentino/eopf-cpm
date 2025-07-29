import pytest

from eopf.daskconfig import ClusterType, DaskContext, dask_utils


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
    assert dask_utils.is_distributed()
    assert dask_utils.get_distributed_client() is not None
