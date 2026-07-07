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
writer_dispatcher.py

write_datatree

"""

from __future__ import annotations

import importlib
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any, Optional

from eopf.exceptions.errors import EONoRegisteredWriterError
from eopf.store.writer_registry import EOWriterRegistry

if TYPE_CHECKING:
    from xarray import DataTree

    from eopf.store.abstract import EOWriter

_DEFAULT_WRITER_NAMES = ("cpm_netcdf", "cpm_zarr")
logger = logging.getLogger(__name__)

# Maps writer name → (module, class, extra register kwargs)
_BUILTIN_WRITERS: dict[str, tuple[str, str, dict[str, Any]]] = {
    "cpm_netcdf": ("eopf.store.netcdf_writer", "EODataTreeNetCdfWriter", {}),
    "cpm_zarr": ("eopf.store.zarr_writer", "EODataTreeZarrWriter", {}),
    "fast_zarr": ("eopf.store.fast_zarr_writer", "EODataTreeFastZarrWriter", {"discoverable_by_target": False}),
    "cpm_zarr_subdatatree": (
        "eopf.store.zarr_writer",
        "EODataTreeSubDataTreeZarrWriter",
        {"discoverable_by_target": False},
    ),
    "fast_zarr_subdatatree": (
        "eopf.store.fast_zarr_writer",
        "EODataTreeFastSubDataTreeZarrWriter",
        {"discoverable_by_target": False},
    ),
}


def _ensure_default_writer_registered(name: str) -> bool:
    """Register one built-in writer by name and report whether the name is built in."""
    if EOWriterRegistry.contains(name):
        return True
    if name not in _BUILTIN_WRITERS:
        return False
    module_path, class_name, kwargs = _BUILTIN_WRITERS[name]
    writer_cls = getattr(importlib.import_module(module_path), class_name)
    if not EOWriterRegistry.contains(name):
        EOWriterRegistry.register(name, **kwargs)(writer_cls)
    return True


def _ensure_default_writers_registered(filename_or_obj: str | Path | Any | None = None) -> None:
    """Register built-in writers needed for a target, or all built-ins when no target is known."""
    for name in _DEFAULT_WRITER_NAMES:
        _ensure_default_writer_registered(name)


def get_writer_by_name(name: str) -> type[EOWriter]:
    """Get a writer by name after registering built-in writers lazily."""
    _ensure_default_writer_registered(name)
    if not EOWriterRegistry.contains(name):
        _ensure_default_writers_registered()
    return EOWriterRegistry.get_by_name(name)


def get_writer_by_target(filename_or_obj: str | Path | Any) -> type[EOWriter]:
    """Get a writer for a target after registering matching built-in writers lazily."""
    _ensure_default_writers_registered(filename_or_obj)
    return EOWriterRegistry.get_by_target(filename_or_obj)


def _writer_name(writer_cls: type[EOWriter]) -> str:
    for name, registered_writer in EOWriterRegistry.available().items():
        if registered_writer is writer_cls:
            return name
    return writer_cls.__name__


def assert_writer_available(
    path: Optional[str] = None,
    engine: Optional[str] = None,
) -> None:
    """
    Test if a writer is available to handle this file

    Parameters
    ----------
    path: str
        path to the corresponding product
    engine: str
        key for the EOStoreFactory to retrieve the correct type of store

    Returns
    -------
    Type[EOProductStore]

    See Also
    --------
    eopf.product.store.EOProductStore
    eopf.product.store.store_factory.EOStoreFactory
    """

    if engine is not None:
        writer = get_writer_by_name(engine)
        if not writer.guess_can_write(path):
            raise EONoRegisteredWriterError(f"No writer  {engine} available to write {path}")
        return
    if path is not None:
        get_writer_by_target(path)
        return

    raise EONoRegisteredWriterError("Either path or engine requested")


def write_datatree(
    dtree: DataTree,
    filename_or_obj: str | Path | Any,
    *,
    engine: str | None = None,
    **kwargs: Any,
) -> Any:
    """
    Write a DataTree using a registered EOWriter.

    Parameters
    ----------
    dtree
        DataTree to write.
    filename_or_obj
        Output target.
    engine
        Optional explicit writer name.
    kwargs
        Extra arguments forwarded to the writer.

    Returns
    -------
    Any
        The selected writer's backend-specific write result. If the writer was
        called lazily, for example with ``compute=False``, this may be a Dask
        delayed object representing the pending write.
    """
    writer_cls = get_writer_by_name(engine) if engine is not None else get_writer_by_target(filename_or_obj)
    selected_engine = engine if engine is not None else _writer_name(writer_cls)
    logger.info(
        "Selected writer engine '%s' (%s) for %s",
        selected_engine,
        writer_cls.__name__,
        filename_or_obj,
    )

    writer = writer_cls()
    return writer.write(dtree=dtree, filename_or_obj=filename_or_obj, **kwargs)
