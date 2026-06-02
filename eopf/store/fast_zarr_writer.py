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
fast_zarr_writer.py

Direct Zarr writer for metadata-heavy DataTree products.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Hashable, Mapping
from pathlib import Path, PurePosixPath
from typing import Any, cast

import numpy as np
from xarray import DataTree

from eopf.common.file_utils import AnyPath
from eopf.common.json_utils import encode_all_attrs
from eopf.common.type_utils import installed_zarr_format, module_available
from eopf.common.types import ZarrFormat, ensure_zarr_format
from eopf.common.xarray_utils import (
    ZARR_XARRAY_ALLOWED_MODES,
    get_xarray_zarr_write_kwargs,
)
from eopf.common.yaml_codecs import BloscSpec, replace_blosc_codec
from eopf.config.config import EOConfiguration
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


@EOWriterRegistry.register("fast_zarr", discoverable_by_target=False)
class EODataTreeFastZarrWriter(EOWriter):
    """
    Direct Zarr writer selected explicitly with ``engine="fast_zarr"``.

    This writer is optimized for creating metadata-heavy DataTree products by
    bypassing xarray's Zarr metadata writer. The approach is inspired by the
    ACRI-ST FastZarrStore idea.

    Supported xarray-style options are intentionally narrow:

    - ``mode`` is limited to ``"w"`` and ``"w-"``.
    - ``compute``, ``group``, ``consolidated``, ``storage_options``,
      ``default_codec``, and ``zarr_format`` are supported.
    - ``use_obstore`` is accepted for S3-backed Zarr stores.
    - ``encoding`` is supported only for ``chunks``, ``dtype``, ``_FillValue``,
      ``fill_value``, ``compressor``, and ``compressors``.

    Other xarray Zarr options are rejected explicitly; use
    ``engine="cpm_zarr"`` for the full xarray API.
    """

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
        import zarr  # pylint: disable=import-outside-toplevel

        zarr_format = self._resolve_zarr_format(zarr_format)
        encoding = replace_blosc_codec(encoding, zarr_format=zarr_format) if encoding is not None else encoding
        default_codec = (
            replace_blosc_codec(default_codec, zarr_format=zarr_format) if default_codec is not None else default_codec
        )
        used_write_kwargs = get_xarray_zarr_write_kwargs(
            filename_or_obj=filename_or_obj,
            value=dtree,
            zarr_format=zarr_format,
            encoding=encoding if encoding is not None or default_codec is not None else None,
            default_codec=default_codec,
            **kwargs,
        )

        storage_options = self._direct_zarr_storage_options(
            dict(used_write_kwargs.pop("storage_options", {})),
        )
        mode = cast(str, used_write_kwargs.pop("mode", "w"))
        compute = cast(bool, used_write_kwargs.pop("compute", True))
        group = cast(str | None, used_write_kwargs.pop("group", None))
        use_obstore = cast(bool, used_write_kwargs.pop("use_obstore", False))
        consolidated = bool(used_write_kwargs.pop("consolidated", zarr_format != 3))
        used_write_kwargs.pop("zarr_format", None)
        used_encoding = cast(Mapping[Hashable, Any] | None, used_write_kwargs.pop("encoding", None))
        self._reject_unsupported_kwargs(used_write_kwargs)
        self._reject_unsupported_mode(mode)
        self._reject_unsupported_encoding(used_encoding)

        if isinstance(filename_or_obj, (str, Path, AnyPath)):
            path = AnyPath.cast(filename_or_obj, **storage_options)
            store = path.to_zarr_store(use_obstore=use_obstore)
        else:
            store = filename_or_obj

        write_started_at = time.perf_counter()
        root = zarr.open_group(store, mode=cast(Any, mode), zarr_format=zarr_format)
        writer = _DirectDataTreeZarrWriter(
            root=root,
            zarr_format=zarr_format,
            encoding=used_encoding,
            base_group=group,
        )
        result = writer.write(dtree, compute=compute)
        if consolidated and zarr_format != 3:
            if compute:
                zarr.consolidate_metadata(store)
            elif result is not None:
                result = _consolidate_metadata_after(result, store)
            else:
                zarr.consolidate_metadata(store)

        logger.info(
            "Prepared fast Zarr write to %s in %.2fs (compute=%s)",
            filename_or_obj,
            time.perf_counter() - write_started_at,
            compute,
        )
        return result

    @staticmethod
    def _resolve_zarr_format(zarr_format: ZarrFormat | None) -> ZarrFormat:
        """Return the configured Zarr format."""
        if zarr_format is not None:
            return zarr_format
        if EOConfiguration().has_value("zarr__format"):
            return ensure_zarr_format(int(EOConfiguration().zarr__format))
        return ensure_zarr_format(installed_zarr_format())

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

    def write(self, dtree: DataTree, *, compute: bool) -> Any:
        for node in dtree.subtree:
            group_path = self._node_group_path(node)
            group = self._require_group(group_path)
            group.attrs.update(self._encoded_attrs(node.attrs))
            for variable_name, data_array in node.ds.variables.items():
                self._write_data_array(
                    group=group,
                    group_path=group_path,
                    variable_name=str(variable_name),
                    data_array=data_array,
                )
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

        return da.store(self._dask_sources, self._dask_targets, lock=False, compute=compute)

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
        attrs = self._encoded_attrs(data_array.attrs)
        if self.zarr_format == 2:
            attrs["_ARRAY_DIMENSIONS"] = [str(dim) for dim in data_array.dims]
        return attrs

    @staticmethod
    def _encoded_attrs(attrs: Mapping[Hashable, Any]) -> dict[str, Any]:
        return encode_all_attrs({str(key): value for key, value in attrs.items()})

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
