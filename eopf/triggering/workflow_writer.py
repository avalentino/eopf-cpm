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

"""Write workflow products and normalize synchronous or delayed write jobs."""

from __future__ import annotations

import logging
import socket
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import psutil

from eopf import EOConfiguration
from eopf.common.file_utils import AnyPath, join_uri, resolve_storage_options_from_secrets
from eopf.common.temp_utils import EOLocalTemporaryFolder
from eopf.common.type_utils import module_available, require_dask
from eopf.common.types import ImmediateJob, Job
from eopf.computing.types import DataType, is_iterable
from eopf.dask_utils.dask_helpers import get_distributed_client
from eopf.exceptions.errors import EONoRegisteredWriterError, EOStoreProductAlreadyExistsError, TriggerInvalidWorkflow
from eopf.qualitycontrol.eo_qc_processor import EOQCProcessor
from eopf.store.constants import ZARR_EXTENSIONS
from eopf.store.writer_dispatcher import get_writer_by_name
from eopf.store.writer_registry import EOWriterRegistry
from eopf.triggering.interfaces import PathType
from eopf.triggering.workflow_types import OutputWriteStatus

logger = logging.getLogger(__name__)
S3_PROTOCOL_PREFIX = "s3://"
DEFAULT_STAGE_S3_MEMORY_FIT_SAFETY_RATIO = 0.25
STAGE_S3_MEMORY_FIT_SAFETY_RATIO_CONFIG = "triggering__stage_s3_memory_fit_safety_ratio"
SUBDATATREE_WRITER_BY_ENGINE = {
    "cpm_zarr": "cpm_zarr_subdatatree",
    "fast_zarr": "fast_zarr_subdatatree",
}

EOConfiguration().register_requested_parameter(
    "triggering__stage_s3_outputs",
    False,
    description="Experimental: write S3 workflow outputs through a local temporary product before uploading",
)
EOConfiguration().register_requested_parameter(
    "triggering__stage_s3_outputs_min_size",
    0,
    description="Minimum product logical size in bytes required before using experimental S3 output staging",
)
EOConfiguration().register_requested_parameter(
    STAGE_S3_MEMORY_FIT_SAFETY_RATIO_CONFIG,
    DEFAULT_STAGE_S3_MEMORY_FIT_SAFETY_RATIO,
    description=(
        "Fraction of available runner memory a staged S3 Zarr output may use before switching to "
        "the experimental sub-DataTree writer"
    ),
)
EOConfiguration().register_requested_parameter(
    "triggering__stage_s3_upload_workers",
    8,
    description="Maximum parallel file uploads used when copying an experimental staged S3 directory output",
)
EOConfiguration().register_requested_parameter(
    "triggering__stage_s3_upload_options",
    None,
    param_is_optional=True,
    description="Extra keyword arguments forwarded to fsspec when uploading experimental staged S3 outputs",
)
EOConfiguration().register_requested_parameter(
    "triggering__stage_s3_temporary_prefix",
    False,
    description=(
        "Experimental: upload staged S3 workflow outputs to a temporary prefix before copying to the final prefix"
    ),
)


def _is_dask_delayed(value: object) -> bool:
    """Return whether ``value`` is a Dask delayed object without requiring Dask."""
    if not module_available("dask"):
        return False

    from dask.delayed import Delayed

    return isinstance(value, Delayed)


def _compute_dask_collection(collection: Any) -> list[Any]:
    """Submit or compute one Dask collection and return future-like jobs."""
    require_dask("Dask write result computation")

    if module_available("distributed"):
        from distributed import get_client

        try:
            client = get_client()
        except ValueError:
            client = None
        if client is not None:
            return client.compute([collection])

    import dask

    return [ImmediateJob(result=value) for value in dask.compute(collection)]


@dataclass
class DaskWriteJob(Job):
    """Job wrapper for one or more Dask futures produced by write operations."""

    futures: list[Any]

    def done(self) -> bool:
        """Return whether all tracked Dask futures are complete."""
        return all(f.done() for f in self.futures)

    def result(self, timeout: float | None = None) -> Any:
        """Return the results from all tracked futures and clear them."""
        if self.futures:
            res = [future.result(timeout=timeout) for future in self.futures]
            self.futures.clear()
            return res
        return None

    def exception(self, timeout: float | None = None) -> BaseException | None:
        """Return the first exception from the tracked futures, if any."""
        for future in self.futures:
            exc = future.exception(timeout=timeout)
            if exc is not None:
                return exc
        return None

    def cancel(self) -> bool:
        """Cancel all tracked futures and return whether anything was cancelled."""
        if self.futures:
            for future in self.futures:
                future.cancel()
            self.futures.clear()
            return True
        return False


class ProductWriter:
    """Write workflow products and return their asynchronous write status."""

    def write(
        self,
        eo_data: DataType,
        *,
        eoqc_processor: EOQCProcessor,
        engine: str | None = None,
        writer_params: dict[str, Any],
        reopen_params: dict[str, Any] | None,
        output_id: str,
        output_type: PathType,
        output_path: str,
        apply_eoqc: bool,
    ) -> OutputWriteStatus:
        """Write one product and return a status object used for later flushing.

        Parameters
        ----------
        eo_data
            Product tree to write.
        eoqc_processor
            Quality-control processor applied before writing when requested.
        engine
            Writer engine name.
        writer_params
            Keyword arguments forwarded to ``write_datatree``.
        reopen_params
            Explicit reader parameters to use when this output is consumed later.
        output_id
            Payload output id associated with the written product.
        output_type
            Output path interpretation from the payload.
        output_path
            Target output path or containing folder.
        apply_eoqc
            Whether EOQC checks must run before writing.

        Returns
        -------
        OutputWriteStatus
            Write metadata and pending job handle.
        """
        product_name = getattr(eo_data, "name", None)
        logger.debug(
            f"In single product write {output_id} of type {output_type} in {output_path} "
            f"with param {writer_params}: {product_name}",
        )

        product_path = self.resolve_output_product_name_and_path(
            eo_product=eo_data,
            output_path=output_path,
            output_type=output_type,
            engine=engine,
        )
        writer_params = writer_params if writer_params is not None else {}
        logger.info(
            f"Writing Datatree {product_name} to {product_path} with params {writer_params}",
        )
        if EOConfiguration().has_value("dask__export_graphs"):
            folder = Path(EOConfiguration().dask__export_graphs)
            logger.debug(f"EOVariables Dask graphs export requested in {folder}")
            folder.mkdir(exist_ok=True)
            eo_data.cpm.export_dask_graph(folder)
        if apply_eoqc:
            logger.info(
                f"Applying EOQC to EOProduct '{eo_data.name}'",
            )
            eoqc_processor.check(eo_data)

        write_started_at = time.perf_counter()
        if self._should_stage_s3_output(path=product_path, eo_data=eo_data):
            writer_result = self._write_staged_s3_product(
                eo_data=eo_data,
                engine=engine,
                writer_params=writer_params,
                product_path=product_path,
            )
        else:
            writer_result = self._write_product(
                eo_data=eo_data,
                engine=engine,
                writer_params=writer_params,
                product_path=product_path,
            )
        write_submit_seconds = time.perf_counter() - write_started_at
        if _is_dask_delayed(writer_result):
            writer_future = _compute_dask_collection(writer_result)
            job: Job = DaskWriteJob(futures=writer_future)
            logger.info(
                "Submitted lazy Dask write job for output %s (%s) in %.2fs",
                output_id,
                product_path,
                write_submit_seconds,
            )
            write_finished_at = None
        else:
            job = ImmediateJob(result=writer_result)
            logger.info(
                "Wrote output %s (%s) synchronously in %.2fs",
                output_id,
                product_path,
                write_submit_seconds,
            )
            write_finished_at = write_started_at + write_submit_seconds
        return OutputWriteStatus(
            writer_params=writer_params,
            reopen_params=reopen_params,
            product_path=product_path,
            product_name=product_name,
            product_id=output_id,
            engine=engine,
            job=job,
            write_started_at=write_started_at,
            write_is_delayed=_is_dask_delayed(writer_result),
            write_submit_seconds=write_submit_seconds,
            write_finished_at=write_finished_at,
        )

    def _write_product(
        self,
        *,
        eo_data: DataType,
        engine: str | None,
        writer_params: dict[str, Any],
        product_path: str,
    ) -> Any:
        """Write a product directly to its final target."""
        from eopf import write_datatree  # pylint: disable=import-outside-toplevel

        return write_datatree(dtree=eo_data, filename_or_obj=product_path, engine=engine, **writer_params)

    def _write_staged_s3_product(
        self,
        *,
        eo_data: DataType,
        engine: str | None,
        writer_params: dict[str, Any],
        product_path: str,
    ) -> Any:
        """Write an S3 output locally first, then upload the staged product."""
        staging_folder = EOLocalTemporaryFolder().get_uuid_subfolder()
        cleanup_immediately = True
        try:
            local_product_path = (staging_folder / Path(product_path).name).fs_path
            has_remote_client = self._has_remote_distributed_client()
            local_writer_params = self._local_staging_writer_params(
                writer_params,
                force_compute=has_remote_client,
            )
            self._warn_experimental_s3_staging(product_path)
            logger.info("Staging S3 output %s through local path %s", product_path, local_product_path)
            local_write_started_at = time.perf_counter()
            if self._should_write_zarr_by_subdatatree(
                eo_data=eo_data,
                engine=engine,
                product_path=product_path,
            ):
                writer_result = self._write_product(
                    eo_data=eo_data,
                    engine=self._subdatatree_writer_engine(engine=engine, product_path=product_path),
                    writer_params=local_writer_params,
                    product_path=local_product_path,
                )
            elif has_remote_client:
                local_product = eo_data.compute()
                writer_result = self._write_product(
                    eo_data=local_product,
                    engine=engine,
                    writer_params=local_writer_params,
                    product_path=local_product_path,
                )
            else:
                writer_result = self._write_product(
                    eo_data=eo_data,
                    engine=engine,
                    writer_params=local_writer_params,
                    product_path=local_product_path,
                )
            logger.info(
                "Wrote staged S3 output %s locally at %s in %.2fs",
                product_path,
                local_product_path,
                time.perf_counter() - local_write_started_at,
            )
            if _is_dask_delayed(writer_result):
                cleanup_immediately = False
                return self._upload_staged_product_after_delayed_write(
                    writer_result=writer_result,
                    local_product_path=local_product_path,
                    product_path=product_path,
                    writer_params=writer_params,
                    staging_folder=staging_folder,
                )
            self._upload_staged_product(
                local_product_path=local_product_path,
                product_path=product_path,
                writer_params=writer_params,
            )
            return writer_result
        finally:
            if cleanup_immediately and staging_folder.exists():
                staging_folder.rm(recursive=True)

    @staticmethod
    def _local_staging_writer_params(writer_params: dict[str, Any], *, force_compute: bool = False) -> dict[str, Any]:
        """Return writer parameters suitable for local staging."""
        local_writer_params = dict(writer_params)
        local_writer_params.pop("storage_options", None)
        if force_compute:
            local_writer_params["compute"] = True
        return local_writer_params

    @staticmethod
    def _warn_experimental_s3_staging(product_path: str) -> None:
        """Warn that staged S3 workflow outputs are experimental."""
        logger.warning(
            "Experimental feature: S3 output staging writes %s through a local temporary product before upload. "
            "Behavior and failure recovery may change in a future release.",
            product_path,
        )

    @staticmethod
    def _upload_staged_product_after_delayed_write(
        *,
        writer_result: Any,
        local_product_path: str,
        product_path: str,
        writer_params: dict[str, Any],
        staging_folder: AnyPath,
    ) -> Any:
        """Upload and cleanup a staged product after its delayed local write completes."""
        from dask import delayed  # pylint: disable=import-outside-toplevel

        @delayed
        def finalize_staged_write(write_result: Any) -> Any:
            try:
                ProductWriter._upload_staged_product(
                    local_product_path=local_product_path,
                    product_path=product_path,
                    writer_params=writer_params,
                )
                return write_result
            finally:
                if staging_folder.exists():
                    staging_folder.rm(recursive=True)

        return finalize_staged_write(writer_result)

    @staticmethod
    def _upload_staged_product(
        *,
        local_product_path: str,
        product_path: str,
        writer_params: dict[str, Any],
    ) -> None:
        """Upload an experimental staged local product to its final S3 destination."""
        storage_options = resolve_storage_options_from_secrets(
            product_path,
            writer_params.get("storage_options"),
        )
        target = AnyPath.cast(product_path, **(storage_options or {}))
        mode = writer_params.get("mode", "w")
        if ProductWriter._use_temporary_s3_prefix():
            ProductWriter._upload_staged_product_through_temporary_prefix(
                local_product_path=local_product_path,
                target=target,
                mode=mode,
            )
            return

        ProductWriter._prepare_staged_target(target=target, mode=mode)
        upload_started_at = time.perf_counter()
        AnyPath.cast(local_product_path).copy_to(
            target,
            max_workers=ProductWriter._staged_s3_upload_workers(),
            **ProductWriter._staged_s3_upload_options(),
        )
        logger.info(
            "Uploaded staged S3 output %s from %s in %.2fs",
            product_path,
            local_product_path,
            time.perf_counter() - upload_started_at,
        )

    @staticmethod
    def _upload_staged_product_through_temporary_prefix(
        *,
        local_product_path: str,
        target: AnyPath,
        mode: str,
    ) -> None:
        """Upload an experimental staged product to a temporary S3 prefix, then copy it to the final target."""
        ProductWriter._check_staged_target_can_be_replaced(target=target, mode=mode)
        temporary_target = ProductWriter._temporary_s3_target(target)
        upload_started_at = time.perf_counter()
        try:
            AnyPath.cast(local_product_path).copy_to(
                temporary_target,
                max_workers=ProductWriter._staged_s3_upload_workers(),
                **ProductWriter._staged_s3_upload_options(),
            )
            ProductWriter._prepare_staged_target(target=target, mode=mode)
            temporary_target.copy_to(
                target,
                max_workers=ProductWriter._staged_s3_upload_workers(),
                **ProductWriter._staged_s3_upload_options(),
            )
        finally:
            ProductWriter._cleanup_staged_s3_temporary_prefix(temporary_target)
        logger.info(
            "Uploaded staged S3 output %s through temporary prefix %s in %.2fs",
            target.url,
            temporary_target.url,
            time.perf_counter() - upload_started_at,
        )

    @staticmethod
    def _temporary_s3_target(target: AnyPath) -> AnyPath:
        """Return a sibling temporary prefix for a final S3 target."""
        return AnyPath.cast(f"{target.url}.tmp-{uuid.uuid4()}", **target.fs_kwargs)

    @staticmethod
    def _cleanup_staged_s3_temporary_prefix(target: AnyPath) -> None:
        """Remove an experimental staged S3 temporary prefix without hiding the original error."""
        try:
            if target.exists():
                target.rm(recursive=True)
        except Exception:  # pragma: no cover - defensive cleanup logging
            logger.warning("Failed to cleanup staged S3 temporary prefix %s", target.url, exc_info=True)

    @staticmethod
    def _use_temporary_s3_prefix() -> bool:
        """Return whether experimental staged S3 uploads should go through a temporary prefix."""
        return bool(EOConfiguration().get("triggering__stage_s3_temporary_prefix", False))

    @staticmethod
    def _staged_s3_upload_workers() -> int:
        """Return the configured parallel upload worker count for experimental staged S3 outputs."""
        configured_workers = EOConfiguration().get("triggering__stage_s3_upload_workers", 8)
        return 1 if configured_workers is None else max(1, int(configured_workers))

    @staticmethod
    def _staged_s3_upload_options() -> dict[str, Any]:
        """Return fsspec keyword arguments used while uploading experimental staged S3 outputs."""
        configured_options = EOConfiguration().get("triggering__stage_s3_upload_options", {})
        return {} if configured_options is None else dict(configured_options)

    @staticmethod
    def _prepare_staged_target(*, target: AnyPath, mode: str) -> None:
        """Apply the target overwrite policy before uploading a staged product."""
        ProductWriter._check_staged_target_can_be_replaced(target=target, mode=mode)
        if target.exists() and mode == "w":
            target.rm(recursive=True)

    @staticmethod
    def _check_staged_target_can_be_replaced(*, target: AnyPath, mode: str) -> None:
        """Raise when the target exists and the requested write mode forbids replacement."""
        if not target.exists():
            return
        if mode == "w-":
            raise EOStoreProductAlreadyExistsError(f"Product already exists in {target.url}")

    @staticmethod
    def _is_s3_path(path: str) -> bool:
        """Return whether a workflow output path targets S3."""
        return path.startswith(S3_PROTOCOL_PREFIX)

    @staticmethod
    def _is_zarr_output(*, engine: str | None, product_path: str) -> bool:
        """Return whether the selected writer targets a Zarr product."""
        writer_cls = ProductWriter._writer_cls(engine=engine, product_path=product_path)
        return any(extension in ZARR_EXTENSIONS for extension in writer_cls.EXTENSIONS)

    @staticmethod
    def _supports_subdatatree_write(*, engine: str | None, product_path: str) -> bool:
        """Return whether the selected writer has an experimental sub-DataTree writer."""
        try:
            subdatatree_engine = ProductWriter._subdatatree_writer_engine(engine=engine, product_path=product_path)
            get_writer_by_name(subdatatree_engine)
        except (KeyError, EONoRegisteredWriterError):
            return False
        return True

    @staticmethod
    def _subdatatree_writer_engine(*, engine: str | None, product_path: str) -> str:
        """Return the engine name for the paired experimental sub-DataTree writer."""
        if engine is None:
            ProductWriter._writer_cls(engine=engine, product_path=product_path)
            return SUBDATATREE_WRITER_BY_ENGINE["cpm_zarr"]
        return SUBDATATREE_WRITER_BY_ENGINE[engine]

    @staticmethod
    def _writer_cls(*, engine: str | None, product_path: str) -> Any:
        """Return the writer selected for an output."""
        if engine is None:
            return EOWriterRegistry.get_by_target(product_path)
        return get_writer_by_name(engine)

    @staticmethod
    def _should_write_zarr_by_subdatatree(
        *,
        eo_data: DataType,
        engine: str | None,
        product_path: str,
    ) -> bool:
        """Return whether experimental staged Zarr output must avoid full driver materialization."""
        return (
            ProductWriter._is_zarr_output(engine=engine, product_path=product_path)
            and ProductWriter._supports_subdatatree_write(engine=engine, product_path=product_path)
            and ProductWriter._has_remote_distributed_client()
            and not ProductWriter._fits_available_memory(eo_data)
        )

    @staticmethod
    def _fits_available_memory(eo_data: DataType) -> bool:
        """Return whether a full local materialization should fit in driver memory."""
        estimated_nbytes = ProductWriter._estimated_product_nbytes(eo_data)
        if estimated_nbytes <= 0:
            return True
        available_nbytes = psutil.virtual_memory().available
        return estimated_nbytes <= available_nbytes * ProductWriter._memory_fit_safety_ratio()

    @staticmethod
    def _memory_fit_safety_ratio() -> float:
        """Return the configured memory fit ratio for experimental staged S3 Zarr writes."""
        configured_ratio = EOConfiguration().get(
            STAGE_S3_MEMORY_FIT_SAFETY_RATIO_CONFIG,
            DEFAULT_STAGE_S3_MEMORY_FIT_SAFETY_RATIO,
        )
        ratio = float(configured_ratio) if configured_ratio is not None else DEFAULT_STAGE_S3_MEMORY_FIT_SAFETY_RATIO
        if ratio <= 0:
            raise ValueError(f"{STAGE_S3_MEMORY_FIT_SAFETY_RATIO_CONFIG} must be greater than 0")
        return ratio

    @staticmethod
    def _estimated_product_nbytes(eo_data: DataType) -> int:
        """Return the logical byte size used for staging and memory heuristics."""
        return eo_data.cpm.datasize()

    @staticmethod
    def _has_remote_distributed_client() -> bool:
        """Return whether the active Dask client is attached to a non-local scheduler."""
        client = get_distributed_client()
        if client is None:
            return False
        try:
            address = client.scheduler_info().get("address", "")
        except Exception:  # pragma: no cover - defensive for distributed client variants
            return True
        host = urlparse(address).hostname
        if host is None:
            return False
        return not ProductWriter._is_local_host(host)

    @staticmethod
    def _is_local_host(host: str) -> bool:
        """Return whether a scheduler host resolves to this machine."""
        if host in {"localhost", "127.0.0.1", "::1"}:
            return True
        local_names = {socket.gethostname(), socket.getfqdn()}
        if host in local_names:
            return True
        try:
            local_ips = set(socket.gethostbyname_ex(socket.gethostname())[2])
            host_ips = set(socket.gethostbyname_ex(host)[2])
        except socket.gaierror:
            return False
        return bool(local_ips & host_ips)

    @staticmethod
    def _should_stage_s3_output(*, path: str, eo_data: DataType) -> bool:
        """Return whether an S3 workflow output should use local staging."""
        if not ProductWriter._is_s3_path(path):
            return False
        # We don't stage generators as it will consume it
        if is_iterable(eo_data):
            return False
        if not bool(EOConfiguration().get("triggering__stage_s3_outputs", False)):
            return False
        configured_min_size = EOConfiguration().get("triggering__stage_s3_outputs_min_size", 0)
        min_size = 0 if configured_min_size is None else int(configured_min_size)
        return ProductWriter._estimated_product_nbytes(eo_data) >= min_size

    @staticmethod
    def resolve_output_product_name_and_path(
        *,
        eo_product: DataType,
        output_path: str,
        output_type: PathType,
        engine: str | None = None,
    ) -> str:
        """Resolve the concrete product path for file and folder output declarations."""
        if output_type != PathType.Folder:
            return output_path

        if engine is None:
            raise TriggerInvalidWorkflow("Can't have folder type without the engine parameter as we can't guess format")

        writer_extension = get_writer_by_name(engine).get_default_extension()

        if EOConfiguration().triggering__use_default_filename:
            product_name = eo_product.cpm.product_id()
        else:
            product_name = eo_product.name if eo_product.name is not None else ""

        filename = f"{product_name}{writer_extension}"
        return join_uri(output_path, filename)
