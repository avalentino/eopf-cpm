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
writer_dispatcher.py

write_datatree

"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Optional

if TYPE_CHECKING:
    from xarray import DataTree

    from eopf.store.abstract import EOWriter

from eopf.exceptions.errors import EONoRegisteredWriterError
from eopf.store.constants import NETCDF_EXTENSIONS, ZARR_EXTENSIONS
from eopf.store.writer_registry import EOWriterRegistry


_DEFAULT_WRITER_NAMES = ("cpm_netcdf", "cpm_zarr")


def _default_writer_names_for_target(filename_or_obj: str | Path | Any) -> tuple[str, ...]:
    """Return the default writer names whose suffixes match the target."""
    if not isinstance(filename_or_obj, (str, Path)):
        return _DEFAULT_WRITER_NAMES

    suffixes = "".join(Path(filename_or_obj).suffixes).lower()
    if suffixes.endswith(ZARR_EXTENSIONS):
        return ("cpm_zarr",)
    if suffixes.endswith(NETCDF_EXTENSIONS):
        return ("cpm_netcdf",)

    return _DEFAULT_WRITER_NAMES


def _ensure_default_writer_registered(name: str) -> bool:
    """Register one built-in writer by name and report whether the name is built in."""
    if EOWriterRegistry.contains(name):
        return True

    if name == "cpm_netcdf":
        from eopf.store.netcdf_writer import EODataTreeNetCdfWriter  # pylint: disable=import-outside-toplevel

        if not EOWriterRegistry.contains(name):
            EOWriterRegistry.register(name)(EODataTreeNetCdfWriter)
        return True

    if name == "cpm_zarr":
        from eopf.store.zarr_writer import EODataTreeZarrWriter  # pylint: disable=import-outside-toplevel

        if not EOWriterRegistry.contains(name):
            EOWriterRegistry.register(name)(EODataTreeZarrWriter)
        return True

    return False


def _ensure_default_writers_registered(filename_or_obj: str | Path | Any | None = None) -> None:
    """Register built-in writers needed for a target, or all built-ins when no target is known."""
    names = _DEFAULT_WRITER_NAMES if filename_or_obj is None else _default_writer_names_for_target(filename_or_obj)
    for name in names:
        _ensure_default_writer_registered(name)


def get_writer_by_name(name: str) -> type[EOWriter]:
    """Get a writer by name after registering built-in writers lazily."""
    _ensure_default_writer_registered(name)
    return EOWriterRegistry.get_by_name(name)


def get_writer_by_target(filename_or_obj: str | Path | Any) -> type[EOWriter]:
    """Get a writer for a target after registering matching built-in writers lazily."""
    _ensure_default_writers_registered(filename_or_obj)
    return EOWriterRegistry.get_by_target(filename_or_obj)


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
    """
    writer_cls = get_writer_by_name(engine) if engine is not None else get_writer_by_target(filename_or_obj)

    writer = writer_cls()
    return writer.write(dtree=dtree, filename_or_obj=filename_or_obj, **kwargs)
