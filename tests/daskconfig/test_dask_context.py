import os
import socket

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


def find_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("", 0))
        return s.getsockname()[1]


@pytest.mark.unit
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
            "image": "registry.eopf.copernicus.eu/cpm/eopf-cpm:latest",
            "worker_memory": 4,
            "n_workers": 8,
            "connect_timeout": 60,
        },
        client_config={"timeout": "320s"},
    ) as ctx:
        print(f"DASK Context : {ctx}")
