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

convert.py

EOProduct format conversion function

"""

import contextlib
import logging
import socket
import time
from enum import StrEnum
from pathlib import Path
from typing import Any, Optional, Tuple, Union
from urllib.parse import urlparse

from xarray import DataTree

from eopf.common.file_utils import AnyPath, resolve_storage_options_from_secrets
from eopf.common.temp_utils import EOLocalTemporaryFolder
from eopf.common.type_utils import module_available, require_dask, require_distributed
from eopf.config import EOConfiguration
from eopf.product.datatree_validation import ValidationMode
from eopf.product.history_utils import add_eopf_cpm_entry_to_history
from eopf.store import open_datatree, write_datatree
from eopf.store.staging import prepare_staged_local_write
from eopf.store.writer_registry import EOWriterRegistry

DEFAULT_STAGE_TARGET_MEMORY_FIT_SAFETY_RATIO = 0.25
STAGE_TARGET_MEMORY_FIT_SAFETY_RATIO_CONFIG = "store__convert__stage_target_memory_fit_safety_ratio"

EOConfiguration().register_requested_parameter(
    "store__convert__use_dask_config",
    default_value=False,
    description="Use Dask context configuration from EOConfiguration if no Dask client is already available",
)
EOConfiguration().register_requested_parameter(
    STAGE_TARGET_MEMORY_FIT_SAFETY_RATIO_CONFIG,
    DEFAULT_STAGE_TARGET_MEMORY_FIT_SAFETY_RATIO,
    description=(
        "Fraction of available driver memory a staged convert target may use before switching "
        "remote-Dask Zarr staging to the experimental sub-DataTree writer"
    ),
)


class NamingStrategy(StrEnum):
    GIVEN = "GIVEN"
    PRODUCT_NAME = "PRODUCT_NAME"
    PRODUCT_ID = "PRODUCT_ID"


def convert(
    source_path: str,
    target_path: str,
    source_store_kwargs: Optional[dict[str, Any]] = None,
    target_store_kwargs: Optional[dict[str, Any]] = None,
    naming_strategy: NamingStrategy = NamingStrategy.GIVEN,
    stage_source: bool = False,
    stage_target: bool = False,
) -> Tuple[DataTree, str]:
    """
    Converts a product from one format to another

    Parameters
    ----------
    naming_strategy: naming strategy; GIVEN : keep origin target_path,
        PRODUCT_NAME : target_path / product.name + engine extension,
        PRODUCT_ID: target_path / product.id + engine extension
    source_path: str
        file system path or S3 URI to an existing product
    target_path: str
        file system path or S3 URI. If existing folder name is provided,
        the product will be placed under the dir and named via the default_filename_convention
    source_store_kwargs: dict[str, Any] = {}
        kwargs of the source store
    target_store_kwargs: dict[str, Any] = None
        kwargs of the target store
    stage_source: bool = False
        If True, download the source product to a local temporary folder before reading.
        Useful when the source is on S3 and local I/O is faster.
    stage_target: bool = False
        If True, write the converted product to a local temporary folder first, then
        upload it to the (S3) target path.  Useful to avoid partial writes on S3.

    Raises
    -------
    EOStoreFactoryNoRegisteredStoreError
    ProductRetrievalError

    Returns
    -------
    EOProduct | EOContainer
    """
    LOGGER = logging.getLogger("eopf.store.convert")

    source_store_kwargs, target_store_kwargs = _init_args(
        source_store_kwargs,
        target_store_kwargs,
    )

    # Setup Dask from EOConfiguration when requested.
    dask_context_manager = _setup_dask()
    with dask_context_manager:
        LOGGER.info(f"Converting {source_path} to {target_path}")
        LOGGER.debug(f"Using dask context {dask_context_manager}")
        start_time = time.time()

        effective_source_path, source_staging_ctx = _stage_source(
            source_path,
            source_store_kwargs,
            stage_source,
            LOGGER,
        )
        with source_staging_ctx:
            eop: DataTree = open_datatree(effective_source_path, **source_store_kwargs)
            _validate_converted(eop, LOGGER)

            # add to processing history cpm entry
            add_eopf_cpm_entry_to_history(eop, safe_output=source_path, cpm_output=target_path)
            target_fpath = Path(target_path)
            # if the naming policy is not "GIVEN" then generate it
            if naming_strategy in (NamingStrategy.PRODUCT_ID, NamingStrategy.PRODUCT_NAME):
                if "engine" not in target_store_kwargs:
                    raise ValueError(
                        "engine must be specified in target store kwargs for PRODUCT_ID or PRODUCT_NAME naming_strategy",
                    )
                writer = EOWriterRegistry.get_by_name(target_store_kwargs["engine"])
                if naming_strategy == NamingStrategy.PRODUCT_ID:
                    target_fpath = Path(target_path) / f"{eop.cpm.product_id()}{writer.DEFAULT_EXTENSION}"
                else:
                    target_fpath = Path(target_path) / f"{eop.name}{writer.DEFAULT_EXTENSION}"
            LOGGER.info(
                f"EOProduct {eop.name} successfully loaded, starting to write to {target_fpath}",
            )

            _write_convert_output(eop, target_fpath, target_path, target_store_kwargs, stage_target, LOGGER)
            elapsed_time = time.time() - start_time
            LOGGER.info(f"Conversion finished in {elapsed_time:.2f} seconds")

            return eop, Path(target_path).name


def _init_args(
    source_store_kwargs: dict[str, Any] | None,
    target_store_kwargs: dict[str, Any] | None,
) -> tuple[dict[Any, Any], dict[Any, Any]]:
    if source_store_kwargs is None:
        source_store_kwargs = {}
    if target_store_kwargs is None:
        target_store_kwargs = {}
    return source_store_kwargs, target_store_kwargs


def _validate_converted(eop: DataTree, logger: logging.Logger) -> None:
    validation_mode = ValidationMode.NONE
    _, anomalies = eop.cpm.is_valid(validation_mode=validation_mode)

    if len(anomalies) != 0:
        logger.warning(f"Product {eop.name} is not valid !!!")
    else:
        logger.info(f"Product {eop.name} is valid")
    for anom in anomalies:
        logger.warning(f"** {anom.description}")


def _setup_dask() -> Union[Any]:
    LOGGER = logging.getLogger("eopf.store.convert")
    eopf_config = EOConfiguration()
    # Check if a Dask client is already available. If so, reuse it instead of
    # creating another one from EOConfiguration.
    dask_context_manager: Union[Any] = contextlib.nullcontext()
    if eopf_config.store__convert__use_dask_config:
        LOGGER.debug("Dask EOConfiguration convert context enabled")
        try:
            require_distributed("Dask-configured convert")
        except ImportError as exc:
            raise ImportError(
                "Dask-configured convert requires the Dask distributed package. "
                "Install the parallel optional dependencies, or run eopf convert without "
                "--use-dask-config.",
            ) from exc
        from eopf.dask_utils.dask_context_utils import init_from_eo_configuration
        from eopf.dask_utils.dask_helpers import get_distributed_client

        client = get_distributed_client()
        if client is None:
            # Default to cluster setup in EOConfiguration.
            dask_context_manager = init_from_eo_configuration()
        else:
            LOGGER.debug("Reusing existing Dask client for convert: %s", client)

    return dask_context_manager


def _stage_source(
    source_path: str,
    source_store_kwargs: dict[str, Any],
    stage_source: bool,
    logger: logging.Logger,
) -> tuple[str, Any]:
    """Download source to local temp if stage_source is True. Returns (effective_path, context_manager)."""
    if not stage_source:
        return source_path, contextlib.nullcontext()

    storage_options = resolve_storage_options_from_secrets(source_path, source_store_kwargs.get("storage_options"))
    source_anypath = AnyPath.cast(source_path, **(storage_options or {}))
    staging_folder: AnyPath = EOLocalTemporaryFolder().get_uuid_subfolder()
    local_path = staging_folder / source_anypath.basename
    logger.info("Staging source %s to local path %s", source_path, local_path.fs_path)
    download_started_at = time.time()
    source_anypath.copy_to(local_path)
    logger.info("Downloaded source in %.2fs", time.time() - download_started_at)
    return local_path.fs_path, contextlib.nullcontext()


def _write_convert_output(
    eop: DataTree,
    target_fpath: Path,
    original_target_path: str,
    target_store_kwargs: dict[str, Any],
    stage_target: bool,
    logger: logging.Logger,
) -> None:
    """Write converted product, staging through local temp when stage_target is True."""
    if not stage_target:
        write_datatree(filename_or_obj=target_fpath, dtree=eop, **target_store_kwargs)
        return

    staging_folder: AnyPath = EOLocalTemporaryFolder().get_uuid_subfolder()
    try:
        local_product_path = staging_folder / target_fpath.name
        logger.info(
            "Staging output: writing locally to %s before uploading to %s",
            local_product_path.fs_path,
            target_fpath,
        )
        write_started_at = time.time()
        writer_result = _write_staged_local_product(
            eop=eop,
            local_product_path=local_product_path.fs_path,
            target_fpath=target_fpath,
            target_store_kwargs=target_store_kwargs,
            logger=logger,
        )
        _compute_if_delayed(writer_result)
        logger.info("Local write finished in %.2fs, uploading to %s", time.time() - write_started_at, target_fpath)
        storage_options = resolve_storage_options_from_secrets(
            str(target_fpath),
            target_store_kwargs.get("storage_options"),
        )
        remote_target = AnyPath.cast(str(target_fpath), **(storage_options or {}))
        upload_started_at = time.time()
        local_product_path.copy_to(remote_target)
        logger.info("Upload finished in %.2fs", time.time() - upload_started_at)
    finally:
        if staging_folder.exists():
            staging_folder.rm(recursive=True)


def _write_staged_local_product(
    *,
    eop: DataTree,
    local_product_path: str,
    target_fpath: Path,
    target_store_kwargs: dict[str, Any],
    logger: logging.Logger,
) -> Any:
    """Write staged output to a local path in a way compatible with the active Dask client."""
    engine = target_store_kwargs.get("engine")
    staged_write = prepare_staged_local_write(
        eo_data=eop,
        engine=engine,
        product_path=target_fpath,
        writer_kwargs=target_store_kwargs,
        has_remote_client=_has_remote_distributed_client(),
        memory_fit_safety_ratio_config=STAGE_TARGET_MEMORY_FIT_SAFETY_RATIO_CONFIG,
        default_memory_fit_safety_ratio=DEFAULT_STAGE_TARGET_MEMORY_FIT_SAFETY_RATIO,
        operation_name="Staged convert output",
        logger=logger,
    )

    return write_datatree(
        filename_or_obj=local_product_path,
        dtree=staged_write.eo_data,
        engine=staged_write.engine,
        **staged_write.writer_kwargs,
    )


def _compute_if_delayed(value: Any) -> None:
    """Compute a delayed staged write before the staged product is uploaded."""
    if not module_available("dask"):
        return

    from dask.delayed import Delayed

    if not isinstance(value, Delayed):
        return
    require_dask("staged convert output write")
    if module_available("distributed"):
        from distributed import get_client

        try:
            client = get_client()
        except ValueError:
            client = None
        if client is not None:
            client.compute(value).result()
            return

    import dask

    dask.compute(value)


def _has_remote_distributed_client() -> bool:
    """Return whether the active Dask client is attached to a non-local scheduler."""
    if not module_available("distributed"):
        return False

    from eopf.dask_utils.dask_helpers import get_distributed_client

    client = get_distributed_client()
    if client is None:
        return False
    try:
        address = client.scheduler_info().get("address", "")
    except Exception:
        return True
    host = urlparse(address).hostname
    if host is None:
        return False
    return not _is_local_host(host)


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
