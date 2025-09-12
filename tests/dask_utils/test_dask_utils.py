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

import pytest

from eopf.common.file_utils import AnyPath
from eopf.dask_utils import ClusterType, DaskContext, dask_helpers
from eopf.dask_utils.dask_helpers import (
    get_distributed_client,
    is_distributed,
    is_worker_reachable,
)
from eopf.exceptions.errors import DaskClusterTimeout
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


@pytest.mark.unit
def test_not_enough_workers():
    with DaskContext(
        cluster_type=ClusterType.LOCAL,
        cluster_config={
            "memory_limit": "1GiB",
            "n_workers": 4,
            "threads_per_worker": 1,
            "processes": True,
        },
        client_config={"timeout": "320s"},
    ) as ctx:
        print(f"DASK Context : {ctx}")
        with pytest.raises(DaskClusterTimeout):
            dask_helpers.wait_for_workers(10, 4)
        dask_helpers.wait_for_workers(1, 4)
