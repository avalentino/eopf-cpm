#
# Copyright (C) 2025 ESA
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
import os
import sys
import time
import types
from pathlib import Path
from typing import Optional, Tuple
from unittest import mock

import dask
import pytest
from importlib_metadata import PackageNotFoundError

from eopf.common.file_utils import AnyPath
from eopf.dask_utils import ClusterType, DaskContext, dask_helpers
from eopf.exceptions.errors import (
    DaskClusterNotFound,
    DaskClusterTimeout,
    TriggeringConfigurationError,
)


@pytest.fixture
def dask_local(OUTPUT_DIR):
    with DaskContext(
        cluster_type=ClusterType.LOCAL,
        cluster_config={
            "memory_limit": "1GiB",
            "n_workers": 2,
            "threads_per_worker": 1,
            "processes": True,
            "scheduler_port": 0,
            "dashboard_address": 0,  # random dashboard port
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
            "scheduler_port": 0,
            "dashboard_address": 0,  # random dashboard port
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


@pytest.mark.unit
def test_local_cluster_without_dashboard():
    with DaskContext(
        cluster_type=ClusterType.LOCAL,
        cluster_config={
            "memory_limit": "1GiB",
            "n_workers": 1,
            "threads_per_worker": 1,
            "processes": False,
            "dashboard_address": None,
            "worker_dashboard_address": None,
            "scheduler_kwargs": {"dashboard": False},
        },
        client_config={"timeout": "320s"},
    ) as ctx:
        print(f"DASK Context : {ctx}")
        # some dask computation
        x = dask.array.arange(10, chunks=10)
        x.sum().compute()


@pytest.mark.only_ci
def test_gateway():
    dask_gateway_address = os.getenv("DASK_GATEWAY__ADDRESS")
    jupyterhub_api_token = os.getenv("JUPYTERHUB_API_TOKEN")
    if dask_gateway_address is None or jupyterhub_api_token is None:
        raise Exception("Missing DASK_GATEWAY__ADDRESS or JUPYTERHUB_API_TOKEN")
    with DaskContext(
        cluster_type=ClusterType.GATEWAY,
        cluster_config={
            "address": dask_gateway_address,
            "auth": {"type": "jupyterhub", "api_token": jupyterhub_api_token},
            "image": "registry.eopf.copernicus.eu/cpm/eopf-cpm:3.0.0rc1",
            "worker_memory": 2,
            "n_workers": 1,
            "connect_timeout": 600,
            "wait_for_workers": True,
            "wait_timeout": 800,
            "wait_raises": True,
        },
        client_config={"timeout": "320s"},
    ) as ctx:
        print(f"DASK Context : {ctx}")


class FakeCluster:
    def __init__(self, name: str):
        self.adapted: Optional[Tuple[int, int]] = None
        self.scaled_to = 0
        self.name = name
        self.status = "running"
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

    def unregister_worker_plugin(self, name, nanny=None):
        pass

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


def fake_cluster_factory(name):
    """Return a fake module with a single fake cluster class inside."""
    mod = types.SimpleNamespace()
    setattr(mod, name, lambda **kwargs: {"created_with": kwargs})
    return mod


@pytest.mark.unit
@pytest.mark.parametrize(
    "ctype,modname,clsname",
    [
        (ClusterType.YARN, "dask_yarn", "YarnCluster"),
        (ClusterType.SLURM, "dask_jobqueue", "SLURMCluster"),
        (ClusterType.LSF, "dask_jobqueue", "LSFCluster"),
        (ClusterType.SGE, "dask_jobqueue", "SGECluster"),
        (ClusterType.PBS, "dask_jobqueue", "PBSCluster"),
        (ClusterType.KUBERNETES, "dask_kubernetes", "KubeCluster"),
        (ClusterType.SSH, "dask.distributed", "SSHCluster"),
    ],
)
def test_each_real_cluster_type(monkeypatch, ctype, modname, clsname):
    """Simulate presence of each optional package and ensure cluster is created."""
    fake_mod = fake_cluster_factory(clsname)
    monkeypatch.setitem(sys.modules, modname, fake_mod)

    ctx = DaskContext(
        cluster_type=ctype,
        cluster_config={"foo": "bar"},
        client_config={},
    )
    assert ctx._cluster == {"created_with": {"foo": "bar"}}


@pytest.mark.unit
@pytest.mark.parametrize(
    "ctype,modname",
    [
        (ClusterType.YARN, "dask_yarn"),
        (ClusterType.SLURM, "dask_jobqueue"),
        (ClusterType.LSF, "dask_jobqueue"),
        (ClusterType.SGE, "dask_jobqueue"),
        (ClusterType.PBS, "dask_jobqueue"),
        (ClusterType.KUBERNETES, "dask_kubernetes"),
        (ClusterType.SSH, "dask.distributed"),
    ],
)
def test_missing_optional_package(monkeypatch, ctype, modname):
    """Force ModuleNotFoundError to check PackageNotFoundError is raised."""

    def fake_import(name, *args, **kwargs):
        if name.split(".")[0] == modname.split(".")[0]:
            raise ModuleNotFoundError
        return real_import(name, *args, **kwargs)

    import builtins

    real_import = builtins.__import__
    monkeypatch.setattr(builtins, "__import__", fake_import)

    with pytest.raises(PackageNotFoundError):
        DaskContext(cluster_type=ctype, cluster_config={}, client_config={})


@pytest.mark.unit
def test_address_cluster_success():
    ctx = DaskContext(
        cluster_type=ClusterType.ADDRESS,
        client_config={"address": "tcp://scheduler:8786"},
    )
    # _setup_address_cluster doesn't create a cluster, just checks config
    assert ctx._cluster is None
    assert ctx._cluster_type == ClusterType.ADDRESS


@pytest.mark.unit
def test_address_cluster_missing_address():
    with pytest.raises(TriggeringConfigurationError):
        DaskContext(cluster_type=ClusterType.ADDRESS, client_config={})


@pytest.mark.unit
def test_none_cluster_promotes_to_address():
    """None cluster_type should call _setup_none_cluster and become ADDRESS."""
    ctx = DaskContext(
        cluster_type=None,
        client_config={"address": "tcp://scheduler:8786"},
    )
    assert ctx._cluster_type == ClusterType.ADDRESS
    assert ctx._cluster is None
