#
# Copyright (C) 2026 CS Group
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
"""
dask_helpers.py

Dask computation tools

"""

from __future__ import annotations

import gc
import logging
import math
import re
import time
from asyncio import CancelledError
from typing import TYPE_CHECKING, Any, Callable, Optional

from eopf.common.file_utils import AnyPath
from eopf.common.type_utils import module_available
from eopf.config.config import EOConfiguration
from eopf.exceptions.errors import DaskClusterTimeout, DaskComputingError

if TYPE_CHECKING:
    from distributed import Client, Future

EOConfiguration().register_requested_parameter(
    "dask_utils__timeout",
    1800,
    True,
    description="Default timeout on a submitted task",
)

EOConfiguration().register_requested_parameter(
    "dask_utils__retries",
    3,
    True,
    description="Default number of retries",
)

DoneCallback = Callable[[Any], Any]
COMPUTATION_INTERRUPT_EVENT_NAME = "eopf-cpm-computation-interrupted"


class ImmediateFuture:
    """Simulates a Dask Future when no distributed client exists."""

    def __init__(self, value: Any = None, exc: BaseException | None = None) -> None:
        self.value = value
        self._exc = exc

    def result(self, timeout: float | None = None) -> Any:
        if self._exc is not None:
            raise self._exc
        return self.value

    def done(self) -> bool:
        return True

    def cancel(self) -> bool:
        return False

    def exception(self, timeout: float | None = None) -> BaseException | None:
        return self._exc

    def add_done_callback(self, fn: DoneCallback) -> None:
        fn(self)

    def __repr__(self) -> str:
        if self._exc is not None:
            return f"FutureLike(error={self._exc!r})"
        return f"FutureLike({self.value!r})"


def compute(
    collection: Any,
    *,
    priority: int = 0,
    retries: int | None = None,
    **kwargs: Any,
) -> list[ImmediateFuture | "Future[Any]"]:
    """
    Custom compute function that checks if a Dask client is available.
    If a client is available, it uses client.compute.
    Otherwise, it falls back to dask.compute and provides Future-like objects.
    """
    logger = logging.getLogger("eopf.dask_utils.dask_utils")
    items = collection if isinstance(collection, (list, tuple)) else [collection]
    client = get_distributed_client()

    if retries is None:
        retries = EOConfiguration()["dask_utils__retries"]

    if client is None:
        logger.debug("Computing without client")
        if module_available("dask"):
            import dask

            return [ImmediateFuture(v) for v in dask.compute(*items, **kwargs)]
        return [ImmediateFuture(v) for v in items]

    logger.debug(f"Computing using client {id(client)}")
    logger.debug(f"Sending {items} to the client with priority {priority}")
    return client.compute(
        items,
        priority=priority,
        retries=retries,
        **kwargs,
    )


def wait_and_get_results(
    futures: list[ImmediateFuture | "Future[Any]"],
    cancel_at_first_error: Optional[bool] = True,
    **kwargs: Any,
) -> list[Any]:
    """
    Function to wait on the futures list and return the results.
    Order is kept.
    FutureLike objects are accepted

    """

    indexed_futures = dict(
        enumerate(futures),
    )  # Store index-future mapping to return the results in the same order as input
    results = [None] * len(futures)  # Pre-allocate results list
    real_futures: dict[int, "Future[Any]"] = {i: f for i, f in indexed_futures.items() if _is_distributed_future(f)}
    fake_futures = {i: f for i, f in indexed_futures.items() if isinstance(f, ImmediateFuture)}
    # No real found
    if len(real_futures) != 0:
        client = get_distributed_client()
        if client is None:
            raise DaskComputingError("Dask future computation requested but no Client available !!!!")
        _wait_and_get_results_dask(client, real_futures, results, cancel_at_first_error, **kwargs)

    # Process FakeFutures (already done in essence)
    for index, future in fake_futures.items():
        results[index] = future.result()
        gc.collect()

    return results  # Returns results in correct order


def _wait_and_get_results_dask(
    client: "Client",
    real_futures: dict[int, "Future[Any]"],
    results: list[Any],
    cancel_at_first_error: Optional[bool] = True,
    **kwargs: Any,
) -> None:
    """
    Wait and get result on real dask futures

    Parameters
    ----------
    real_futures : dict[idx, futures] index is kept to return results in the same order as input
    results : results to fill
    cancel_at_first_error : Cancel everything at first error
    kwargs : Any kwars ( timeout etc)

    Returns
    -------
    None as results is filled
    """
    logger = logging.getLogger("eopf.daskconfig.dask_utils.wait_and_get")
    has_failure = False

    # Process real Dask Futures as they complete
    timeout = kwargs.pop("timeout", EOConfiguration()["dask_utils__timeout"])
    from distributed import as_completed

    for future in as_completed(real_futures.values(), timeout=timeout):
        try:
            index = next(i for i, f in real_futures.items() if f == future)  # Find correct index
            try:
                results[index] = future.result()
                del real_futures[index]
            except CancelledError as e:
                logger.warning(f"Task {future} has been cancelled : {e}")
                has_failure = True
            except TimeoutError as e:
                logger.warning(f"Task {future} is in timeout : {e}")
                has_failure = True
            except Exception as e:
                logger.warning(f"Task {future} is in error : {e}")
                if cancel_at_first_error:
                    client.cancel(real_futures)
                has_failure = True
        except StopIteration as e:
            raise DaskComputingError(f"Can't find {future} in the list of real_futures") from e
    gc.collect()
    if has_failure:
        raise DaskComputingError(f"Error occurred during dask computation on {real_futures}")


def cancel_futures(
    futures: list[ImmediateFuture | "Future[Any]"],
    **kwargs: Any,
) -> None:
    """
    Function to cancel the futures list and return the results.
    Order is kept.
    FutureLike objects are accepted

    """

    indexed_futures = dict(enumerate(futures))  # Store index-future mapping
    real_futures = {i: f for i, f in indexed_futures.items() if _is_distributed_future(f)}

    # Process real Dask Futures as they complete
    if len(real_futures) != 0:
        client = get_distributed_client()
        if client is not None:
            client.cancel(real_futures, force=kwargs.get("force", False))
        else:
            raise DaskComputingError("Dask future cancellation requested but no Client available !!!!")

        gc.collect()


def scatter(data: Any, **kwargs: Any) -> Any:
    """
    Generalized scatter function
    works also in case no distributed client is available

    Parameters
    ----------
    data
    kwargs

    Returns
    -------

    """
    logger = logging.getLogger("eopf.dask_utils.dask_utils")
    client = get_distributed_client()

    if client is not None:
        logger.debug(f"scattering on client client {id(client)} with options : {kwargs}")
        timeout = kwargs.pop("timeout", EOConfiguration()["dask_utils__timeout"])
        return client.scatter(data, timeout=timeout, **kwargs)
    # No client, can't future the data
    logger.debug("No client in scatter : returning data itself ")
    return data


def get_distributed_client() -> "Client | None":
    """
    Get the client, None if not available or no longer connected.
    """
    if not module_available("distributed"):
        return None

    from distributed import get_client

    try:
        client = get_client()
    except ValueError:
        client = None
    if client is not None and (client.status != "running" or client.scheduler is None):
        return None
    return client


def get_computation_interrupt_event() -> Any | None:
    """Return the shared distributed interrupt event, or None without an active client."""
    client = get_distributed_client()
    if client is None:
        return None

    from distributed import Event

    return Event(COMPUTATION_INTERRUPT_EVENT_NAME, client=client)


def clear_computation_interrupt() -> bool:
    """Clear the shared interrupt event before starting a new computation."""
    event = get_computation_interrupt_event()
    if event is None:
        return False
    event.clear()
    return True


def signal_computation_interrupt() -> bool:
    """Signal running distributed tasks that the current computation should stop."""
    event = get_computation_interrupt_event()
    if event is None:
        return False
    event.set()
    return True


def computation_interrupted(event: Any | str | None = None) -> bool:
    """Return whether the shared interrupt event is set."""
    if isinstance(event, str):
        if not module_available("distributed"):
            return False
        from distributed import Event

        event = Event(event)
    elif event is None:
        event = get_computation_interrupt_event()
    if event is None:
        return False
    try:
        return bool(event.is_set())
    except RuntimeError:
        return False


def _is_distributed_future(value: Any) -> bool:
    if not module_available("distributed"):
        return False

    from distributed import Future

    return isinstance(value, Future)


def is_distributed() -> bool:
    """
    Get the distributed status
    Returns True only if a distributed client is available and un running status

    """
    logger = logging.getLogger("eopf.dask_utils.dask_utils")
    client = get_distributed_client()

    if client is not None and client.status == "running":
        logger.debug(f"Distributed client detected : {id(client)}")
        return True

    # No client, can't future the data
    logger.debug("No distributed running client detected")
    return False


def is_worker_reachable(a_path: AnyPath) -> bool:
    """
    Test if an AnyPath is reachable from the workers
    This is primarily to test if it is a shared folder or an S3 folder

    warning ; Do this test after creating the daskcontext/client or it will only test local access to the path

    Parameters
    ----------
    a_path: AnyPath
        AnyPath to test access to

    Returns
    ----------
    bool : reachable or not


    """
    logger = logging.getLogger("eopf.dask_utils.dask_utils")
    if is_distributed():
        client = get_distributed_client()
        if client is not None:
            global_result = True
            results = client.run(a_path.exists)
            for worker, is_reachable in results.items():
                if is_reachable:
                    logger.debug(f"Path {a_path} reachable for {worker}")
                else:
                    global_result = False
                    logger.debug(f"Path {a_path} NOT reachable for {worker}")
            return global_result
        return a_path.exists()
    return a_path.exists()


def wait_for_workers(minimum_workers: int = 1, timeout: int = 60) -> None:
    """

    Parameters
    ----------
    minimum_workers : minimum number of worker to wait for
    timeout : timeout to wait for these workers to be available

    Returns
    -------
    None

    Raises
    ------
    DaskClusterTimeout :  when timeout is reached


    """
    if minimum_workers == 0:
        return
    if is_distributed() and (client := get_distributed_client()) is not None:
        start = time.time()
        while True:
            n_workers = len(client.scheduler_info().get("workers", {}))
            if n_workers >= minimum_workers:
                return
            if time.time() - start > timeout:
                raise DaskClusterTimeout(f"Cluster {client.cluster}, Timed out waiting for {minimum_workers} workers.")
            time.sleep(5)


def memory_to_mb(memory_str: str) -> float:
    """
    Convertit une string (ex: '8GiB', '500MB', '1024kb') en MB.
    Supporte KB, MB, GB, KiB, MiB, GiB (case insensitive).
    """

    pattern = re.match(r"^\s*([\d.]+)\s*([a-zA-Z]+)\s*$", memory_str)
    if not pattern:
        raise ValueError(f"invalid format: {memory_str}")

    value = float(pattern.group(1))
    unit = pattern.group(2).lower()

    conversion = {
        "b": 1 / (1024 * 1024),
        "kb": 1 / 1024,
        "kib": 1 / 1024,
        "mb": 1,
        "mib": 1,
        "gb": 1024,
        "gib": 1024,
        "tb": 1024 * 1024,
        "tib": 1024 * 1024,
    }

    if unit not in conversion:
        raise ValueError(f"Unité inconnue: {unit}")

    return value * conversion[unit]


def estimate_limit_from_dask_conf() -> tuple[float, float, float, int]:
    conf = EOConfiguration()
    memory_limit = conf.get("dask_context__cluster_config__memory_limit", throws=True)
    if memory_limit is None:
        raise ValueError("memory_limit is not set")
    memory_limit = memory_to_mb(memory_limit)

    threads_per_worker = conf.get("dask_context__cluster_config__threads_per_worker", throws=True)
    if threads_per_worker is None:
        raise ValueError("threads_per_worker is not set")
    try:
        threads_per_worker = int(threads_per_worker)
    except (TypeError, ValueError) as exc:
        raise ValueError("threads_per_worker must be an integer") from exc

    n_workers = conf.get("dask_context__cluster_config__n_workers", throws=True)
    if n_workers is None:
        raise ValueError("n_workers is not set")
    try:
        n_workers = int(n_workers)
    except (TypeError, ValueError) as exc:
        raise ValueError("n_workers must be an integer") from exc

    cluster_memory_limit_mb = memory_limit * n_workers
    min_array_size = estimate_min_array_size_mb(n_workers, threads_per_worker)
    min_chunk_size = estimate_min_chunk_size_mb(memory_limit, threads_per_worker)
    max_chunk_size = estimate_maximal_chunk_size(memory_limit, threads_per_worker)
    max_node = estimate_max_workers(
        memory_limit,
        threads_per_worker,
        (max_chunk_size - min_chunk_size) * 0.5,
        cluster_memory_limit_mb=cluster_memory_limit_mb,
        n_workers=n_workers,
    )
    logger = logging.getLogger("eopf.dask_utils.dask_utils")
    logger.info(f"Cluster_memory_limit_mb: {cluster_memory_limit_mb}")
    logger.info(f"Number workers: {n_workers}")
    logger.info(f"Min_chunk_size: {min_chunk_size}")
    logger.info(f"Max_chunk_size: {max_chunk_size}")
    logger.info(f"Max dask nodes: {max_node}")
    return min_array_size, min_chunk_size, max_chunk_size, max_node


def estimate_maximal_chunk_size(memory_limit: float, threads_per_worker: int) -> float:
    """
    estimate chunk maximal size in Megabit from the dask configuration
    """
    usable = memory_limit * 0.6
    per_task = usable / threads_per_worker
    return per_task * 0.2  # chunk target (20%)


def estimate_min_chunk_size_mb(memory_limit: float, threads_per_worker: int) -> float:
    """
    Estimate minimal chunk size from dask configuratioon parameters (→ overhead scheduler)
    """
    # operational memory (~60%)
    usable_mb = memory_limit * 0.6

    # memory per task
    mem_per_task = usable_mb / threads_per_worker

    # minimal chunk (~2–5% mem_per_task)
    min_chunk = mem_per_task * 0.02

    # absolute limit size 10 MB
    return max(min_chunk, 100)


def estimate_min_array_size_mb(n_workers: int, threads_per_worker: int) -> float:
    """
    Estimate minimal size of array to Dask efficiency
    (otherwise overhead > computation)
    """
    total_workers_slots = n_workers * threads_per_worker

    # rule : > 10 task per slot
    target_chunks = total_workers_slots * 10

    # minimal chunk ≈ 50 MB
    min_chunk_mb = 100

    return target_chunks * min_chunk_mb


def estimate_max_workers(
    memory_limit: float,
    threads_per_worker: int,
    chunk_size_mb: float,
    memory_overhead_mb: float = 512,
    safety_factor: float = 0.6,
    cluster_memory_limit_mb: float | None = None,
    n_workers: int | None = None,
) -> int:
    """
    Estimate a reasonable upper bound for the number of workers.

    memory_limit is treated as the memory available per worker. If
    cluster_memory_limit_mb is provided, the total cluster memory is used
    to cap the maximum number of workers.
    """
    if memory_limit <= 0:
        raise ValueError("memory_limit must be strictly positive")
    if threads_per_worker <= 0:
        raise ValueError("threads_per_worker must be strictly positive")
    if chunk_size_mb <= 0:
        raise ValueError("chunk_size_mb must be strictly positive")
    if n_workers is not None and n_workers <= 0:
        raise ValueError("n_workers must be strictly positive")

    chunk_mb = max(chunk_size_mb, 1.0)
    per_worker_memory_requirement = max(
        (threads_per_worker * chunk_mb) * 1.5 + memory_overhead_mb,
        1.0,
    )

    if cluster_memory_limit_mb is not None and cluster_memory_limit_mb > 0:
        cluster_usable_mb = max(cluster_memory_limit_mb * safety_factor, 1.0)
        max_workers_from_cluster = math.floor(cluster_usable_mb / per_worker_memory_requirement)
    else:
        max_workers_from_cluster = math.floor((memory_limit * safety_factor) / per_worker_memory_requirement)

    if n_workers is not None:
        max_workers_from_cluster = min(max_workers_from_cluster, n_workers)

    return max(int(max_workers_from_cluster), 1)
