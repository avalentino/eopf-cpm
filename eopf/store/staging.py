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

"""Shared helpers for local staging before final product upload."""

from dataclasses import dataclass
from logging import Logger
from pathlib import Path
from typing import TYPE_CHECKING, Any

import psutil

if TYPE_CHECKING:
    from distributed import Client

from eopf.common.type_utils import module_available
from eopf.config import EOConfiguration
from eopf.exceptions.errors import EONoRegisteredWriterError
from eopf.store.constants import ZARR_EXTENSIONS
from eopf.store.writer_registry import EOWriterRegistry

SUBDATATREE_WRITER_BY_ENGINE = {
    "cpm_zarr": "cpm_zarr_subdatatree",
    "cpm_fast_zarr": "cpm_fast_zarr_subdatatree",
}


@dataclass(frozen=True)
class StagedLocalWrite:
    """
    Prepared inputs for writing a product to a local staging path.

    Attributes
    ----------
    eo_data
        Product object to pass to the writer. With a remote Dask client this may
        already be computed on the driver, unless a sub-DataTree writer is used.
    engine
        Writer engine to use for the local staged write. This can differ from
        the requested final engine when a Zarr sub-DataTree writer is selected.
    writer_kwargs
        Writer keyword arguments safe for a local path. Remote storage options
        are removed, and asynchronous writers are forced to complete the
        local write.
    uses_subdatatree_writer
        Whether the selected engine is a paired sub-DataTree writer.
    """

    eo_data: Any
    engine: str | None
    writer_kwargs: dict[str, Any]
    uses_subdatatree_writer: bool


def prepare_staged_local_write(
    *,
    eo_data: Any,
    engine: str | None,
    product_path: str | Path,
    writer_kwargs: dict[str, Any],
    has_remote_client: bool,
    memory_fit_safety_ratio_config: str,
    default_memory_fit_safety_ratio: float,
    operation_name: str,
    logger: Logger,
) -> StagedLocalWrite:
    """
    Prepare a product write to a local staging path.

    This centralizes the behavior shared by ``convert`` target staging and
    triggering S3 output staging. If the active Dask client is local, the
    product can be written directly to the local staging path. If the client is
    remote, workers may not see that local path, so non-sub-DataTree writes must
    first materialize the product on the driver. Large Zarr outputs can avoid
    that driver materialization when a paired sub-DataTree writer is available.

    Parameters
    ----------
    eo_data
        Product to write. It must expose ``cpm.datasize()`` and, for remote
        non-sub-DataTree writes, ``compute()``.
    engine
        Requested writer engine, or ``None`` to infer the writer from
        ``product_path``.
    product_path
        Final product path. It is used only to infer the writer and to produce
        diagnostics; callers still write to their own local staging path.
    writer_kwargs
        Original writer keyword arguments from the caller.
    has_remote_client
        Whether the active Dask client uses a scheduler whose workers should be
        treated as unable to access the local staging path.
    memory_fit_safety_ratio_config
        EOConfiguration key storing the fraction of available driver memory a
        staged product may use before driver materialization is rejected.
    default_memory_fit_safety_ratio
        Default memory safety ratio when the configuration key is unset.
    operation_name
        Human-readable operation name used in error messages.
    logger
        Logger used for staging decisions.

    Raises
    ------
    ValueError
        If the configured memory safety ratio is not positive, or if a remote
        Dask write would need to materialize a product that does not fit in
        driver memory and no sub-DataTree writer can be used.
    """

    local_writer_kwargs = _local_writer_kwargs(writer_kwargs)
    if not has_remote_client:
        return StagedLocalWrite(
            eo_data=eo_data,
            engine=engine,
            writer_kwargs=local_writer_kwargs,
            uses_subdatatree_writer=False,
        )

    return _prepare_remote_staged_local_write(
        eo_data=eo_data,
        engine=engine,
        product_path=product_path,
        writer_kwargs=local_writer_kwargs,
        memory_fit_safety_ratio_config=memory_fit_safety_ratio_config,
        default_memory_fit_safety_ratio=default_memory_fit_safety_ratio,
        operation_name=operation_name,
        logger=logger,
    )


def _local_writer_kwargs(writer_kwargs: dict[str, Any]) -> dict[str, Any]:
    """Remove options that belong to the final remote target, not the local staging path.

    ``use_obstore`` only applies to the final S3 upload, so it is not forwarded to the local writer.
    """
    return {k: v for k, v in writer_kwargs.items() if k not in {"engine", "storage_options", "use_obstore"}}


def _prepare_remote_staged_local_write(
    *,
    eo_data: Any,
    engine: str | None,
    product_path: str | Path,
    writer_kwargs: dict[str, Any],
    memory_fit_safety_ratio_config: str,
    default_memory_fit_safety_ratio: float,
    operation_name: str,
    logger: Logger,
) -> StagedLocalWrite:
    """Prepare a local staged write when remote Dask workers cannot write the local path."""
    writer_kwargs = dict(writer_kwargs)
    estimated_nbytes = eo_data.cpm.datasize()
    fits_available_memory = _fits_available_memory(
        estimated_nbytes=estimated_nbytes,
        memory_fit_safety_ratio_config=memory_fit_safety_ratio_config,
        default_memory_fit_safety_ratio=default_memory_fit_safety_ratio,
        logger=logger,
    )
    subdatatree_engine = _subdatatree_engine_for_large_zarr_output(
        engine=engine,
        product_path=product_path,
        fits_available_memory=fits_available_memory,
    )

    writer_cls = (
        EOWriterRegistry.get_by_name(engine) if engine is not None else EOWriterRegistry.get_by_target(product_path)
    )

    if getattr(writer_cls, "SUPPORTS_ASYNC_WRITE", False):
        writer_kwargs["compute"] = True

    if subdatatree_engine is not None:
        logger.info(
            "Using %s for staged output %s",
            subdatatree_engine,
            product_path,
        )
        return StagedLocalWrite(
            eo_data=eo_data,
            engine=subdatatree_engine,
            writer_kwargs=writer_kwargs,
            uses_subdatatree_writer=True,
        )

    if not fits_available_memory:
        raise ValueError(
            f"{operation_name} with a remote Dask client must materialize outputs without a sub-DataTree "
            f"writer on the driver before writing the local staging path, but product size {estimated_nbytes} "
            f"bytes exceeds {memory_fit_safety_ratio_config} of available driver memory. "
            "Use a Zarr output with a sub-DataTree writer, use a local/shared-filesystem Dask setup, "
            "or increase the memory safety ratio if the driver can hold the product.",
        )

    logger.info("Computing product on the driver before staged local write for %s", product_path)
    return StagedLocalWrite(
        eo_data=eo_data.compute(),
        engine=engine,
        writer_kwargs=writer_kwargs,
        uses_subdatatree_writer=False,
    )


def _fits_available_memory(
    *,
    estimated_nbytes: int,
    memory_fit_safety_ratio_config: str,
    default_memory_fit_safety_ratio: float,
    logger: Logger,
) -> bool:
    """Check the staged product size against the configured driver-memory safety margin."""
    ratio = _memory_fit_safety_ratio(
        memory_fit_safety_ratio_config=memory_fit_safety_ratio_config,
        default_memory_fit_safety_ratio=default_memory_fit_safety_ratio,
    )
    free_ram_scheduler = free_ram_distributed_client(logger)
    client_memory = psutil.virtual_memory()
    if free_ram_scheduler is None:
        free_ram_client = client_memory.available
        logger.info("Scheduler available memory is unavailable; estimating from client memory only")
        threshold = free_ram_client * ratio
    else:
        free_ram_client = client_memory.free
        threshold = min(free_ram_scheduler, free_ram_client) * ratio

    logger.info("Available ram scheduler: %s", _bytes_to_gb_str(free_ram_scheduler))
    logger.info("Available ram client: %s", _bytes_to_gb_str(free_ram_client))
    logger.info("Dataset size: %s", _bytes_to_gb_str(estimated_nbytes))
    logger.info("Threshold: %s", _bytes_to_gb_str(threshold))

    return estimated_nbytes <= threshold


def _bytes_to_gb_str(value: Any) -> str:
    """Format a byte count as GB, or return the raw value if it is not numeric."""
    try:
        return f"{float(value) / 1024**3:.2f} GB"
    except (TypeError, ValueError):
        return str(value)


def free_ram_distributed_client(logger: Logger) -> int | None:
    """Return available scheduler memory in bytes, or None if it cannot be determined."""
    client = get_distributed_client()
    if client is None:
        return None

    def read_available_memory(*args: Any) -> int:
        _scheduler = args[0] if args else None

        with open("/proc/meminfo", encoding="ascii") as meminfo:
            available_line = next(line for line in meminfo if line.startswith("MemAvailable:"))
        host_available = int(available_line.split()[1]) * 1024

        try:
            with open("/sys/fs/cgroup/memory.max", encoding="ascii") as memory_max:
                limit = int(memory_max.read().strip())
            with open("/sys/fs/cgroup/memory.current", encoding="ascii") as memory_current:
                current = int(memory_current.read().strip())
            if limit != "max":
                return min(host_available, max(0, int(limit) - current))
        except (OSError, ValueError):
            pass

        return host_available

    try:
        return client.run_on_scheduler(read_available_memory)
    except Exception:
        logger.warning("Unable to read available memory on the Dask scheduler", exc_info=True)
        return None


def max_ram_distributed_client() -> int:
    """Return whether the active Dask client is attached to a non-local scheduler."""
    client = get_distributed_client()
    if client is None:
        return False
    stats = client.run_on_scheduler(lambda dask_scheduler: open("/sys/fs/cgroup/memory.max").read())
    return int(int(stats) / 1024**3)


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


def _memory_fit_safety_ratio(
    *,
    memory_fit_safety_ratio_config: str,
    default_memory_fit_safety_ratio: float,
) -> float:
    """Read and validate the configured memory safety ratio used for remote-Dask staging."""
    configured_ratio = EOConfiguration().get(
        memory_fit_safety_ratio_config,
        default_memory_fit_safety_ratio,
    )
    ratio = float(configured_ratio) if configured_ratio is not None else default_memory_fit_safety_ratio
    if ratio <= 0:
        raise ValueError(f"{memory_fit_safety_ratio_config} must be greater than 0")
    return ratio


def _subdatatree_engine_for_large_zarr_output(
    *,
    engine: str | None,
    product_path: str | Path,
    fits_available_memory: bool,
) -> str | None:
    """Return a paired sub-DataTree writer when a large Zarr output can avoid driver materialization."""
    if fits_available_memory:
        return None

    writer_cls = (
        EOWriterRegistry.get_by_name(engine) if engine is not None else EOWriterRegistry.get_by_target(product_path)
    )
    if not any(extension in ZARR_EXTENSIONS for extension in writer_cls.EXTENSIONS):
        return None

    if engine in SUBDATATREE_WRITER_BY_ENGINE.values():
        return engine

    try:
        subdatatree_engine = SUBDATATREE_WRITER_BY_ENGINE["cpm_zarr" if engine is None else engine]
        EOWriterRegistry.get_by_name(subdatatree_engine)
    except (KeyError, ValueError, EONoRegisteredWriterError):
        return None
    return subdatatree_engine
