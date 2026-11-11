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

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

from eopf.exceptions.errors import EONoRegisteredWriterError
from eopf.store.writer_registry import EOWriterRegistry

if TYPE_CHECKING:
    from xarray import DataTree

    from eopf.store.abstract import EOWriter

logger = logging.getLogger(__name__)


def _writer_name(writer_cls: type[EOWriter]) -> str:
    for name, registered_writer in EOWriterRegistry.available().items():
        if registered_writer is writer_cls:
            return name
    return writer_cls.__name__


def assert_writer_available(
    path: str | None = None,
    engine: str | None = None,
) -> None:
    """
    Test if a writer is available to handle this file.

    Parameters
    ----------
    path: str
        Path to the corresponding product.
    engine: str
        Writer registry key.

    Raises
    ------
    EONoRegisteredWriterError
    """

    if engine is not None:
        writer = EOWriterRegistry.get_by_name(engine)
        if not writer.guess_can_write(path):
            raise EONoRegisteredWriterError(
                f"No writer {engine} available to write {path}",
            )
        return

    if path is not None:
        EOWriterRegistry.get_by_target(path)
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
        The selected writer's backend-specific write result.
    """
    writer_cls = (
        EOWriterRegistry.get_by_name(engine) if engine is not None else EOWriterRegistry.get_by_target(filename_or_obj)
    )

    selected_engine = engine if engine is not None else _writer_name(writer_cls)

    logger.info(
        "Selected writer engine '%s' (%s) for %s",
        selected_engine,
        writer_cls.__name__,
        filename_or_obj,
    )

    writer = writer_cls()

    return writer.write(
        dtree=dtree,
        filename_or_obj=filename_or_obj,
        **kwargs,
    )
