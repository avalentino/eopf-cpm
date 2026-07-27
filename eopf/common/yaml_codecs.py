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
yaml codec setup for special constructor handling
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import yaml
from aiohttp import BasicAuth

from eopf.common.env_utils import resolve_env_vars
from eopf.common.type_utils import BloscCnameLiteral, get_blosc_codec
from eopf.common.types import ZarrFormat
from eopf.common.xarray_utils import (
    DEFAULT_COMPRESSION_ALGORITHM,
    DEFAULT_COMPRESSION_LEVEL,
    DEFAULT_SHUFFLE,
)


@dataclass(frozen=True)
class BloscSpec:
    cname: BloscCnameLiteral
    clevel: int
    shuffle: int
    blocksize: int = 0


def compressor_cstr(loader: Any, node: Any) -> BloscSpec:
    data = loader.construct_mapping(node, deep=True)
    return BloscSpec(
        cname=data.get("cname", DEFAULT_COMPRESSION_ALGORITHM),
        clevel=data.get("clevel", DEFAULT_COMPRESSION_LEVEL),
        shuffle=data.get("shuffle", DEFAULT_SHUFFLE),
        blocksize=data.get("blocksize", 0),
    )


def compressor_repr(dumper: Any, obj: BloscSpec) -> Any:
    """
    compressor representer to export to yaml

    Parameters
    ----------
    dumper
    obj

    Returns
    -------

    """
    mapping = {
        "cname": obj.cname,
        "clevel": obj.clevel,
        "shuffle": obj.shuffle,
        "blocksize": obj.blocksize,
    }
    return dumper.represent_mapping("!ZarrCompressor", mapping)


def basic_auth_cstr(loader: Any, node: Any) -> BasicAuth:
    data = loader.construct_mapping(node, deep=True)
    login = resolve_env_vars(data.get("login", data.get("username", "")))
    password = resolve_env_vars(data.get("password", data.get("token", "")))
    encoding = resolve_env_vars(data.get("encoding", "latin1"))
    return BasicAuth(login=login, password=password, encoding=encoding)


def register_yaml_codecs() -> None:
    yaml.SafeLoader.add_constructor("!ZarrCompressor", compressor_cstr)
    yaml.SafeLoader.add_constructor("!BasicAuth", basic_auth_cstr)
    yaml.SafeLoader.add_constructor("!AioHttpBasicAuth", basic_auth_cstr)
    yaml.SafeLoader.add_constructor("!aiohttp.BasicAuth", basic_auth_cstr)
    yaml.SafeDumper.add_representer(BloscSpec, compressor_repr)


def build_blosc_codec(spec: BloscSpec, *, zarr_format: ZarrFormat) -> Any:
    return get_blosc_codec(
        zarr_format=zarr_format,
        cname=spec.cname,
        clevel=spec.clevel,
        shuffle=spec.shuffle,
        blocksize=spec.blocksize,
    )


def replace_blosc_codec(input_element: Any, *, zarr_format: ZarrFormat) -> Any:
    """Recursively replace serialized Blosc specifications by codec instances."""
    if isinstance(input_element, BloscSpec):
        return build_blosc_codec(input_element, zarr_format=zarr_format)

    if isinstance(input_element, Mapping):
        return {key: replace_blosc_codec(value, zarr_format=zarr_format) for key, value in input_element.items()}

    if isinstance(input_element, list):
        return [replace_blosc_codec(item, zarr_format=zarr_format) for item in input_element]

    if isinstance(input_element, tuple):
        return tuple(replace_blosc_codec(item, zarr_format=zarr_format) for item in input_element)

    return input_element
