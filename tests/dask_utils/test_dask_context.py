import time
from pathlib import Path
from typing import Optional, Tuple
from unittest import mock

import dask
import pytest
from dask_gateway.client import ClusterStatus

from eopf.common.file_utils import AnyPath
from eopf.dask_utils import ClusterType, DaskContext, dask_helpers
from eopf.exceptions.errors import DaskClusterNotFound, DaskClusterTimeout


@pytest.fixture
def dask_local(OUTPUT_DIR):
    with DaskContext(
        cluster_type=ClusterType.LOCAL,
        cluster_config={
            "memory_limit": "1GiB",
            "n_workers": 2,
            "threads_per_worker": 1,
            "processes": True,
        },
        client_config={"timeout": "320s"},
        performance_report_file=Path(OUTPUT_DIR) / "test-dask-report.html",
    ) as ctx:
        print(f"DASK Context : {ctx}")
        yield ctx


@pytest.mark.unit
def test_nominal(dask_local):
    assert dask_helpers.is_distributed()
    assert dask_helpers.get_distributed_client() is not None


@pytest.mark.unit
def test_performance_report(OUTPUT_DIR):
    with DaskContext(
        cluster_type=ClusterType.LOCAL,
        cluster_config={
            "memory_limit": "1GiB",
            "n_workers": 2,
            "threads_per_worker": 1,
            "processes": True,
        },
        client_config={"timeout": "320s"},
        performance_report_file=Path(OUTPUT_DIR) / "test-dask-report.html",
    ) as ctx:
        print(f"DASK Context : {ctx}")
        # some dask computation
        x = dask.array.arange(10, chunks=10)
        x.sum().compute()

    assert (Path(OUTPUT_DIR) / "test-dask-report.html").is_file()
    (AnyPath(OUTPUT_DIR) / "test-dask-report.html").rm()


# @pytest.mark.unit
# @pytest.mark.only_ci
# def test_gateway():
#     dask_gateway_address = os.getenv("DASK_GATEWAY__ADDRESS")
#     jupyterhub_api_token = os.getenv("JUPYTERHUB_API_TOKEN")
#     if dask_gateway_address is None or jupyterhub_api_token is None:
#         raise Exception("Missing DASK_GATEWAY__ADDRESS or JUPYTERHUB_API_TOKEN")
#     with DaskContext(
#         cluster_type=ClusterType.GATEWAY,
#         cluster_config={
#             "address": dask_gateway_address,
#             "auth": {"type": "jupyterhub", "api_token": jupyterhub_api_token},
#             "image": "registry.eopf.copernicus.eu/cpm/eopf-cpm:latest",
#             "worker_memory": 4,
#             "n_workers": 8,
#             "connect_timeout": 60,
#         },
#         client_config={"timeout": "320s"},
#     ) as ctx:
#         print(f"DASK Context : {ctx}")


class FakeCluster:
    def __init__(self, name: str):
        self.adapted: Optional[Tuple[int, int]] = None
        self.scaled_to = 0
        self.name = name
        self.status = ClusterStatus.RUNNING
        self.started_time: Optional[float] = None

    def scale(self, n: int):
        self.scaled_to = n

    def adapt(self, minimum: int, maximum: int):
        self.adapted = (minimum, maximum)
        self.scaled_to = maximum

    def __enter__(self):
        self.started_time = time.time()
        return self

    def __exit__(self, *args):
        pass

    def close(self):
        pass

    def scheduler_info(self):
        """Simulate workers arriving over time"""
        if self.started_time is None:
            return {"workers": {}}

        elapsed = time.time() - self.started_time
        num_workers = min(int(elapsed // 2), self.scaled_to)

        # Return mock workers
        workers = {f"tcp://worker-{i}:1234": {"name": f"worker-{i}"} for i in range(num_workers)}
        return {"workers": workers}


class FakeClient:
    def __init__(self, *args, **kwargs):
        self.status = "running"
        self.started_time = None
        self.cluster = "dummy_cluster"

    def __enter__(self):
        self.started_time = time.time()
        return self

    def __exit__(self, *args):
        pass

    def close(self):
        pass

    def register_plugin(self, *args, **kwargs):
        pass

    def dashboard_link(self, *args, **kwargs):
        return "42 "

    def processing(self, *args, **kwargs):
        return "42 "

    def scheduler_info(self):
        """Simulate workers arriving over time"""
        if self.started_time is None:
            return {"workers": {}}

        elapsed = time.time() - self.started_time
        # add a worker each second
        num_workers = int(elapsed // 1)

        # Return mock workers
        workers = {f"tcp://worker-{i}:1234": {"name": f"worker-{i}"} for i in range(num_workers)}
        return {"workers": workers}


@pytest.mark.unit
def test_gateway_mock():
    # Create mock cluster
    mock_cluster = FakeCluster("foobar")

    # Create mock gateway
    mock_gateway = mock.MagicMock()

    def slow_connect(*args, **kwargs):
        time.sleep(3)

    def slow_new_cluster(*args, **kwargs):
        time.sleep(3)
        return mock_cluster

    mock_gateway.connect.side_effect = slow_connect
    mock_gateway.new_cluster.side_effect = slow_new_cluster
    mock_gateway.new_cluster.__name__ = "mocker_new"
    mock_gateway.list_clusters.return_value = [
        FakeCluster(name="foo1"),
        FakeCluster(name="foo2"),
    ]

    client = FakeClient()
    with mock.patch("eopf.dask_utils.dask_context_manager.Client", return_value=client):
        with mock.patch("dask_gateway.Gateway", return_value=mock_gateway):
            with mock.patch(
                "eopf.dask_utils.dask_helpers.get_distributed_client",
                return_value=client,
            ):
                with DaskContext(
                    cluster_type=ClusterType.GATEWAY,
                    cluster_config={
                        "address": "dummy_address",
                        "auth": {"type": "jupyterhub", "api_token": "dummy_token"},
                        "image": "registry.eopf.copernicus.eu/cpm/eopf-cpm:latest",
                        "worker_memory": 4,
                        "n_workers": 4,
                        "connect_timeout": 60,
                    },
                    client_config={"timeout": "320s"},
                ) as ctx:
                    print(f"DASK Context : {ctx}")

                with pytest.raises(DaskClusterNotFound):
                    with DaskContext(
                        cluster_type=ClusterType.GATEWAY,
                        cluster_config={
                            "address": "dummy_address",
                            "reuse_cluster": "dummy_address",
                        },
                        client_config={"timeout": "320s"},
                    ) as ctx:
                        print(f"DASK Context : {ctx}")

                with pytest.raises(DaskClusterTimeout):
                    with DaskContext(
                        cluster_type=ClusterType.GATEWAY,
                        cluster_config={
                            "address": "dummy_address",
                            "connect_timeout": 1,
                        },
                        client_config={"timeout": "320s"},
                    ) as ctx:
                        print(f"DASK Context : {ctx}")

                with pytest.raises(DaskClusterTimeout):
                    with DaskContext(
                        cluster_type=ClusterType.GATEWAY,
                        cluster_config={
                            "address": "dummy_address",
                            "wait_for_workers": True,
                            "wait_timeout": 1,
                            "n_workers": 400,
                        },
                        client_config={"timeout": "320s"},
                    ) as ctx:
                        print(f"DASK Context : {ctx}")
