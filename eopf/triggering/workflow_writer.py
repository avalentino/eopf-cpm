#
# Copyright 2026 CS - SOPRA STERIA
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
import os
import socket
import time
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NoReturn
from urllib.parse import urlparse

from eopf import EOConfiguration
from eopf.common.file_utils import AnyPath, join_uri, resolve_storage_options_from_secrets
from eopf.common.temp_utils import EOLocalTemporaryFolder
from eopf.common.type_utils import module_available, require_dask
from eopf.common.types import ImmediateJob, Job
from eopf.computing.types import DataType, is_iterable
from eopf.dask_utils.dask_helpers import get_distributed_client
from eopf.exceptions.errors import EOStoreProductAlreadyExistsError, TriggerInvalidWorkflow
from eopf.qualitycontrol.eo_qc_processor import EOQCProcessor
from eopf.store.staging import prepare_staged_local_write
from eopf.store.writer_registry import EOWriterRegistry
from eopf.triggering.interfaces import PathType
from eopf.triggering.workflow_types import OutputWriteStatus

logger = logging.getLogger(__name__)
S3_PROTOCOL_PREFIX = "s3://"
DEFAULT_STAGE_S3_MEMORY_FIT_SAFETY_RATIO = 0.25
DEFAULT_STAGE_S3_UPLOAD_WORKERS = 32
STAGE_S3_MEMORY_FIT_SAFETY_RATIO_CONFIG = "triggering__stage_s3_memory_fit_safety_ratio"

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
    DEFAULT_STAGE_S3_UPLOAD_WORKERS,
    description="Maximum parallel file uploads for staged S3 directory outputs (Obstore by default)",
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


if module_available("dask"):
    from dask.delayed import Delayed as DaskDelayed

    DASK_DELAYED_TYPES: tuple[type[Any], ...] = (DaskDelayed,)
else:
    DASK_DELAYED_TYPES = ()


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
        zip_zarr = writer_params.get("zip_zarr", False)
        if not isinstance(zip_zarr, bool):
            raise TriggerInvalidWorkflow("Writer parameter 'zip_zarr' must be a boolean")
        should_stage_s3_output = self._should_stage_s3_output(path=product_path, eo_data=eo_data)
        self._validate_zip_zarr_target(
            zip_zarr=zip_zarr,
            product_path=product_path,
            should_stage_s3_output=should_stage_s3_output,
        )
        logger.info(
            f"Writing Datatree {product_name} to {product_path} with engine {engine} and params {writer_params}",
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
        if should_stage_s3_output:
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
                writer_params={key: value for key, value in writer_params.items() if key != "zip_zarr"},
                product_path=product_path,
            )
        write_submit_seconds = time.perf_counter() - write_started_at
        if isinstance(writer_result, DASK_DELAYED_TYPES):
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
            write_is_delayed=isinstance(writer_result, DASK_DELAYED_TYPES),
            write_submit_seconds=write_submit_seconds,
            write_finished_at=write_finished_at,
        )

    @staticmethod
    def _validate_zip_zarr_target(
        *,
        zip_zarr: bool,
        product_path: str,
        should_stage_s3_output: bool,
    ) -> None:
        """Reject ZIP outputs that cannot use staged S3 Zarr writing."""
        if zip_zarr and not product_path.endswith(".zarr"):
            raise TriggerInvalidWorkflow(
                "'zip_zarr' requires a .zarr output",
            )
        if zip_zarr and not should_stage_s3_output:
            raise TriggerInvalidWorkflow(
                "'zip_zarr' is supported only for outputs that use S3 staging; enable "
                "'triggering__stage_s3_outputs' and ensure the output meets the staging threshold",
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
            logger.warning(
                "Experimental feature: S3 output staging writes %s through a local temporary product before upload. "
                "Behavior and failure recovery may change in a future release.",
                product_path,
            )
            logger.info("Staging S3 output %s through local path %s", product_path, local_product_path)
            local_write_started_at = time.perf_counter()
            staged_write = prepare_staged_local_write(
                eo_data=eo_data,
                engine=engine,
                product_path=product_path,
                writer_kwargs={key: value for key, value in writer_params.items() if key != "zip_zarr"},
                has_remote_client=self._has_remote_distributed_client(),
                memory_fit_safety_ratio_config=STAGE_S3_MEMORY_FIT_SAFETY_RATIO_CONFIG,
                default_memory_fit_safety_ratio=DEFAULT_STAGE_S3_MEMORY_FIT_SAFETY_RATIO,
                operation_name="Staged S3 output",
                logger=logger,
            )

            if staged_write.engine is None:
                raise TriggerInvalidWorkflow("Can't have an empty engine for staged S3 output. ")
            writer_cls = EOWriterRegistry.get_by_name(staged_write.engine)
            writer = writer_cls()
            writer.validate_write_options(
                local_product_path,
                **staged_write.writer_kwargs,
            )

            writer_result = self._write_product(
                eo_data=staged_write.eo_data,
                engine=staged_write.engine,
                writer_params=staged_write.writer_kwargs,
                product_path=local_product_path,
            )
            logger.info(
                "Wrote staged S3 output %s locally at %s in %.2fs",
                product_path,
                local_product_path,
                time.perf_counter() - local_write_started_at,
            )
            if isinstance(writer_result, DASK_DELAYED_TYPES):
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
        uploads = ProductWriter._staged_product_uploads(
            local_product_path=local_product_path,
            product_path=product_path,
            writer_params=writer_params,
        )
        uploaded_paths: list[str] = []
        try:
            ProductWriter._upload_staged_product_files(
                uploads=uploads,
                writer_params=writer_params,
                uploaded_paths=uploaded_paths,
            )
        except Exception as upload_error:
            ProductWriter._raise_staged_product_upload_error(
                product_path=product_path,
                upload_error=upload_error,
                uploaded_paths=uploaded_paths,
                writer_params=writer_params,
            )

    @staticmethod
    def _staged_product_uploads(
        *,
        local_product_path: str,
        product_path: str,
        writer_params: dict[str, Any],
    ) -> list[tuple[str, str]]:
        """Build the local-to-S3 upload list, including an optional Zarr archive."""
        uploads = [(local_product_path, product_path)]
        if writer_params.get("zip_zarr", False):
            if not product_path.endswith(".zarr"):
                raise ValueError(f"zip_zarr requires a .zarr S3 target, got {product_path}")

            archive_path = f"{local_product_path}.zip"
            ProductWriter._create_zarr_zip(local_product_path=local_product_path, archive_path=archive_path)
            archive_target_path = f"{product_path}.zip"
            mode = writer_params.get("mode", "w")
            if mode == "w-":
                storage_options = resolve_storage_options_from_secrets(
                    product_path,
                    writer_params.get("storage_options"),
                )
                for path in (product_path, archive_target_path):
                    target = ProductWriter._staged_s3_target(path=path, storage_options=storage_options)
                    ProductWriter._check_staged_target_can_be_replaced(target=target, mode=mode)
            uploads.append((archive_path, archive_target_path))
        return uploads

    @staticmethod
    def _upload_staged_product_files(
        *,
        uploads: list[tuple[str, str]],
        writer_params: dict[str, Any],
        uploaded_paths: list[str],
    ) -> None:
        """Upload each staged product and record completed destinations."""
        for local_path, target_path in uploads:
            ProductWriter._upload_staged_product_to_target(
                local_product_path=local_path,
                product_path=target_path,
                writer_params=writer_params,
            )
            uploaded_paths.append(target_path)

    @staticmethod
    def _raise_staged_product_upload_error(
        *,
        product_path: str,
        upload_error: Exception,
        uploaded_paths: list[str],
        writer_params: dict[str, Any],
    ) -> NoReturn:
        """Rollback completed uploads and raise an error with the rollback result."""
        rollback_errors = ProductWriter._rollback_staged_product_uploads(
            uploaded_paths=uploaded_paths,
            writer_params=writer_params,
        )
        if rollback_errors:
            raise RuntimeError(
                f"Staged S3 upload failed for {product_path}: {upload_error}. "
                f"Rollback failed for {', '.join(rollback_errors)}.",
            ) from upload_error

        rollback_status = (
            f"rollback verified for {', '.join(uploaded_paths)}"
            if uploaded_paths
            else "no previously completed uploads required rollback"
        )
        raise RuntimeError(
            f"Staged S3 upload failed for {product_path}: {upload_error}; {rollback_status}.",
        ) from upload_error

    @staticmethod
    def _rollback_staged_product_uploads(
        *,
        uploaded_paths: list[str],
        writer_params: dict[str, Any],
    ) -> list[str]:
        """Remove completed uploads in reverse order and collect rollback failures."""
        rollback_errors: list[str] = []
        for uploaded_path in reversed(uploaded_paths):
            try:
                ProductWriter._cleanup_staged_s3_product_target(
                    path=uploaded_path,
                    writer_params=writer_params,
                )
            except Exception as rollback_error:
                rollback_errors.append(f"{uploaded_path}: {rollback_error}")
        return rollback_errors

    @staticmethod
    def _cleanup_staged_s3_product_target(*, path: str, writer_params: dict[str, Any]) -> None:
        """Remove a completed upload and raise if the destination still exists."""
        storage_options = resolve_storage_options_from_secrets(
            path,
            writer_params.get("storage_options"),
        )
        target = ProductWriter._staged_s3_target(path=path, storage_options=storage_options)
        if target.exists():
            target.rm(recursive=True)
        if target.exists():
            raise RuntimeError(f"Rollback did not remove staged S3 output {path}")

    @staticmethod
    def _create_zarr_zip(*, local_product_path: str, archive_path: str) -> None:
        """Create an uncompressed ZIP archive containing the staged Zarr directory."""
        source = Path(local_product_path)
        if not source.is_dir():
            raise ValueError(f"Cannot create a ZIP archive from non-directory Zarr output {local_product_path}")

        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_STORED) as archive:
            for directory, subdirectories, filenames in os.walk(source):
                subdirectories.sort()
                for filename in sorted(filenames):
                    file_path = Path(directory) / filename
                    archive.write(file_path, arcname=file_path.relative_to(source.parent).as_posix())

    @staticmethod
    def _upload_staged_product_to_target(
        *,
        local_product_path: str,
        product_path: str,
        writer_params: dict[str, Any],
    ) -> None:
        """Upload one local staged product to its final S3 destination."""
        storage_options = resolve_storage_options_from_secrets(
            product_path,
            writer_params.get("storage_options"),
        )
        target = ProductWriter._staged_s3_target(path=product_path, storage_options=storage_options)
        mode = writer_params.get("mode", "w")
        use_obstore = bool(writer_params.get("use_obstore", True))
        if bool(EOConfiguration().get("triggering__stage_s3_temporary_prefix", False)):
            ProductWriter._upload_staged_product_through_temporary_prefix(
                local_product_path=local_product_path,
                target=target,
                mode=mode,
                storage_options=storage_options,
                use_obstore=use_obstore,
            )
            return

        ProductWriter._prepare_staged_target(target=target, mode=mode)
        upload_started_at = time.perf_counter()
        AnyPath(local_product_path, auto_open_archives=False).copy_to(
            target,
            max_workers=ProductWriter._staged_s3_upload_workers(),
            storage_options=storage_options,
            use_obstore=use_obstore,
            **ProductWriter._staged_s3_upload_options(),
        )
        logger.info(
            "Uploaded staged S3 output %s from %s in %.2fs",
            product_path,
            local_product_path,
            time.perf_counter() - upload_started_at,
        )

    @staticmethod
    def _staged_s3_target(*, path: str, storage_options: dict[str, Any] | None) -> AnyPath:
        """Create an S3 output target without treating a ZIP filename as an input archive."""
        if path.endswith(".zarr.zip"):
            return AnyPath(path, auto_open_archives=False, **(storage_options or {}))
        return AnyPath.cast(path, **(storage_options or {}))

    @staticmethod
    def _upload_staged_product_through_temporary_prefix(
        *,
        local_product_path: str,
        target: AnyPath,
        mode: str,
        storage_options: dict[str, Any] | None,
        use_obstore: bool = True,
    ) -> None:
        """Upload an experimental staged product to a temporary S3 prefix, then copy it to the final target."""
        ProductWriter._check_staged_target_can_be_replaced(target=target, mode=mode)
        temporary_target = AnyPath.cast(f"{target.url}.tmp-{uuid.uuid4()}", **target.fs_kwargs)
        upload_started_at = time.perf_counter()
        try:
            AnyPath(local_product_path, auto_open_archives=False).copy_to(
                temporary_target,
                max_workers=ProductWriter._staged_s3_upload_workers(),
                storage_options=storage_options,
                use_obstore=use_obstore,
                **ProductWriter._staged_s3_upload_options(),
            )
            ProductWriter._prepare_staged_target(target=target, mode=mode)
            temporary_target.copy_to(
                target,
                max_workers=ProductWriter._staged_s3_upload_workers(),
                storage_options=storage_options,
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
    def _cleanup_staged_s3_temporary_prefix(target: AnyPath) -> None:
        """Remove an experimental staged S3 temporary prefix without hiding the original error."""
        try:
            if target.exists():
                target.rm(recursive=True)
        except Exception:  # pragma: no cover - defensive cleanup logging
            logger.warning("Failed to cleanup staged S3 temporary prefix %s", target.url, exc_info=True)

    @staticmethod
    def _staged_s3_upload_workers() -> int:
        """Return the maximum concurrent file uploads for experimental staged S3 outputs."""
        configured_workers = EOConfiguration().get(
            "triggering__stage_s3_upload_workers",
            DEFAULT_STAGE_S3_UPLOAD_WORKERS,
        )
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
        if not path.startswith(S3_PROTOCOL_PREFIX):
            return False
        # We don't stage generators as it will consume it
        if is_iterable(eo_data):
            return False
        if not bool(EOConfiguration().get("triggering__stage_s3_outputs", False)):
            return False
        configured_min_size = EOConfiguration().get("triggering__stage_s3_outputs_min_size", 0)
        min_size = 0 if configured_min_size is None else int(configured_min_size)
        return eo_data.cpm.datasize() >= min_size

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

        writer_extension = EOWriterRegistry.get_by_name(engine).get_default_extension()

        if EOConfiguration().triggering__use_default_filename:
            product_name = eo_product.cpm.product_id()
        else:
            product_name = eo_product.name if eo_product.name is not None else ""

        filename = f"{product_name}{writer_extension}"
        return join_uri(output_path, filename)
