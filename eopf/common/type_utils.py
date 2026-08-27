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
type_utils.py

utilities to handle type issues

Numpy etc

"""

import datetime
import importlib
from collections.abc import Callable, Sequence
from functools import cache
from typing import Any, Literal, SupportsFloat, SupportsInt, cast

import numpy as np
from packaging.version import Version

from eopf.common import date_utils
from eopf.common.types import ZarrFormat


@cache
def module_available(module: str, minversion: str | None = None) -> bool:
    """Checks whether a module is installed without importing it.

    Use this for a lightweight check and lazy imports.

    Parameters
    ----------
    module : str
        Name of the module.
    minversion : str, optional
        Minimum version of the module

    Returns
    -------
    available : bool
        Whether the module is installed.
    """
    if importlib.util.find_spec(module) is None:
        return False

    if minversion is not None:
        version = importlib.metadata.version(module)

        return Version(version) >= Version(minversion)

    return True


# dask install utilities


def is_dask_collection(value: object) -> bool:
    if not module_available("dask"):
        return False

    return _is_dask_collection_fn()(value)


@cache
def _is_dask_collection_fn() -> Callable[[object], bool]:
    from dask.base import is_dask_collection

    return is_dask_collection


def require_dask(feature: str) -> None:
    if not module_available("dask"):
        raise ImportError(f"{feature} requires the dask package")


def dask_array_module(feature: str) -> Any:
    require_dask(feature)

    return _dask_array_module()


@cache
def _dask_array_module() -> Any:
    import dask.array as da

    return da


def require_distributed(feature: str) -> None:
    if not module_available("distributed"):
        raise ImportError(f"{feature} requires the distributed package")


# Zarr install utilities


def zarr_v3() -> bool:
    return module_available("zarr", minversion="3")


def installed_zarr_format() -> int:
    return 3 if zarr_v3() else 2


def zarr_mode_check(zarr_format: ZarrFormat) -> None:
    if zarr_format == 3 and not zarr_v3():
        raise RuntimeError("Can't use zarr v3 if python-zarr v3 is not installed")


def ensure_blosc2_available() -> None:
    try:
        import blosc2  # noqa: F401
    except ImportError as e:
        raise RuntimeError(
            "Blosc codec for Zarr v3 requires the 'blosc2' package. Install it with: pip install blosc2",
        ) from e


BloscCnameLiteral = Literal["blosclz", "lz4", "lz4hc", "snappy", "zlib", "zstd"]


def get_blosc_codec(
    *,
    zarr_format: ZarrFormat,
    cname: BloscCnameLiteral = "zstd",
    clevel: int = 5,
    shuffle: int = 1,
    blocksize: int | None = None,
) -> Any:
    """
    Return the correct Blosc codec depending on the target Zarr format.

    Parameters
    ----------
    blocksize: codec blocksize, None -> auto
    zarr_format : ZarrFormat
        2 or 3, the Zarr format to write
    cname : str
        Compression algorithm name (zstd, lz4, etc.)
    clevel : int
        Compression level
    shuffle : int
        shuffle meaning:
           -1 = auto   (v2 only)
           0 = no shuffle
           1 = byte shuffle
           2 = bit shuffle shuffle meaning:


    Returns
    -------
    Blosc codec instance compatible with the chosen Zarr format
    """
    if zarr_format == 2:
        from numcodecs import Blosc

        return Blosc(cname=cname, clevel=clevel, shuffle=shuffle, blocksize=0 if blocksize is None else blocksize)

    if zarr_format == 3:
        if not zarr_v3():
            raise RuntimeError("Lib zarr v3 is not installed while requesting zarr format 3")
        # Ensure blosc2 backend is installed for Zarr v3
        ensure_blosc2_available()
        from zarr.codecs import BloscCodec, BloscShuffle

        shuffle_map: dict[int, BloscShuffle] = {
            0: cast(BloscShuffle, BloscShuffle.noshuffle),
            1: cast(BloscShuffle, BloscShuffle.shuffle),
            2: cast(BloscShuffle, BloscShuffle.bitshuffle),
        }
        from zarr.codecs import BloscCname

        cname_map: dict[BloscCnameLiteral, BloscCname] = {
            "blosclz": cast(BloscCname, BloscCname.blosclz),
            "lz4": cast(BloscCname, BloscCname.lz4),
            "lz4hc": cast(BloscCname, BloscCname.lz4hc),
            "snappy": cast(BloscCname, BloscCname.snappy),
            "zlib": cast(BloscCname, BloscCname.zlib),
            "zstd": cast(BloscCname, BloscCname.zstd),
        }

        if shuffle == -1:
            raise ValueError(
                "shuffle=-1 (AUTOSHUFFLE) is supported by numcodecs Blosc for Zarr v2, not by Zarr v3 BloscCodec",
            )

        try:
            v3_shuffle = shuffle_map[shuffle]
        except KeyError as e:
            raise ValueError(f"Unsupported shuffle={shuffle!r} for BloscCodec") from e

        try:
            v3_cname = cname_map[cname]
        except KeyError as e:
            raise ValueError(f"Unsupported cname={cname!r}") from e

        return BloscCodec(
            cname=v3_cname,
            clevel=clevel,
            shuffle=v3_shuffle,
            blocksize=0 if blocksize is None else blocksize,
        )

    raise ValueError(f"Unsupported zarr_format={zarr_format}")


def convert_to_native_python_type(obj: Any) -> Any:
    """
    Convert an object to native python data types if possible,
    otherwise return the obj as it is

    Parameters
    ----------
    obj: Any
        an object

    Returns
    ----------
    Any
        either the obj converted to native Python data type,
        or the obj as received
    """
    conversion_map: dict[Any, Callable[[Any], Any]] = {
        dict: convert_dict_to_native_python_type,
        list: convert_iterable_to_native_python,
        tuple: convert_iterable_to_native_python,
        set: convert_iterable_to_native_python,
        np.ndarray: convert_numpy_array_to_native_python_type,
        np.bool_: bool,
        str: str,
        datetime.datetime: date_utils.convert_to_unix_time,
        float: float,
    }
    # check dict
    for t, f in conversion_map.items():
        if isinstance(obj, t):
            return f(obj)

    # check np int
    if isinstance(obj, (*get_managed_numpy_dtype("int"), int)) and not isinstance(obj, bool):
        return int(cast(SupportsInt, obj))

    # check np float
    if isinstance(obj, (*get_managed_numpy_dtype("float"), float)):
        return float(cast(SupportsFloat, obj))

    if isinstance(obj, bytes):
        return obj.decode()

    # if no conversion can be done
    return obj


def convert_numpy_array_to_native_python_type(obj: Any) -> Any:
    return [convert_to_native_python_type(i) for i in obj.tolist()]


def convert_iterable_to_native_python(obj: Any) -> Any:
    return type(obj)(map(convert_to_native_python_type, obj))


def convert_dict_to_native_python_type(obj: Any) -> Any:
    res = {}
    for k, v in obj.items():
        res[k] = convert_to_native_python_type(v)
    return res


def reverse_conv(data_type: Any, obj: Any) -> Any:
    """Converts the obj to the data_type

    Parameters
    ----------
    data_type: Any
        the data type to be converted to
    obj: Any
        an object

    Returns
    ----------
    Any
    """
    for dtype in get_managed_numpy_dtype():
        if np.dtype(data_type) == np.dtype(dtype):
            return dtype(obj)
    return obj


def get_managed_numpy_dtype(type_: str | None = None) -> tuple[type, ...]:
    """Retrieve OS dependent dtype for numpy"""
    managed_type: dict[str, Sequence[str]] = {"uint": ("uint64", "uint32", "uint16", "uint8")}
    managed_type["int"] = ("int64", "int32", "int16", "int8", *managed_type["uint"])
    managed_type["float"] = ("float64", "float32", "float16")
    if type_:
        types = managed_type.get(type_, ())
    else:
        types = [dtype for type_group in managed_type.values() for dtype in type_group]
    return tuple(getattr(np, attr) for attr in types if hasattr(np, attr))


def format_bytes(nbytes: int) -> str:
    """Human-readable bytes formatter"""
    if nbytes < 1024:
        return f"{nbytes} B"
    if nbytes < 1024**2:
        return f"{nbytes / 1024:.1f} KB"
    if nbytes < 1024**3:
        return f"{nbytes / 1024**2:.1f} MB"
    return f"{nbytes / 1024**3:.1f} GB"
