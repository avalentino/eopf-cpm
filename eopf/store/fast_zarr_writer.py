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
fast_zarr_writer.py

Direct Zarr writer for metadata-heavy DataTree products.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Hashable, Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, cast

import numpy as np
from xarray import DataTree

from eopf.common.file_utils import AnyPath, resolve_zarr_format, s3_zarr_to_obstore
from eopf.common.json_utils import RESTRICTED_ATTRS
from eopf.common.type_utils import module_available
from eopf.common.types import ZarrFormat
from eopf.common.xarray_utils import (
    ZARR_XARRAY_ALLOWED_MODES,
    get_xarray_zarr_write_kwargs,
)
from eopf.common.yaml_codecs import BloscSpec, replace_blosc_codec
from eopf.store.abstract import EOWriter
from eopf.store.constants import ZARR_EXTENSIONS
from eopf.store.writer_registry import EOWriterRegistry

logger = logging.getLogger("eopf.store.fast_zarr_writer")

FAST_ZARR_SUPPORTED_MODES = ("w", "w-")
FAST_ZARR_SUPPORTED_ENCODING_KEYS = {
    "_FillValue",
    "chunks",
    "compressor",
    "compressors",
    "dtype",
    "fill_value",
}


@dataclass(frozen=True)
class _FastZarrWriteOptions:
    zarr_format: ZarrFormat
    encoding: Mapping[Hashable, Any] | None
    mode: str
    compute: bool
    group: str | None
    use_obstore: bool
    consolidated: bool
    storage_options: dict[str, Any]


@EOWriterRegistry.register("fast_zarr", discoverable_by_target=False)
class EODataTreeFastZarrWriter(EOWriter):
    """
    Direct Zarr writer selected explicitly with ``engine="fast_zarr"``.

    Experimental feature: this writer is not a stable replacement for
    ``engine="cpm_zarr"`` and its supported API may still change.

    This writer is optimized for creating metadata-heavy DataTree products by
    bypassing xarray's Zarr metadata writer. The approach is inspired by the
    ACRI-ST FastZarrStore idea.

    Supported xarray-style options are intentionally narrow:

    - ``mode`` is limited to ``"w"`` and ``"w-"``.
    - ``compute``, ``group``, ``consolidated``, ``storage_options``,
      ``default_codec``, and ``zarr_format`` are supported.
    - Use ``engine="fast_zarr_subdatatree"`` to flush one DataTree node at a time.
    - ``use_obstore`` is accepted for S3-backed Zarr stores.
    - ``encoding`` is supported only for ``chunks``, ``dtype``, ``_FillValue``,
      ``fill_value``, ``compressor``, and ``compressors``.

    Other xarray Zarr options are rejected explicitly; use
    ``engine="cpm_zarr"`` for the full xarray API.
    """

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
        **kwargs: Any,
    ) -> Any:
        """
        Write a DataTree through direct Zarr API calls.

        Parameters follow the xarray writer where supported. ``compute=False``
        writes metadata immediately and returns a Dask delayed object for array
        data writes.
        """
        return self._write_direct_zarr(
            dtree=dtree,
            filename_or_obj=filename_or_obj,
            zarr_format=zarr_format,
            encoding=encoding,
            default_codec=default_codec,
            write_by_subdatatree=False,
            **kwargs,
        )

    def validate_write_options(
        self,
        filename_or_obj: str | Path | Any,
        *,
        zarr_format: ZarrFormat | None = None,
        encoding: Mapping[Hashable, Any] | None = None,
        default_codec: BloscSpec | Any = None,
        **kwargs: Any,
    ) -> None:
        """Validate direct Zarr writer options without opening the output store."""
        super().validate_write_options(filename_or_obj, **kwargs)
        self._write_options(
            dtree=DataTree(name="validation"),
            filename_or_obj=filename_or_obj,
            zarr_format=zarr_format,
            encoding=encoding,
            default_codec=default_codec,
            write_by_subdatatree=False,
            **kwargs,
        )

    def _write_direct_zarr(
        self,
        *,
        dtree: DataTree,
        filename_or_obj: str | Path | Any,
        zarr_format: ZarrFormat | None,
        encoding: Mapping[Hashable, Any] | None,
        default_codec: BloscSpec | Any,
        write_by_subdatatree: bool,
        **kwargs: Any,
    ) -> Any:
        """Write a DataTree through direct Zarr API calls."""
        import zarr  # pylint: disable=import-outside-toplevel

        options = self._write_options(
            dtree=dtree,
            filename_or_obj=filename_or_obj,
            zarr_format=zarr_format,
            encoding=encoding,
            default_codec=default_codec,
            write_by_subdatatree=write_by_subdatatree,
            **kwargs,
        )
        self._warn_experimental_fast_zarr()
        store = self._zarr_store(
            filename_or_obj=filename_or_obj,
            storage_options=options.storage_options,
            use_obstore=options.use_obstore,
        )
        write_started_at = time.perf_counter()
        root = zarr.open_group(store, mode=cast(Any, options.mode), zarr_format=options.zarr_format)
        writer = _DirectDataTreeZarrWriter(
            root=root,
            zarr_format=options.zarr_format,
            encoding=options.encoding,
            base_group=options.group,
        )
        result = writer.write(dtree, compute=options.compute, write_by_subdatatree=write_by_subdatatree)
        result = self._finalize_metadata(
            result=result,
            store=store,
            compute=options.compute,
            consolidated=options.consolidated,
            zarr_format=options.zarr_format,
        )

        logger.info(
            "Prepared fast Zarr write to %s in %.2fs (compute=%s, write_by_subdatatree=%s)",
            filename_or_obj,
            time.perf_counter() - write_started_at,
            options.compute,
            write_by_subdatatree,
        )
        return result

    @staticmethod
    def _warn_experimental_fast_zarr() -> None:
        """Warn that the direct fast Zarr writer is experimental."""
        logger.warning(
            "Experimental feature: fast_zarr is a narrow performance writer and is not a stable replacement for "
            "engine='cpm_zarr'. Behavior may change in a future release.",
        )

    @staticmethod
    def _warn_experimental_subdatatree() -> None:
        """Warn that sub-DataTree writing is experimental and local-target oriented."""
        logger.warning(
            "Experimental feature: fast_zarr_subdatatree writes one DataTree node at a time and is supported "
            "only for local filesystem Zarr targets. Behavior may change in a future release.",
        )

    @staticmethod
    def _reject_s3_write_by_subdatatree(filename_or_obj: str | Path | Any) -> None:
        """Reject direct S3 targets for sub-DataTree writes."""
        is_s3_path = isinstance(filename_or_obj, str) and filename_or_obj.startswith("s3://")
        is_s3_any_path = isinstance(filename_or_obj, AnyPath) and filename_or_obj.protocol == "s3"
        if is_s3_path or is_s3_any_path:
            raise NotImplementedError(
                "sub-DataTree writers only support local filesystem Zarr targets; direct S3 targets are not "
                "supported. Use S3 output staging or write without write_by_subdatatree.",
            )

    def _write_options(
        self,
        *,
        dtree: DataTree,
        filename_or_obj: str | Path | Any,
        zarr_format: ZarrFormat | None,
        encoding: Mapping[Hashable, Any] | None,
        default_codec: BloscSpec | Any,
        write_by_subdatatree: bool,
        **kwargs: Any,
    ) -> _FastZarrWriteOptions:
        """Resolve and validate direct Zarr write options."""
        resolved_zarr_format = resolve_zarr_format(zarr_format)
        resolved_encoding = (
            replace_blosc_codec(encoding, zarr_format=resolved_zarr_format) if encoding is not None else encoding
        )
        resolved_default_codec = (
            replace_blosc_codec(default_codec, zarr_format=resolved_zarr_format)
            if default_codec is not None
            else default_codec
        )
        used_write_kwargs = get_xarray_zarr_write_kwargs(
            filename_or_obj=filename_or_obj,
            value=dtree,
            zarr_format=resolved_zarr_format,
            encoding=resolved_encoding if resolved_encoding is not None or resolved_default_codec is not None else None,
            default_codec=resolved_default_codec,
            **kwargs,
        )
        storage_options = self._direct_zarr_storage_options(
            dict(used_write_kwargs.pop("storage_options", {})),
        )
        mode = cast(str, used_write_kwargs.pop("mode", "w"))
        compute = cast(bool, used_write_kwargs.pop("compute", True))
        group = cast(str | None, used_write_kwargs.pop("group", None))
        use_obstore = cast(bool, used_write_kwargs.pop("use_obstore", False))
        consolidated = bool(used_write_kwargs.pop("consolidated", resolved_zarr_format != 3))
        used_write_kwargs.pop("zarr_format", None)
        used_encoding = cast(Mapping[Hashable, Any] | None, used_write_kwargs.pop("encoding", None))
        self._reject_unsupported_kwargs(used_write_kwargs)
        self._reject_unsupported_mode(mode)
        self._reject_unsupported_encoding(used_encoding)
        if write_by_subdatatree and not compute:
            raise NotImplementedError("write_by_subdatatree does not support compute=False")
        return _FastZarrWriteOptions(
            zarr_format=resolved_zarr_format,
            encoding=used_encoding,
            mode=mode,
            compute=compute,
            group=group,
            use_obstore=use_obstore,
            consolidated=consolidated,
            storage_options=storage_options,
        )

    @staticmethod
    def _zarr_store(
        *,
        filename_or_obj: str | Path | Any,
        storage_options: dict[str, Any],
        use_obstore: bool,
    ) -> Any:
        """Return the Zarr store used by the direct writer."""
        if isinstance(filename_or_obj, (str, Path, AnyPath)):
            path = AnyPath.cast(filename_or_obj, **storage_options)
            return path.to_zarr_store(use_obstore=use_obstore)
        return filename_or_obj

    @staticmethod
    def _finalize_metadata(
        *,
        result: Any,
        store: Any,
        compute: bool,
        consolidated: bool,
        zarr_format: ZarrFormat,
    ) -> Any:
        """Consolidate Zarr v2 metadata immediately or after a delayed write."""
        import zarr  # pylint: disable=import-outside-toplevel

        if consolidated and zarr_format != 3:
            if compute:
                zarr.consolidate_metadata(store)
            elif result is not None:
                result = _consolidate_metadata_after(result, store)
            else:
                zarr.consolidate_metadata(store)
        return result

    @staticmethod
    def _direct_zarr_storage_options(storage_options: dict[str, Any]) -> dict[str, Any]:
        """Adapt xarray-resolved storage options for direct AnyPath/Zarr use."""
        storage_options.pop("skip_instance_cache", None)
        return storage_options

    @staticmethod
    def _reject_unsupported_kwargs(kwargs: Mapping[str, Any]) -> None:
        """Fail loudly for xarray Zarr features this direct writer does not implement."""
        if not kwargs:
            return
        unsupported = ", ".join(sorted(str(key) for key in kwargs))
        raise NotImplementedError(
            "fast_zarr does not support these xarray Zarr keyword arguments: "
            f"{unsupported}. Use engine='cpm_zarr' for the full xarray Zarr API.",
        )

    @staticmethod
    def _reject_unsupported_mode(mode: str) -> None:
        """Fail loudly for Zarr write modes this direct writer does not implement."""
        if mode in FAST_ZARR_SUPPORTED_MODES:
            return
        supported = ", ".join(repr(supported_mode) for supported_mode in FAST_ZARR_SUPPORTED_MODES)
        raise NotImplementedError(
            f"fast_zarr only supports mode {supported}; got {mode!r}. "
            "Use engine='cpm_zarr' for append or partial update writes.",
        )

    @staticmethod
    def _reject_unsupported_encoding(encoding: Mapping[Hashable, Any] | None) -> None:
        """Fail loudly for xarray encoding keys this direct writer does not implement."""
        if encoding is None:
            return
        unsupported: set[str] = set()
        EODataTreeFastZarrWriter._collect_unsupported_encoding_keys(encoding, unsupported=unsupported)
        if not unsupported:
            return
        unsupported_keys = ", ".join(sorted(unsupported))
        supported_keys = ", ".join(sorted(FAST_ZARR_SUPPORTED_ENCODING_KEYS))
        raise NotImplementedError(
            "fast_zarr does not support these encoding keys: "
            f"{unsupported_keys}. Supported encoding keys are: {supported_keys}. "
            "Use engine='cpm_zarr' for the full xarray encoding API.",
        )

    @staticmethod
    def _collect_unsupported_encoding_keys(value: Mapping[Hashable, Any], *, unsupported: set[str]) -> None:
        for key, nested_value in value.items():
            if isinstance(nested_value, Mapping):
                nested_keys = set(nested_value)
                if nested_keys & FAST_ZARR_SUPPORTED_ENCODING_KEYS:
                    unsupported.update(
                        str(nested_key) for nested_key in nested_keys - FAST_ZARR_SUPPORTED_ENCODING_KEYS
                    )
                else:
                    EODataTreeFastZarrWriter._collect_unsupported_encoding_keys(
                        nested_value,
                        unsupported=unsupported,
                    )
            elif str(key) not in FAST_ZARR_SUPPORTED_ENCODING_KEYS:
                unsupported.add(str(key))


def _consolidate_metadata_after(write_result: Any, store: Any) -> Any:
    """Return a Dask task that consolidates Zarr v2 metadata after array writes."""
    from dask import delayed  # pylint: disable=import-outside-toplevel

    @delayed
    def consolidate_after(result: Any) -> Any:
        import zarr  # pylint: disable=import-outside-toplevel

        zarr.consolidate_metadata(store)
        return result

    return consolidate_after(write_result)


@EOWriterRegistry.register("fast_zarr_subdatatree", discoverable_by_target=False)
class EODataTreeFastSubDataTreeZarrWriter(EODataTreeFastZarrWriter):
    """Experimental direct Zarr writer that flushes one DataTree node at a time."""

    def write(
        self,
        dtree: DataTree,
        filename_or_obj: str | Path | Any,
        *,
        zarr_format: ZarrFormat | None = None,
        encoding: Mapping[Hashable, Any] | None = None,
        use_obstore: bool = True,
        default_codec: BloscSpec | Any = None,
        **kwargs: Any,
    ) -> Any:
        """Write a DataTree one node at a time through direct Zarr API calls."""
        self._reject_s3_write_by_subdatatree(filename_or_obj)
        self._warn_experimental_subdatatree()
        zarr_format = resolve_zarr_format(zarr_format)
        logger = logging.getLogger("eopf.store.xarray_zarr_writer")
        if use_obstore:
            logger.info(
                "Obstore is enabled by default. "
                "If you encounter any issues with this backend, "
                "you can disable it by setting 'use_obstore=False'.",
            )
            used_write_kwargs = get_xarray_zarr_write_kwargs(
                filename_or_obj=filename_or_obj,
                value=dtree,
                zarr_format=zarr_format,
                encoding=encoding,
                default_codec=default_codec,
                **kwargs,
            )
            filename_or_obj = s3_zarr_to_obstore(
                filename_or_obj,
                storage_options=used_write_kwargs.get("storage_options"),
                read_only=False,
            )
            used_write_kwargs.pop("storage_options", None)
        return self._write_direct_zarr(
            dtree=dtree,
            filename_or_obj=filename_or_obj,
            zarr_format=zarr_format,
            encoding=encoding,
            default_codec=default_codec,
            write_by_subdatatree=True,
            **kwargs,
        )

    def validate_write_options(
        self,
        filename_or_obj: str | Path | Any,
        *,
        zarr_format: ZarrFormat | None = None,
        encoding: Mapping[Hashable, Any] | None = None,
        default_codec: BloscSpec | Any = None,
        **kwargs: Any,
    ) -> None:
        """Validate direct sub-DataTree Zarr writer options without opening the output store."""
        super().validate_write_options(
            filename_or_obj,
            zarr_format=zarr_format,
            encoding=encoding,
            default_codec=default_codec,
            **kwargs,
        )
        self._reject_s3_write_by_subdatatree(filename_or_obj)
        self._write_options(
            dtree=DataTree(name="validation"),
            filename_or_obj=filename_or_obj,
            zarr_format=zarr_format,
            encoding=encoding,
            default_codec=default_codec,
            write_by_subdatatree=True,
            **kwargs,
        )


class _DirectDataTreeZarrWriter:
    """Small direct Zarr writer extracted from the legacy fast store writer."""

    def __init__(
        self,
        *,
        root: Any,
        zarr_format: ZarrFormat,
        encoding: Mapping[Hashable, Any] | None,
        base_group: str | None,
    ) -> None:
        self.root = root
        self.zarr_format = zarr_format
        self.encoding = encoding
        self.base_group = base_group.strip("/") if base_group is not None else None
        self._dask_sources: list[Any] = []
        self._dask_targets: list[Any] = []

    def write(self, dtree: DataTree, *, compute: bool, write_by_subdatatree: bool) -> Any:
        for node in dtree.subtree:
            group_path = self._node_group_path(node)
            group = self._require_group(group_path)
            group.attrs.update(
                {str(key): value for key, value in node.attrs.items() if str(key) not in RESTRICTED_ATTRS},
            )
            for variable_name, data_array in node.ds.variables.items():
                self._write_data_array(
                    group=group,
                    group_path=group_path,
                    variable_name=str(variable_name),
                    data_array=data_array,
                )
            if write_by_subdatatree:
                self._write_dask_arrays(compute=True)
        return self._write_dask_arrays(compute=compute)

    def _write_data_array(
        self,
        *,
        group: Any,
        group_path: str | None,
        variable_name: str,
        data_array: Any,
    ) -> None:
        array_data = data_array.data
        shape = tuple(data_array.shape)
        variable_encoding = self._variable_encoding(group_path=group_path, variable_name=variable_name)
        dtype = variable_encoding.get("dtype", getattr(array_data, "dtype", data_array.dtype))
        chunks = self._chunks(array_data=array_data, shape=shape, encoding=variable_encoding)
        attrs = self._array_attrs(data_array)
        create_kwargs = self._create_array_kwargs(
            shape=shape,
            dtype=dtype,
            chunks=chunks,
            attrs=attrs,
            dims=tuple(str(dim) for dim in data_array.dims),
            encoding=variable_encoding,
        )
        zarr_array = group.create_array(variable_name, overwrite=True, **create_kwargs)
        if self._is_dask_array(array_data):
            self._dask_sources.append(array_data)
            self._dask_targets.append(zarr_array)
            return
        zarr_array[:] = np.asarray(array_data)

    def _write_dask_arrays(self, *, compute: bool) -> Any:
        if not self._dask_sources:
            return None
        import dask.array as da  # pylint: disable=import-outside-toplevel

        sources = self._dask_sources
        targets = self._dask_targets
        self._dask_sources = []
        self._dask_targets = []
        return da.store(sources, targets, lock=False, compute=compute)

    def _require_group(self, group_path: str | None) -> Any:
        group = self.root
        if group_path is None:
            return group
        for part in PurePosixPath(group_path).parts:
            group = group.require_group(part)
        return group

    def _node_group_path(self, node: DataTree) -> str | None:
        node_group = node.path.strip("/")
        if self.base_group is None:
            return node_group or None
        if not node_group:
            return self.base_group
        return f"{self.base_group}/{node_group}"

    def _variable_encoding(self, *, group_path: str | None, variable_name: str) -> dict[str, Any]:
        if self.encoding is None:
            return {}

        group_key = f"/{group_path}" if group_path else "/"
        node_encoding = self.encoding.get(group_key)
        if isinstance(node_encoding, Mapping):
            value = node_encoding.get(variable_name, {})
            return dict(value) if isinstance(value, Mapping) else {}

        if any(isinstance(key, str) and key.startswith("/") for key in self.encoding):
            return {}

        value = self.encoding.get(variable_name, {})
        return dict(value) if isinstance(value, Mapping) else {}

    def _array_attrs(self, data_array: Any) -> dict[str, Any]:
        attrs = {str(key): value for key, value in data_array.attrs.items() if str(key) not in RESTRICTED_ATTRS}
        if self.zarr_format == 2:
            attrs["_ARRAY_DIMENSIONS"] = [str(dim) for dim in data_array.dims]
        return attrs

    @staticmethod
    def _chunks(*, array_data: Any, shape: tuple[int, ...], encoding: Mapping[str, Any]) -> Any:
        if "chunks" in encoding and encoding["chunks"] is not None:
            chunks = encoding["chunks"]
            return tuple(chunks) if isinstance(chunks, (list, tuple)) else chunks
        if hasattr(array_data, "chunks") and array_data.chunks is not None:
            return tuple(int(chunk_axis[0]) for chunk_axis in array_data.chunks)
        return shape if shape else None

    def _create_array_kwargs(
        self,
        *,
        shape: tuple[int, ...],
        dtype: Any,
        chunks: tuple[int, ...] | None,
        attrs: dict[str, Any],
        dims: tuple[str, ...],
        encoding: Mapping[str, Any],
    ) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "shape": shape,
            "dtype": dtype,
            "chunks": chunks,
            "attributes": attrs,
        }
        fill_value = encoding.get("_FillValue", encoding.get("fill_value"))
        if fill_value is not None:
            kwargs["fill_value"] = fill_value
        elif self.zarr_format == 2:
            kwargs["fill_value"] = None
        if self.zarr_format == 3:
            kwargs["dimension_names"] = dims
            if "compressors" in encoding:
                kwargs["compressors"] = self._v3_compressors(encoding["compressors"])
            elif "compressor" in encoding:
                kwargs["compressors"] = self._v3_compressors(encoding["compressor"])
        elif "compressor" in encoding:
            kwargs["compressor"] = encoding["compressor"]
        return kwargs

    @staticmethod
    def _v3_compressors(compressors: Any) -> Any:
        if compressors is None:
            return None
        if isinstance(compressors, str) and compressors == "auto":
            return compressors
        if isinstance(compressors, (list, tuple)):
            return compressors
        return [compressors]

    @staticmethod
    def _is_dask_array(array_data: Any) -> bool:
        if not module_available("dask"):
            return False
        import dask.array as da  # pylint: disable=import-outside-toplevel

        return isinstance(array_data, da.Array)
