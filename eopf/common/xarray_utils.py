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
dtree_utils.py

datatree utils

"""

import json
from collections.abc import Hashable, Mapping, Sequence
from copy import deepcopy
from pathlib import Path
from typing import Any, Literal

import numpy as np
from numcodecs import Blosc
from xarray import DataArray, Dataset, DataTree
from xarray.backends.zarr import ZarrFormat

from eopf.common.file_utils import resolve_storage_options_from_secrets
from eopf.common.json_utils import decode_all_attrs
from eopf.common.type_utils import (
    BloscCnameLiteral,
    get_blosc_codec,
    installed_zarr_format,
    module_available,
    zarr_v3,
)
from eopf.config.config import EOConfiguration

EOConfiguration().register_requested_parameter(
    "zarr__format",
    param_is_optional=True,
    description="Set the zarr version to use",
)
# since the __getitem__ of stores can not return None
# one can use the NONE_EOV
NONE_Array: DataArray = DataArray(name="None")


def is_None_Array(ar: DataArray) -> bool:
    """DataArray used as replacement for None"""
    return ar.name == "None"


def is_attrs_only(da: DataArray) -> bool:
    return da.equals(DataArray(attrs=da.attrs))


def datatree_log_summary(dtree: DataTree) -> str:
    """
    Return a compact DataTree summary suitable for log messages.
    """
    dataset = dtree.ds
    data_var_count = len(dataset.data_vars) if dataset is not None else 0
    child_count = len(dtree.children)
    return f"name={dtree.name!r}, children={child_count}, data_vars={data_var_count}"


def split_key_to_group_var(key: str) -> tuple[str | None, str]:
    """
    Split accessor path into xarray group path and variable name.

    Examples
    --------
    "" -> (None, "")
    "/" -> (None, "")
    "var" -> (None, "var")
    "/group/var" -> ("/group", "var")
    "group/sub/var" -> ("/group/sub", "var")
    """
    normalized = key.strip()

    if normalized in ("", "/"):
        return None, ""

    normalized = normalized.strip("/")

    if "/" not in normalized:
        return None, normalized

    group_path, var_name = normalized.rsplit("/", 1)
    return f"/{group_path}", var_name


def decode_dataset_attrs(ds: Dataset) -> Dataset:
    """
    Decode dataset attrs
    """
    ds.attrs = decode_all_attrs(dict(ds.attrs))
    for var_name in ds.variables:
        ds[var_name].attrs = decode_all_attrs(dict(ds[var_name].attrs))
    return ds


def scalarize_dataarray_value(da: DataArray) -> Any:
    """
    Extract a representative scalar value from a DataArray.

    Rules:
    - 0-D array -> scalar
    - non-empty array -> first value
    - masked/NaN values are preserved as-is
    """
    data = da.values

    if np.ndim(data) == 0:
        return data.item() if hasattr(data, "item") else data

    if da.size == 0:
        return None

    first = data.reshape(-1)[0]
    return first.item() if hasattr(first, "item") else first


ZARR_XARRAY_ALLOWED_MODES: tuple[str, ...] = (
    "w",
    "w-",
    "r+",
    "a",
)

DEFAULT_COMPRESSION_ALGORITHM: BloscCnameLiteral = "zstd"
DEFAULT_COMPRESSION_LEVEL = 3
DEFAULT_SHUFFLE = Blosc.BITSHUFFLE


def _deep_merge_dicts(
    base: dict[Hashable, Any],
    override: Mapping[Hashable, Any],
) -> dict[Hashable, Any]:
    """
    Recursively merge ``override`` into ``base``.

    Rules
    -----
    - if both values are dict-like, merge recursively
    - otherwise, override replaces base
    """
    result = deepcopy(base)

    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, Mapping):
            result[key] = _deep_merge_dicts(result[key], value)
        else:
            result[key] = deepcopy(value)

    return result


def get_default_xarray_zarr_encoding(
    dtree_or_array: DataTree | DataArray,
    zarr_format: ZarrFormat,
    encoding: Mapping[Hashable, Any] | None = None,
    default_codec: Any = None,
) -> dict[Hashable, Any] | None:
    """
    Build an encoding dict suitable for xarray ``to_zarr()``, while allowing
    caller-provided partial encodings to override defaults.

    Parameters
    ----------
    default_codec : default codec to use it not user provided in encoding
    dtree_or_array : DataTree | DataArray
        Object for which to build the encoding.
    zarr_format : ZarrFormat
        Target Zarr format.
    encoding : mapping, optional
        Partial user encoding to merge on top of defaults.

        Expected shapes::

            # DataArray
            {array_name: {...}}

            # DataTree
            {
                "/group/path": {
                    "var1": {...},
                    "var2": {...},
                },
                ...
            }

    Returns
    -------
    dict[Hashable, Any]
        Encoding dictionary compatible with xarray ``to_zarr()``.

    Notes
    -----
    DataArray.to_zarr() expects:
        ``{data_array_name: {...}}``

    DataTree.to_zarr() expects:
        ``{group_path: {var_name: {...}, ...}, ...}``

    User-provided encoding overrides defaults only where specified.
    Missing variables keep the default encoding.
    """
    # If no encoding is provided don't put it and let dtree encoding attrs
    if encoding is None:
        return None

    compressors_dict_entry = "compressors" if zarr_v3() else "compressor"
    default_compressor = _get_default_codec(default_codec=default_codec, zarr_format=zarr_format)

    user_encoding: Mapping[Hashable, Any] = encoding or {}

    # ---------------------------------------------------------------
    # CASE 1 — DataArray encoding
    # ---------------------------------------------------------------
    if isinstance(dtree_or_array, DataArray):
        if dtree_or_array.name is None:
            raise ValueError("DataArray must have a .name to build encoding.")

        default_encoding = {
            dtree_or_array.name: {
                compressors_dict_entry: default_compressor,
            },
        }

        return _deep_merge_dicts(default_encoding, user_encoding)

    # ---------------------------------------------------------------
    # CASE 2 — DataTree encoding
    # ---------------------------------------------------------------
    if isinstance(dtree_or_array, DataTree):
        default_encoding = _get_datatree_default_encoding(
            compressors_dict_entry,
            default_compressor,
            dtree_or_array,
            zarr_format,
        )

        return _deep_merge_dicts(default_encoding, user_encoding)

    # ---------------------------------------------------------------
    # Invalid input
    # ---------------------------------------------------------------
    raise TypeError(f"get_default_xarray_zarr_encoding() requires DataTree or DataArray, not {type(dtree_or_array)}")


def _get_datatree_default_encoding(
    compressors_dict_entry: str,
    default_codec: Any,
    dtree_or_array: DataTree,
    zarr_format: Literal[2, 3],
) -> dict[Hashable, Any]:
    default_encoding: dict[Hashable, Any] = {}

    if dtree_or_array.data_vars:
        default_encoding[dtree_or_array.path] = {
            var_name: {
                compressors_dict_entry: default_codec,
            }
            for var_name in dtree_or_array.data_vars
        }

    for child in dtree_or_array.children.values():
        child_encoding = _get_datatree_default_encoding(
            compressors_dict_entry=compressors_dict_entry,
            dtree_or_array=child,
            default_codec=default_codec,
            zarr_format=zarr_format,
        )
        if child_encoding is not None:
            default_encoding = _deep_merge_dicts(default_encoding, child_encoding)
    return default_encoding


def _get_default_codec(*, zarr_format: ZarrFormat, default_codec: Any) -> Any:
    if default_codec is not None:
        return default_codec

    return get_blosc_codec(
        zarr_format=zarr_format,
        cname=DEFAULT_COMPRESSION_ALGORITHM,
        clevel=DEFAULT_COMPRESSION_LEVEL,
        shuffle=DEFAULT_SHUFFLE,
    )


def get_xarray_zarr_write_kwargs(
    *,
    filename_or_obj: str | Path | Any,
    value: DataTree | DataArray,
    zarr_format: ZarrFormat,
    encoding: Mapping[Hashable, Any] | None = None,
    default_codec: Any = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """

    Parameters
    ----------
    default_codec : default codec to use
    zarr_format
    encoding
    filename_or_obj
    value
    kwargs

    Returns
    -------

    """
    filename = _normalize_filename(filename_or_obj)

    used_write_kwargs: dict[str, Any] = {
        "compute": True,
        "mode": "w",
        "zarr_format": zarr_format,
    }
    if zarr_format != 3:
        used_write_kwargs["consolidated"] = True
    used_write_kwargs.update(kwargs)

    resolved_opts = _get_resolved_storage_options(filename, used_write_kwargs)

    if resolved_opts is not None:
        used_write_kwargs["storage_options"] = resolved_opts

    used_encoding = get_default_xarray_zarr_encoding(
        value,
        zarr_format=used_write_kwargs["zarr_format"],
        encoding=encoding,
        default_codec=default_codec,
    )
    if used_encoding is not None:
        used_write_kwargs["encoding"] = used_encoding

    validate_xarray_zarr_write_kwargs(**used_write_kwargs)
    return used_write_kwargs


def _get_resolved_storage_options(
    filename: str | None,
    used_write_kwargs: dict[str, Any],
) -> dict[str, Any] | None | dict[Any, Any] | dict[str, str] | dict[bytes, bytes]:
    existing_sto_opts = (
        dict(used_write_kwargs.pop("storage_options")) if "storage_options" in used_write_kwargs else None
    )
    # Prevent any empty storage options that fsspec will raise exception on
    if existing_sto_opts is not None and len(existing_sto_opts) == 0:
        existing_sto_opts = None
    resolved_opts = (
        resolve_storage_options_from_secrets(filename, existing_sto_opts) if filename is not None else existing_sto_opts
    )
    if resolved_opts is not None and zarr_v3() and filename is not None and filename.startswith("s3://"):
        resolved_opts.setdefault("skip_instance_cache", True)
        resolved_opts.setdefault("asynchronous", True)
    return resolved_opts


def _normalize_filename(filename_or_obj: str | Path | Any) -> str | None:
    if isinstance(filename_or_obj, (str, Path)):
        return str(filename_or_obj)
    return None


def validate_xarray_zarr_write_kwargs(**kwargs: Any) -> None:
    """Validate keyword arguments forwarded to xarray Zarr writing."""
    if "mode" in kwargs and kwargs["mode"] not in ZARR_XARRAY_ALLOWED_MODES:
        mode = kwargs["mode"]
        raise ValueError(f"Invalid Zarr mode: {mode}")
    zarr_format = kwargs.get(
        "zarr_format",
        (
            int(EOConfiguration().zarr__format)
            if EOConfiguration().has_value("zarr__format")
            else installed_zarr_format()
        ),
    )
    if zarr_format == 3 and kwargs.get("consolidated", False) is True:
        raise ValueError("consolidated=True is not supported for zarr_format=3")


def get_xarray_zarr_read_kwargs(*, filename_or_obj: str | Path | Any, **kwargs: Any) -> dict[str, Any]:
    """
    Build Zarr read options, using storage chunking when Dask is available.

    Parameters
    ----------
    filename_or_obj
    kwargs
        Explicit read options override the defaults. By default, ``chunks={}``
        preserves storage chunking when Dask is available; otherwise,
        ``chunks=None`` uses non-Dask backend arrays. Pass ``chunks="auto"``
        to use xarray's automatic chunking mode (requires Dask).

    Returns
    -------

    """
    default_chunks: dict[str, int] | None = {} if module_available("dask") else None
    used_read_kwargs: dict[str, Any] = {
        "engine": "zarr",
        # Preserve store chunking with Dask when available. Without Dask,
        # xarray must use its non-Dask backend arrays.
        "chunks": default_chunks,
    }

    used_read_kwargs.update(kwargs)

    # Start from any existing storage_options already present
    existing_sto_opts: dict[str, Any] | None = (
        dict(used_read_kwargs.pop("storage_options", {})) if "storage_options" in used_read_kwargs else None
    )

    # Resolve EOConfiguration secrets (does not override explicit keys)
    resolved_sto_opts = resolve_storage_options_from_secrets(
        filename_or_obj,
        existing_sto_opts,
    )

    # Write back final result
    if resolved_sto_opts is not None:
        if zarr_v3() and isinstance(filename_or_obj, str) and filename_or_obj.startswith("s3://"):
            resolved_sto_opts.setdefault("skip_instance_cache", True)
            resolved_sto_opts.setdefault("asynchronous", True)
        used_read_kwargs["storage_options"] = resolved_sto_opts

    return used_read_kwargs


# --------------------------------------
# ----- NETCDF specific section --------
# --------------------------------------


def _is_primitive_attr(value: Any) -> bool:
    """
    Check if a value is directly NetCDF-compatible.

    NetCDF attributes support:
    - strings
    - bytes
    - numeric scalars
    - numpy arrays

    Parameters
    ----------
    value : Any
        Attribute value

    Returns
    -------
    bool
        True if value can be stored as-is in NetCDF
    """
    return isinstance(value, (str, bytes, int, float, np.number, np.ndarray))


def _is_primitive_sequence(value: Any) -> bool:
    """
    Check if a sequence contains only primitive values.

    This allows safe conversion to list for NetCDF storage.

    Parameters
    ----------
    value : Any

    Returns
    -------
    bool
    """
    return (
        isinstance(value, Sequence)
        and not isinstance(value, (str, bytes, bytearray))
        and all(isinstance(v, (str, int, float, bool, np.number)) for v in value)
    )


def _sanitize_attr_for_netcdf(value: Any) -> Any:
    """
    Convert a Python object into a NetCDF-compatible attribute value.

    Strategy
    --------
    - Keep primitive values unchanged
    - Convert bool -> int (NetCDF compatibility)
    - Convert simple sequences -> list
    - Serialize complex structures (dict, nested sequences) to JSON
    - Fallback to string representation

    Parameters
    ----------
    value : Any
        Input attribute value

    Returns
    -------
    Any
        NetCDF-compatible value
    """
    # NetCDF has no native boolean type → convert to int
    if isinstance(value, bool):
        return int(value)

    # Already safe
    if _is_primitive_attr(value):
        return value

    # Simple list/tuple of primitives → keep structure
    if _is_primitive_sequence(value):
        return [int(v) if isinstance(v, bool) else v for v in value]

    # Mapping (dict, nested dict) → JSON string
    if isinstance(value, Mapping):
        return json.dumps(value, sort_keys=True)

    # Non-primitive sequence → JSON string
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return json.dumps(value, sort_keys=True)

    # None is not supported → stringify
    if value is None:
        return "None"

    # Last fallback: string representation
    return str(value)


def _sanitize_attrs_mapping(attrs: Mapping[Hashable, Any]) -> Mapping[Hashable, Any]:
    """
    Apply NetCDF sanitization to a full attribute mapping.

    Parameters
    ----------
    attrs : Mapping[Hashable, Any]

    Returns
    -------
    Mapping[Hashable, Any]
        Sanitized attributes
    """
    return {key: _sanitize_attr_for_netcdf(value) for key, value in attrs.items()}


def sanitize_datatree_attrs_for_netcdf(tree: DataTree) -> DataTree:
    """
    Create a NetCDF-compatible copy of a DataTree by sanitizing all attributes.

    This function ensures that all attributes:
    - are compatible with NetCDF constraints
    - preserve structured metadata via JSON serialization when needed

    Important
    ---------
    - The input DataTree is NOT modified
    - A deepcopy is performed to preserve original metadata for other exports (e.g. Zarr)

    Parameters
    ----------
    tree : DataTree
        Input DataTree with potentially non-NetCDF-compatible attributes

    Returns
    -------
    DataTree
        A copy of the input tree with sanitized attributes
    """
    tree_out = deepcopy(tree)

    # Traverse all nodes in the tree
    for node in tree_out.subtree:
        # Sanitize node-level attributes
        node.attrs = _sanitize_attrs_mapping(dict(node.attrs))

        if node.ds is not None:
            # Sanitize dataset-level attributes
            node.ds.attrs = _sanitize_attrs_mapping(dict(node.ds.attrs))

            # Sanitize each variable (data + coordinates)
            for var_name in node.ds.variables:
                node.ds[var_name].attrs = _sanitize_attrs_mapping(dict(node.ds[var_name].attrs))

    return tree_out


def _maybe_deserialize_json(value: str) -> Any:
    """
    Try to interpret a string as JSON.

    Returns original string if parsing fails.
    """
    if not isinstance(value, str):
        return value

    value = value.strip()

    # Fast check to avoid useless json.loads
    if not value or value[0] not in '{["':
        return value

    try:
        return json.loads(value)
    except Exception:
        return value


def _restore_attr_from_netcdf(value: Any) -> Any:
    """
    Attempt to reconstruct original Python object from NetCDF attribute.

    Notes
    -----
    This is heuristic and not perfectly reversible.
    """

    # Try JSON decoding for strings
    if isinstance(value, str):
        if value == "None":
            return None
        return _maybe_deserialize_json(value)

    # numpy scalars → python scalars
    if isinstance(value, np.generic):
        return value.item()

    # arrays → keep as-is
    if isinstance(value, np.ndarray):
        return value

    # sequences → recurse
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [_restore_attr_from_netcdf(v) for v in value]

    if isinstance(value, int):
        # optional heuristic: only convert 0/1
        if value in (0, 1):
            return bool(value)

    # fallback
    return value


def _normalize_attr(value: Any) -> Any:
    if isinstance(value, bool):
        return int(value)

    if isinstance(value, tuple):
        return list(value)

    if isinstance(value, list):
        return [_normalize_attr(v) for v in value]

    if isinstance(value, dict):
        return {k: _normalize_attr(v) for k, v in value.items()}

    return value


def _restore_attrs_mapping(attrs: dict[str, Any]) -> dict[str, Any]:
    """
    Restore a full attribute mapping from NetCDF.
    """
    return {k: _restore_attr_from_netcdf(v) for k, v in attrs.items()}


def restore_datatree_attrs_from_netcdf(tree: DataTree) -> DataTree:
    """
    Best-effort restore of structured attributes from a NetCDF-loaded DataTree.

    This reverses (best-effort) the sanitization done before NetCDF export.

    Important
    ---------
    - Not perfectly reversible (bool vs int ambiguity)
    - JSON strings are automatically decoded

    Parameters
    ----------
    tree : DataTree

    Returns
    -------
    DataTree
        New DataTree with restored attributes
    """
    tree_out = deepcopy(tree)

    for node in tree_out.subtree:
        node.attrs = {k: _normalize_attr(_restore_attr_from_netcdf(v)) for k, v in node.attrs.items()}

        if node.ds is not None:
            node.ds.attrs = {k: _normalize_attr(_restore_attr_from_netcdf(v)) for k, v in node.ds.attrs.items()}

            for var_name in node.ds.variables:
                node.ds[var_name].attrs = {
                    k: _normalize_attr(_restore_attr_from_netcdf(v)) for k, v in node.ds[var_name].attrs.items()
                }

    return tree_out
