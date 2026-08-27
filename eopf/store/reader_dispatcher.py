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
Dispatch the reading to the correct reader, fallback to xarray if non suitable


"""

from __future__ import annotations

import logging
import warnings
from pathlib import Path
from typing import TYPE_CHECKING, Any

from eopf.exceptions.errors import EONoRegisteredReaderError
from eopf.store.constants import NETCDF_EXTENSIONS, SAFE_EXTENSIONS_LOWER, ZARR_EXTENSIONS
from eopf.store.reader_registry import EOReaderRegistry

if TYPE_CHECKING:
    from xarray import DataTree


_DEFAULT_READER_NAMES = ("cpm_netcdf", "safe", "cpm_zarr")


def _default_reader_names_for_target(filename_or_obj: str | Path | Any) -> tuple[str, ...]:
    """Return the default reader names whose suffixes match the target."""
    if not isinstance(filename_or_obj, (str, Path)):
        return _DEFAULT_READER_NAMES

    suffixes = "".join(Path(filename_or_obj).suffixes).lower()
    if suffixes.endswith(ZARR_EXTENSIONS):
        return ("cpm_zarr",)
    if suffixes.endswith(NETCDF_EXTENSIONS):
        return ("cpm_netcdf",)
    if suffixes.endswith(SAFE_EXTENSIONS_LOWER):
        return ("safe",)

    return _DEFAULT_READER_NAMES


def _ensure_default_reader_registered(name: str) -> bool:
    """Register one built-in reader by name and report whether the name is built in."""
    if EOReaderRegistry.contains(name):
        return True

    if name == "cpm_netcdf":
        from eopf.store.netcdf_reader import EODataTreeNetCdfReader  # pylint: disable=import-outside-toplevel

        if not EOReaderRegistry.contains(name):
            EOReaderRegistry.register(name)(EODataTreeNetCdfReader)
        return True

    if name == "safe":
        from eopf.store.safe_reader import EODataTreeSafeReader  # pylint: disable=import-outside-toplevel

        if not EOReaderRegistry.contains(name):
            EOReaderRegistry.register(name)(EODataTreeSafeReader)
        return True

    if name == "cpm_zarr":
        from eopf.store.zarr_reader import EODataTreeZarrReader  # pylint: disable=import-outside-toplevel

        if not EOReaderRegistry.contains(name):
            EOReaderRegistry.register(name)(EODataTreeZarrReader)
        return True

    return False


def _ensure_default_readers_registered(filename_or_obj: str | Path | Any | None = None) -> None:
    """Register built-in readers needed for a target, or all built-ins when no target is known."""
    names = _DEFAULT_READER_NAMES if filename_or_obj is None else _default_reader_names_for_target(filename_or_obj)
    for name in names:
        _ensure_default_reader_registered(name)


# --- utilities functions ---
def assert_reader_available(
    path: str | None = None,
    engine: str | None = None,
) -> None:
    """
    Test if a reader is available to handle this file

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
        _ensure_default_reader_registered(engine)
        reader = EOReaderRegistry.get_by_name(engine)
        if path is not None and not reader.guess_can_open(path):
            warnings.warn(
                f"Reader {engine!r} does not heuristically match {path!r}; attempting anyway",
                stacklevel=2,
            )
        return
    if path is not None:
        _ensure_default_readers_registered(path)
        # Will throw if none available
        EOReaderRegistry.get_candidates_by_target(path)
        return

    raise EONoRegisteredReaderError("Either path or engine requested")


def open_datatree(
    filename_or_obj: str | Path | Any,
    *,
    engine: str | None = None,
    **kwargs: Any,
) -> DataTree:
    """
    Open a DataTree using either a registered EO reader or xarray fallback.

    Parameters
    ----------
    filename_or_obj
        Path, URL, store, or file-like object to open.
    engine
        Reader/backend to use.

        - If `engine` matches a registered EO reader, that reader is used.
        - Otherwise, the call is delegated to `xarray.open_datatree`.
        - If omitted, EO readers are tried first and xarray fallback is attempted.

        In automatic mode, more than one EO reader may match the target because
        ``guess_can_open`` is heuristic. Matching readers are tried in registry
        order until one opens the product successfully.

    **kwargs
        Additional keyword arguments forwarded unchanged to the selected backend.

        Notes
        -----
        Accepted keyword arguments depend on the selected reader/backend.
        Reader-specific defaults, validation, and interpretation are handled
        by the underlying reader implementation, not by this wrapper.



    Returns
    -------
    DataTree
        The opened datatree.

    Raises
    ------
    EONoRegisteredReaderError
        If no EO reader can handle the input and fallback opening fails.
    """
    logger = logging.getLogger("eopf.store.open_datatree")
    # Explicit engine: either one of ours, or delegate to xarray
    if engine is not None:
        if _ensure_default_reader_registered(engine) or EOReaderRegistry.contains(engine):
            reader_cls = EOReaderRegistry.get_by_name(engine)
            return reader_cls().open_datatree(
                filename_or_obj,
                **kwargs,
            )
        logger.info("No CPM reader engine found, trying xarray ones")
        import xarray as xr  # pylint: disable=import-outside-toplevel

        return xr.open_datatree(
            filename_or_obj,
            engine=engine,
            **kwargs,
        )

    # Auto mode: try our candidates first
    _ensure_default_readers_registered(filename_or_obj)
    try:
        reader_candidates = EOReaderRegistry.get_candidates_by_target(filename_or_obj)
    except EONoRegisteredReaderError:
        logger.info("No CPM registered reader candidates found, falling back to xarray ones")
        import xarray as xr  # pylint: disable=import-outside-toplevel

        return xr.open_datatree(
            filename_or_obj,
            engine=None,
            **kwargs,
        )

    errors: list[str] = []

    for reader_cls in reader_candidates:
        try:
            return reader_cls().open_datatree(
                filename_or_obj,
                **kwargs,
            )
        except Exception as exc:
            logger.exception(exc)
            errors.append(f"{reader_cls.__name__}: {exc}")

    formatted_errors = "; ".join(errors)
    raise EONoRegisteredReaderError(
        f"No registered EOReader was able to open {filename_or_obj!r}. "
        f"Tried {len(reader_candidates)} candidate(s): {formatted_errors}",
    )
