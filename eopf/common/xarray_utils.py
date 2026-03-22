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
"""
dtree_utils.py

datatree utils

"""

from copy import deepcopy
from pathlib import Path
from typing import Any, Hashable, Literal, Mapping, Union

from numcodecs import Blosc
from xarray import DataArray, DataTree
from xarray.backends.zarr import ZarrFormat

from eopf import EOConfiguration
from eopf.common.file_utils import resolve_storage_options_from_eoconfiguration
from eopf.common.type_utils import (
    BloscCnameLiteral,
    get_blosc_codec,
    installed_zarr_format,
    zarr_v3,
)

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
    dtree_or_array: Union[DataTree, DataArray],
    zarr_format: ZarrFormat,
    encoding: Mapping[Hashable, Any] | None = None,
    default_codec: Any = None,
) -> dict[Hashable, Any] | None:
    """
    Build an encoding dict suitable for xarray ``to_zarr()``, while allowing
    caller-provided partial encodings to override defaults.

    Parameters
    ----------
    default_codec : ddefault codec to use it not user provided in encoding
    dtree_or_array : DataTree | DataArray
        Object for which to build the encoding.
    zarr_format : ZarrFormat
        Target Zarr format.
    encoding : mapping, optional
        Partial user encoding to merge on top of defaults.

        Expected shapes:
        - DataArray:
            {array_name: {...}}
        - DataTree:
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
        resolve_storage_options_from_eoconfiguration(filename, existing_sto_opts)
        if filename is not None
        else existing_sto_opts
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
    if "mode" in kwargs and kwargs["mode"] not in ZARR_XARRAY_ALLOWED_MODES:
        raise ValueError(f"Invalid Zarr mode: {kwargs['mode']}")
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

    Parameters
    ----------
    filename_or_obj
    kwargs

    Returns
    -------

    """
    used_read_kwargs: dict[str, Any] = {
        "engine": "zarr",
        # Lazy reading (xarray default anyway)
        "chunks": "auto",  # preserve store chunking
        # CF decoding ON (xarray default)
        "decode_cf": True,
        "mask_and_scale": True,
        "decode_coords": True,
        "decode_times": True,
    }

    used_read_kwargs.update(kwargs)

    # Start from any existing storage_options already present
    existing_sto_opts: dict[str, Any] | None = (
        dict(used_read_kwargs.pop("storage_options", {})) if "storage_options" in used_read_kwargs else None
    )

    # Resolve EOConfiguration secrets (does not override explicit keys)
    resolved_sto_opts = resolve_storage_options_from_eoconfiguration(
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
