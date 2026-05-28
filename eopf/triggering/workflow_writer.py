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

"""Write workflow products and normalize synchronous or delayed write jobs."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from eopf import EOConfiguration
from eopf.common.file_utils import join_uri
from eopf.common.type_utils import module_available, require_dask
from eopf.common.types import ImmediateJob, Job
from eopf.computing.types import DataType
from eopf.exceptions.errors import TriggerInvalidWorkflow
from eopf.qualitycontrol.eo_qc_processor import EOQCProcessor
from eopf.store.writer_dispatcher import get_writer_by_name
from eopf.triggering.interfaces import PathType
from eopf.triggering.workflow_types import OutputWriteStatus

logger = logging.getLogger(__name__)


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
        logger.debug(
            f"In single product write {output_id} of type {output_type} in {output_path} "
            f"with param {writer_params}: {eo_data.name}",
        )

        product_path = self.resolve_output_product_name_and_path(
            eo_product=eo_data,
            output_path=output_path,
            output_type=output_type,
            engine=engine,
        )
        writer_params = writer_params if writer_params is not None else {}
        logger.info(
            f"Writing Datatree {eo_data.name} to {product_path} with params {writer_params}",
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

        # A writer can return a delayed graph; keep a job handle so the workflow can continue scheduling units.
        from eopf import write_datatree  # pylint: disable=import-outside-toplevel

        write_started_at = time.perf_counter()
        writer_result = write_datatree(dtree=eo_data, filename_or_obj=product_path, engine=engine, **writer_params)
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
            product_name=eo_data.name,
            product_id=output_id,
            engine=engine,
            job=job,
            write_started_at=write_started_at,
            write_is_delayed=_is_dask_delayed(writer_result),
            write_submit_seconds=write_submit_seconds,
            write_finished_at=write_finished_at,
        )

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
