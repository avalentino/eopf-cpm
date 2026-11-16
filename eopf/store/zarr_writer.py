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
"""
datatree_store.py

EODataTreeStore implementation

"""

import logging
import time
from collections.abc import Hashable, Mapping
from pathlib import Path
from typing import Any, cast

from xarray import DataTree
from zarr.errors import ContainsGroupError

from eopf import EOConfiguration
from eopf.common.file_utils import AnyPath, resolve_zarr_format, s3_staging_enable, s3_zarr_to_obstore
from eopf.common.type_utils import module_available
from eopf.common.types import ZarrFormat
from eopf.common.xarray_utils import (
    ZARR_XARRAY_ALLOWED_MODES,
    get_xarray_zarr_write_kwargs,
)
from eopf.common.yaml_codecs import BloscSpec, replace_blosc_codec
from eopf.exceptions.errors import EOStoreProductAlreadyExistsError
from eopf.store.abstract import EOWriter
from eopf.store.constants import ZARR_EXTENSIONS


class EODataTreeZarrWriter(EOWriter):
    """
    Xarray datatree to_zarr wrapper to provide default parameters value
    """

    WRITER_NAME = "cpm_zarr"
    DISCOVERABLE_BY_TARGET = True
    PRIORITY = 100
    SUPPORTS_ASYNC_WRITE = True
    EXTENSIONS = ZARR_EXTENSIONS
    DEFAULT_EXTENSION = ".zarr"
    ALLOWED_MODE = ZARR_XARRAY_ALLOWED_MODES

    def write(
        self,
        dtree: DataTree,
        filename_or_obj: str | Path | Any,
        *,
        zarr_format: ZarrFormat | None = None,
        encoding: Mapping[Hashable, Any] | None = None,
        default_codec: BloscSpec | Any = None,
        use_obstore: bool = True,
        **kwargs: Any,
    ) -> Any:
        """

        Parameters
        ----------
        dtree
        filename_or_obj
        zarr_format
        encoding
        default_codec
        kwargs

        Returns
        -------
        Any
            Result returned by xarray ``DataTree.to_zarr``. For synchronous
            writes this is backend-specific. With ``compute=False``, xarray may
            return a Dask delayed write object.
        """
        zarr_format = resolve_zarr_format(zarr_format)
        # Replace any BloscDesc with actual blosc codec
        encoding = replace_blosc_codec(encoding, zarr_format=zarr_format) if encoding is not None else encoding
        default_codec = (
            replace_blosc_codec(default_codec, zarr_format=zarr_format) if default_codec is not None else default_codec
        )

        logger = logging.getLogger("eopf.store.xarray_zarr_writer")
        # Set default
        used_write_kwargs = get_xarray_zarr_write_kwargs(
            filename_or_obj=filename_or_obj,
            value=dtree,
            zarr_format=zarr_format,
            encoding=encoding,
            default_codec=default_codec,
            **kwargs,
        )
        if use_obstore and not s3_staging_enable():
            logger.info(
                "Obstore is enabled by default. "
                "If you encounter any issues with this backend, "
                "you can disable it by setting 'use_obstore=False'.",
            )
            filename_or_obj = s3_zarr_to_obstore(
                filename_or_obj,
                storage_options=used_write_kwargs.get("storage_options"),
                read_only=False,
            )
            used_write_kwargs.pop("storage_options", None)
        logger.debug(f"Writing {filename_or_obj} with params : {used_write_kwargs}")

        try:
            write_started_at = time.perf_counter()
            res = dtree.to_zarr(store=filename_or_obj, **used_write_kwargs)
            logger.info(
                "Prepared Zarr write to %s in %.2fs (compute=%s)",
                filename_or_obj,
                time.perf_counter() - write_started_at,
                used_write_kwargs.get("compute", True),
            )
            return res

        except ContainsGroupError as e:
            raise EOStoreProductAlreadyExistsError(f"Product already exists in {filename_or_obj}") from e


class EODataTreeSubDataTreeZarrWriter(EOWriter):
    """Experimental local filesystem Zarr writer that flushes one DataTree node at a time."""

    WRITER_NAME = "cpm_zarr_subdatatree"
    DISCOVERABLE_BY_TARGET = False
    PRIORITY = 10
    SUPPORTS_ASYNC_WRITE = True
    EXTENSIONS = ZARR_EXTENSIONS
    DEFAULT_EXTENSION = ".zarr"
    ALLOWED_MODE = ZARR_XARRAY_ALLOWED_MODES

    def write(
        self,
        dtree: DataTree,
        filename_or_obj: str | Path | Any,
        *,
        zarr_format: ZarrFormat | None = None,
        encoding: Mapping[Hashable, Any] | None = None,
        use_obstore: bool = False,
        default_codec: BloscSpec | Any = None,
        **kwargs: Any,
    ) -> Any:
        """Write a DataTree one node at a time to a local filesystem Zarr product."""
        zarr_format = resolve_zarr_format(zarr_format)
        encoding = replace_blosc_codec(encoding, zarr_format=zarr_format) if encoding is not None else encoding
        default_codec = (
            replace_blosc_codec(default_codec, zarr_format=zarr_format) if default_codec is not None else default_codec
        )
        self._reject_s3_target(filename_or_obj)
        logging.getLogger("eopf.store.xarray_zarr_writer").warning(
            "Experimental feature: cpm_zarr_subdatatree writes one DataTree node at a time and is supported "
            "only for local filesystem Zarr targets. Behavior may change in a future release.",
        )
        if kwargs.get("compute") is False:
            raise NotImplementedError("cpm_zarr_subdatatree does not support compute=False")
        return self._write_by_subdatatree(
            dtree=dtree,
            filename_or_obj=filename_or_obj,
            zarr_format=zarr_format,
            encoding=encoding,
            default_codec=default_codec,
            **kwargs,
        )

    def validate_write_options(
        self,
        filename_or_obj: str | Path | Any,
        use_obstore: bool = False,
        **kwargs: Any,
    ) -> None:
        """Validate sub-DataTree writer options without writing data."""
        if use_obstore:
            raise NotImplementedError(
                "use_obstore=True is not supported by cpm_zarr_subdatatree.",
            )

        super().validate_write_options(filename_or_obj, **kwargs)
        self._reject_s3_target(filename_or_obj)
        if kwargs.get("compute") is False:
            raise NotImplementedError("cpm_zarr_subdatatree does not support compute=False")

    def _write_by_subdatatree(
        self,
        dtree: DataTree,
        filename_or_obj: str | Path | Any,
        zarr_format: ZarrFormat,
        encoding: Mapping[Hashable, Any] | None = None,
        default_codec: BloscSpec | Any = None,
        **kwargs: Any,
    ) -> Any:
        """Materialize and write one DataTree node at a time to a Zarr product."""
        mode = kwargs.get("mode", "w")
        base_group = kwargs.pop("group", None)
        wrote_node = False
        results: list[Any] = []
        for node in dtree.subtree:
            if self._is_empty_datatree_node(node):
                continue
            node_mode = mode if not wrote_node else "a"
            node_group = self._node_zarr_group(base_group=base_group, node=node)
            if self._is_attrs_only_datatree_node(node):
                results.append(
                    self._write_zarr_node_attrs(
                        filename_or_obj=filename_or_obj,
                        node=node,
                        mode=node_mode,
                        zarr_format=zarr_format,
                        group_path=node_group,
                    ),
                )
                wrote_node = True
                continue
            node_kwargs = dict(kwargs)
            node_kwargs["mode"] = node_mode
            if node_group is not None:
                node_kwargs["group"] = node_group
            results.append(
                self._write_node_dataset(
                    node=node,
                    filename_or_obj=filename_or_obj,
                    zarr_format=zarr_format,
                    encoding=encoding,
                    default_codec=default_codec,
                    **node_kwargs,
                ),
            )
            wrote_node = True

        if not wrote_node:
            return EODataTreeZarrWriter().write(
                dtree=DataTree(name=dtree.name, dataset=dtree.to_dataset().compute()),
                filename_or_obj=filename_or_obj,
                zarr_format=zarr_format,
                encoding=encoding,
                default_codec=default_codec,
                group=base_group,
                **kwargs,
            )
        return self._aggregate_results(results)

    @staticmethod
    def _reject_s3_target(filename_or_obj: str | Path | Any) -> None:
        """Reject direct S3 targets for sub-DataTree writes."""
        is_s3_path = isinstance(filename_or_obj, str) and filename_or_obj.startswith("s3://")
        is_s3_any_path = isinstance(filename_or_obj, AnyPath) and filename_or_obj.protocol == "s3"
        if is_s3_path or is_s3_any_path:
            raise NotImplementedError(
                "sub-DataTree writers only support local filesystem Zarr targets; direct S3 targets are not "
                "supported. Use S3 output staging or write without write_by_subdatatree.",
            )

    @staticmethod
    def _node_zarr_group(*, base_group: str | None, node: DataTree) -> str | None:
        """Return the target Zarr group for one DataTree node."""
        node_group = EODataTreeSubDataTreeZarrWriter._zarr_group_from_datatree_path(node.path)
        if base_group is None:
            return node_group
        if node_group is None:
            return base_group
        return f"{base_group.strip('/')}/{node_group}"

    @staticmethod
    def _zarr_group_from_datatree_path(path: str) -> str | None:
        """Return the Zarr group name corresponding to a DataTree path."""
        group = path.strip("/")
        if not group:
            return None
        return group

    @staticmethod
    def _aggregate_results(results: list[Any]) -> Any:
        """Return a single result for a sequence of node write results."""
        if not EODataTreeSubDataTreeZarrWriter._has_dask_delayed(results):
            return results

        from dask import delayed  # pylint: disable=import-outside-toplevel

        return delayed(list)(results)

    @staticmethod
    def _has_dask_delayed(results: list[Any]) -> bool:
        """Return whether any node write result is a Dask delayed object."""
        if not module_available("dask"):
            return False

        from dask.delayed import Delayed  # pylint: disable=import-outside-toplevel

        return any(isinstance(result, Delayed) for result in results)

    @staticmethod
    def _uses_shared_temporary_folder() -> bool:
        """Check that both temporary paths refer to the same shared local directory."""
        config = EOConfiguration()
        if not config.get("triggering__temporary_shared", False):
            return False
        folder = config.get("temporary__folder")
        local_folder = config.get("temporary__folder_local")
        if folder is None or local_folder is None:
            return False
        temporary_path = AnyPath.cast(folder)
        local_path = AnyPath.cast(local_folder)
        return (
            temporary_path.islocal()
            and local_path.islocal()
            and Path(temporary_path.fs_path).resolve() == Path(local_path.fs_path).resolve()
        )

    def _write_node_dataset(
        self,
        *,
        node: DataTree,
        filename_or_obj: str | Path | Any,
        zarr_format: ZarrFormat,
        encoding: Mapping[Hashable, Any] | None,
        default_codec: BloscSpec | Any,
        **kwargs: Any,
    ) -> Any:
        """Materialize one DataTree node and write its Dataset to the requested Zarr group."""
        dataset = node.to_dataset()
        if not self._uses_shared_temporary_folder():
            dataset = dataset.compute()
        used_write_kwargs = self._get_node_dataset_write_kwargs(
            filename_or_obj=filename_or_obj,
            node=node,
            zarr_format=zarr_format,
            encoding=encoding,
            default_codec=default_codec,
            **kwargs,
        )
        try:
            logger = logging.getLogger("eopf.store.xarray_zarr_writer")
            write_started_at = time.perf_counter()
            res = dataset.to_zarr(store=filename_or_obj, **used_write_kwargs)
            logger.info(
                "Prepared Zarr node write to %s group %s in %.2fs (compute=%s)",
                filename_or_obj,
                used_write_kwargs.get("group", "/"),
                time.perf_counter() - write_started_at,
                used_write_kwargs.get("compute", True),
            )
            return res
        except ContainsGroupError as e:
            raise EOStoreProductAlreadyExistsError(f"Product already exists in {filename_or_obj}") from e

    def _get_node_dataset_write_kwargs(
        self,
        *,
        filename_or_obj: str | Path | Any,
        node: DataTree,
        zarr_format: ZarrFormat,
        encoding: Mapping[Hashable, Any] | None,
        default_codec: BloscSpec | Any,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Build xarray Dataset.to_zarr kwargs for one DataTree node."""
        node_tree = DataTree(name=node.name, dataset=node.to_dataset())
        user_node_encoding = (
            self._user_encoding_for_node(node=node, encoding=encoding) if encoding is not None else None
        )
        used_write_kwargs = get_xarray_zarr_write_kwargs(
            filename_or_obj=filename_or_obj,
            value=node_tree,
            zarr_format=zarr_format,
            encoding={"/": user_node_encoding} if user_node_encoding is not None else None,
            default_codec=default_codec,
            **kwargs,
        )
        if "encoding" in used_write_kwargs:
            used_write_kwargs["encoding"] = used_write_kwargs["encoding"].get("/", {})
        return used_write_kwargs

    @staticmethod
    def _user_encoding_for_node(
        *,
        node: DataTree,
        encoding: Mapping[Hashable, Any],
    ) -> Mapping[Hashable, Any]:
        """Select the user-provided encoding relevant to one DataTree node."""
        if node.path in encoding:
            node_encoding = encoding[node.path]
            if isinstance(node_encoding, Mapping):
                return node_encoding
            return {}
        if any(isinstance(key, str) and key.startswith("/") for key in encoding):
            return {}
        return encoding

    @staticmethod
    def _is_empty_datatree_node(node: DataTree) -> bool:
        """Return whether a DataTree node has nothing to persist on its own."""
        return not node.data_vars and not node.coords and not node.attrs

    @staticmethod
    def _is_attrs_only_datatree_node(node: DataTree) -> bool:
        """Return whether a DataTree node only carries group attributes."""
        return bool(node.attrs) and not node.data_vars and not node.coords

    @staticmethod
    def _write_zarr_node_attrs(
        *,
        filename_or_obj: str | Path | Any,
        node: DataTree,
        mode: str,
        zarr_format: ZarrFormat,
        group_path: str | None,
    ) -> None:
        """Write attributes for a metadata-only Zarr group."""
        import zarr  # pylint: disable=import-outside-toplevel

        logger = logging.getLogger("eopf.store.xarray_zarr_writer")
        write_started_at = time.perf_counter()
        root = zarr.open_group(filename_or_obj, mode=cast(Any, mode), zarr_format=zarr_format)
        group = root
        if group_path is not None:
            for part in group_path.split("/"):
                group = group.require_group(part)
        group.attrs.update(cast(Any, dict(node.attrs)))
        logger.info(
            "Prepared Zarr attrs-only group %s in %s in %.2fs",
            group_path or "/",
            filename_or_obj,
            time.perf_counter() - write_started_at,
        )
