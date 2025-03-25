import os

import pytest

from eopf.common.file_utils import AnyPath
from eopf.daskconfig import ClusterType, DaskContext
from eopf.daskconfig.dask_utils import (
    get_distributed_client,
    is_distributed,
    is_worker_reachable,
)
from tests.data_retrieval import (
    S3_OUTPUT_CONFIG_REAL,
    S3_OUTPUT_TEST_DATA_PATH,
    S3_OUTPUT_TEST_DATA_PROTOCOL,
)


@pytest.mark.unit
def test_get_distributed_client():
    assert get_distributed_client() is None

    with DaskContext(
        cluster_type=ClusterType.LOCAL,
        cluster_config={
            "n_workers": 1,
            "threads_per_worker": 1,
        },
    ) as ctx:  # noqa
        assert get_distributed_client() is not None

    assert get_distributed_client() is None


@pytest.mark.unit
def test_is_distributed():
    assert not is_distributed()

    with DaskContext(
        cluster_type=ClusterType.LOCAL,
        cluster_config={
            "n_workers": 1,
            "threads_per_worker": 1,
        },
    ) as ctx:  # noqa
        assert is_distributed()

    assert not is_distributed()


@pytest.mark.unit
def test_is_worker_reachable(EMBEDED_TEST_DATA_FOLDER):
    trigger_filename = "trigger.yaml"
    path_obj = AnyPath(os.path.join(EMBEDED_TEST_DATA_FOLDER, "triggering", trigger_filename))
    assert is_worker_reachable(path_obj)

    with DaskContext(
        cluster_type=ClusterType.LOCAL,
        cluster_config={
            "n_workers": 4,
            "processes": True,
            "threads_per_worker": 1,
        },
    ) as ctx:  # noqa
        assert is_worker_reachable(path_obj)


@pytest.mark.unit
def test_is_not_worker_reachable(EMBEDED_TEST_DATA_FOLDER):
    trigger_filename = "trigger-false.yaml"
    path_obj = AnyPath(os.path.join(EMBEDED_TEST_DATA_FOLDER, "triggering", trigger_filename))
    assert not is_worker_reachable(path_obj)

    with DaskContext(
        cluster_type=ClusterType.LOCAL,
        cluster_config={
            "n_workers": 4,
            "processes": True,
            "threads_per_worker": 1,
        },
    ) as ctx:  # noqa
        assert not is_worker_reachable(path_obj)


@pytest.mark.unit
@pytest.mark.real_s3
def test_is_worker_reachable_s3(EMBEDED_TEST_DATA_FOLDER):
    path_obj = AnyPath(f"{S3_OUTPUT_TEST_DATA_PROTOCOL}://{S3_OUTPUT_TEST_DATA_PATH}/", **S3_OUTPUT_CONFIG_REAL)
    assert is_worker_reachable(path_obj)

    with DaskContext(
        cluster_type=ClusterType.LOCAL,
        cluster_config={
            "n_workers": 4,
            "processes": True,
            "threads_per_worker": 1,
        },
    ) as ctx:  # noqa
        assert is_worker_reachable(path_obj)


@pytest.mark.unit
@pytest.mark.real_s3
def test_is_not_worker_reachable_s3(EMBEDED_TEST_DATA_FOLDER):
    path_obj = AnyPath(f"{S3_OUTPUT_TEST_DATA_PROTOCOL}://{S3_OUTPUT_TEST_DATA_PATH}/foobar", **S3_OUTPUT_CONFIG_REAL)
    assert not is_worker_reachable(path_obj)

    with DaskContext(
        cluster_type=ClusterType.LOCAL,
        cluster_config={
            "n_workers": 4,
            "processes": True,
            "threads_per_worker": 1,
        },
    ) as ctx:  # noqa
        assert not is_worker_reachable(path_obj)
