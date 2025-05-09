import time
from enum import Flag, auto
from typing import Any, List, Mapping

from eopf import EOLogging
from eopf.common.type_utils import format_bytes
from eopf.daskconfig import dask_utils


class ClusterState(Flag):
    RUNNING = auto()
    PAUSED = auto()
    STUCK_SPILL = auto()
    STUCK_PROCESSING = auto()
    FAILURES = auto()
    NO_WORKERS = auto()
    OFFLINE = auto()


class DaskClusterMonitor:

    def __init__(
        self,
        memory_threshold: int = 95,
        max_cpu_threshold: int = 95,
        idle_threshold: int = 5,
    ) -> None:
        self._logger = EOLogging().get_logger("eopf.daskconfig.dask_cluster_monitor")
        dask_client = dask_utils.get_distributed_client()
        if dask_client is None:
            self._logger.info("No distributed client found, nothing to monitor")
        self._dask_client = dask_client
        self._memory_threshold = memory_threshold
        self._max_cpu_threshold = max_cpu_threshold
        self._idle_threshold = idle_threshold

    def check(self) -> ClusterState:

        # if client is none, we are not in a dask env, exit
        if self._dask_client is None:
            return ClusterState.OFFLINE

        # if client is dead
        if self._dask_client.status != "running":
            self._logger.warning("Dask client is not in a running state !!!!")
            return ClusterState.OFFLINE

        snapshot = self._get_worker_snapshot()

        if len(snapshot) == 0:
            self._logger.warning("No workers found !!!!")
            return ClusterState.NO_WORKERS

        status = ClusterState.RUNNING
        # Check failures on scheduler
        failures = self._get_failures()
        if len(failures) != 0:
            self._logger.warning(f"Found error in tasks : {failures}")
            status |= ClusterState.FAILURES
        # Check paused workers
        paused = self._check_paused_workers(snapshot)
        if len(paused) == len(snapshot):
            self._logger.warning("All workers are paused !!!!")
            status |= ClusterState.PAUSED
        # Check stuck spilling
        stucks = self._check_stuck_spilling_workers(snapshot)
        if len(stucks) == len(snapshot):
            self._logger.warning("All workers are stucks !!!!")
            status |= ClusterState.STUCK_SPILL
        # Check high memory workers
        high_mem_workers = self._check_high_memory_usage(snapshot)
        if len(high_mem_workers) == len(snapshot):
            self._logger.warning("All workers are in high memory usage !!!!")
            status |= ClusterState.STUCK_PROCESSING

        # If anything overrides the normal run, you can unset RUNNING
        if status != ClusterState.RUNNING:
            status &= ~ClusterState.RUNNING
        return status

    def _get_failures(self) -> list[Any]:
        """
        Get the list of failed tasks from the scheduler

        warning : if someone else is using the same scheduler you'll also have their errors

        """
        if self._dask_client is not None:
            failed_task = self._dask_client.run_on_scheduler(
                lambda dask_scheduler: dask_scheduler.plugins["failure-monitor"].failed_tasks,
            )
            return failed_task
        return []

    def _get_worker_snapshot(self) -> Mapping[str, Any]:
        snapshot = {}

        if self._dask_client is not None:
            info = self._dask_client.scheduler_info().get("workers", {})
            for addr, stats in info.items():
                metrics = stats.get("metrics", {})
                spilled = metrics.get("spilled_bytes", {})
                snapshot[addr] = {
                    "spilled_memory_bytes": spilled.get("memory", 0),
                    "spilled_disk_bytes": spilled.get("disk", 0),
                    "cpu": metrics.get("cpu", 0.0) * 100.0,
                    "task_counts": stats.get("task_counts", {}),
                    "memory_ratio": metrics.get("memory", 1.0) * 100.0 / stats.get("memory_limit", 1.0),
                    "timestamp": time.time(),
                    "status": stats.get("status"),
                    "event_loop": metrics.get("event_loop_interval", 0),
                    "last_seen": stats.get("last_seen", time.time()),
                }
        return snapshot

    def _check_stuck_spilling_workers(self, snapshot: Mapping[str, Any]) -> List[str]:
        stucks = []

        for addr, stats in snapshot.items():
            spilled = stats["spilled_disk_bytes"]
            if spilled > 0 and stats["task_counts"].get("executing", 0) == 0 and stats["cpu"] < self._idle_threshold:
                self._logger.warning(f"Possible stuck spill: {addr} (spilled {format_bytes(spilled)})")
                stucks.append(addr)
        return stucks

    def _check_stuck_high_cpu_workers(self, snapshot: Mapping[str, Any]) -> List[str]:
        stucks = []

        for addr, stats in snapshot.items():
            cpu = stats["cpu"]
            if cpu > self._max_cpu_threshold and stats["task_counts"].get("executing", 0) == 0:
                self._logger.warning(f"Possible high cpu usage: {addr} (cpu {cpu})")
                stucks.append(addr)
        return stucks

    def _check_paused_workers(self, snapshot: Mapping[str, Any]) -> List[str]:
        paused = []
        for addr, stats in snapshot.items():
            if stats["status"] == "paused":
                paused.append(addr)
        return paused

    def _check_high_memory_usage(self, snapshot: Mapping[str, Any]) -> List[str]:
        highs = []
        for addr, stats in snapshot.items():
            mem_pct = stats.get("memory_ratio", 0)
            if mem_pct > self._memory_threshold:
                self._logger.warning(f"High memory usage: {addr} ({mem_pct:.1f}%)")
                highs.append(addr)
        return highs
