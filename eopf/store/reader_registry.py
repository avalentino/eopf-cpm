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
reader_registry.py

EOReaderRegistry

"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from eopf.exceptions.errors import EONoRegisteredReaderError, EONoRegisteredWriterError
from eopf.store.abstract import EOReader


class EOReaderRegistry:
    """ "
    The EOReader registry
    """

    _readers: dict[str, type[EOReader]] = {}
    _enabled: dict[str, bool] = {}
    _priorities: dict[str, int] = {}
    _discoverable_by_target: dict[str, bool] = {}

    @classmethod
    def register(
        cls,
        name: str,
        *,
        discoverable_by_target: bool = True,
        priority: int = 0,
    ) -> Callable[
        [type[EOReader]],
        type[EOReader],
    ]:
        """
        Register a EOReader
        Parameters
        ----------
        name
        discoverable_by_target
            Whether the reader participates in automatic target discovery.
            Readers registered with ``False`` can still be retrieved by name.
        priority
            Priority used for automatic reader selection. Higher priorities
            are tried first. Defaults to ``0``.

        Returns
        -------

        """

        def decorator(
            writer_cls: type[EOReader],
        ) -> type[EOReader]:
            if name in cls._readers and not cls._readers[name] == writer_cls:
                raise ValueError(
                    f"Reader {name!r} already registered with a different class : {cls._readers[name]} , {writer_cls}",
                )
            cls._readers[name] = writer_cls
            cls._enabled[name] = True
            cls._priorities[name] = priority
            cls._discoverable_by_target[name] = discoverable_by_target
            return writer_cls

        return decorator

    @classmethod
    def get_candidates_by_target(cls, filename_or_obj: str | Path | Any) -> list[type[EOReader]]:
        """
        Get the reader(s) able to read this filename, this is a simple dummy test on the filename
        Parameters
        ----------
        filename_or_obj

        Returns
        -------
        Readers that are able to read it

        Raises
        ------
        EONoRegisteredReaderError is none found
        """
        matches = [
            (name, reader_cls)
            for name, reader_cls in cls._readers.items()
            if cls._enabled.get(name, True)
            and cls._discoverable_by_target.get(name, True)
            and reader_cls.guess_can_open(filename_or_obj)
        ]
        if not matches:
            raise EONoRegisteredReaderError(f"No registered reader compatible with filename : {filename_or_obj}")

        return [
            reader_cls
            for _, reader_cls in sorted(
                matches,
                key=lambda item: cls._priorities.get(item[0], 0),
                reverse=True,
            )
        ]

    @classmethod
    def get_by_name(cls, name: str) -> type[EOReader]:
        """
        Get the reader by asking with a specific name ( zarr_store etc)
        Parameters
        ----------
        name

        Returns
        -------

        """
        if name in cls._readers and cls._enabled.get(name, True):
            return cls._readers[name]
        if name in cls._readers:
            raise EONoRegisteredReaderError(f"Reader {name!r} is disabled")
        raise EONoRegisteredWriterError(
            f"No registered reader with name : {name}, available : {list(cls._readers.keys())}",
        )

    @classmethod
    def available(
        cls,
    ) -> dict[str, type[EOReader]]:
        """
        Get the available product reader dict
        Returns
        -------

        """
        return {name: reader_cls for name, reader_cls in cls._readers.items() if cls._enabled.get(name, True)}

    @classmethod
    def registered(cls) -> dict[str, type[EOReader]]:
        """Get all registered product readers, including disabled readers."""
        return dict(cls._readers)

    @classmethod
    def enable(cls, reader_name: str) -> None:
        """Enable a registered reader engine."""
        if reader_name not in cls._readers:
            raise EONoRegisteredReaderError(f"No registered reader with format : {reader_name}")
        cls._enabled[reader_name] = True

    @classmethod
    def disable(cls, reader_name: str) -> None:
        """Disable a registered reader engine."""
        if reader_name not in cls._readers:
            raise EONoRegisteredReaderError(f"No registered reader with format : {reader_name}")
        cls._enabled[reader_name] = False

    @classmethod
    def is_enabled(cls, reader_name: str) -> bool:
        """Return whether a reader engine is enabled."""
        return reader_name in cls._readers and cls._enabled.get(reader_name, True)

    @classmethod
    def priority(cls, reader_name: str) -> int:
        """Return the automatic selection priority of a registered reader."""
        if reader_name not in cls._readers:
            raise EONoRegisteredReaderError(f"No registered reader with format : {reader_name}")
        return cls._priorities.get(reader_name, 0)

    @classmethod
    def is_discoverable_by_target(cls, reader_name: str) -> bool:
        """Return whether a registered reader participates in target discovery."""
        return cls._discoverable_by_target.get(reader_name, True)

    @classmethod
    def contains(cls, reader_name: str) -> bool:
        """
        Test if a writer is available with this name
        Parameters
        ----------
        reader_name

        Returns
        -------

        """
        return reader_name in cls._readers

    @classmethod
    def clear(cls) -> None:
        """

        Returns
        -------

        """
        cls._readers.clear()
        cls._enabled.clear()
        cls._priorities.clear()
        cls._discoverable_by_target.clear()
