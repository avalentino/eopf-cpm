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

from importlib.metadata import EntryPoint, entry_points
from pathlib import Path
from typing import Any

from eopf.exceptions.errors import EONoRegisteredReaderError
from eopf.store.abstract import EOReader

_ENTRY_POINT_GROUP = "eopf_readers"


class EOReaderRegistry:
    """
    The EOReader registry
    """

    _readers: dict[str, type[EOReader]] = {}
    _entry_points: dict[str, EntryPoint] = {}
    _discoverable_by_target: dict[str, bool] = {}
    _enabled: dict[str, bool] = {}
    _priorities: dict[str, int] = {}

    @classmethod
    def _discover_entry_points(cls) -> None:
        """Discover entry points."""
        if cls._entry_points:
            return

        for ep in entry_points(group=_ENTRY_POINT_GROUP):
            cls._entry_points[ep.name] = ep

    @classmethod
    def _load_reader(cls, name: str) -> None:
        """Load a reader from its entry point."""
        if name in cls._readers:
            return

        cls._discover_entry_points()

        ep = cls._entry_points.get(name)
        if ep is None:
            return

        reader_cls = ep.load()

        if not isinstance(reader_cls, type) or not issubclass(reader_cls, EOReader):
            raise TypeError(f"Entry point {name!r} does not provide an EOReader subclass")

        cls._readers[name] = reader_cls
        cls._discoverable_by_target[name] = getattr(
            reader_cls,
            "DISCOVERABLE_BY_TARGET",
            True,
        )
        cls._enabled[name] = True
        cls._priorities[name] = getattr(
            reader_cls,
            "PRIORITY",
            0,
        )

    @classmethod
    def get_candidates(cls) -> list[type[EOReader]]:
        """Get all enabled discoverable readers."""

        cls._discover_entry_points()

        all_names = set(cls._readers) | set(cls._entry_points)

        for name in all_names:
            cls._load_reader(name)

        candidates = [
            (cls._priorities.get(name, 0), reader_cls)
            for name, reader_cls in cls._readers.items()
            if cls._enabled.get(name, True) and cls._discoverable_by_target.get(name, True)
        ]

        candidates.sort(key=lambda item: item[0], reverse=True)

        return [reader_cls for _, reader_cls in candidates]

    @classmethod
    def get_candidates_by_target(
        cls,
        filename_or_obj: str | Path | Any,
    ) -> list[type[EOReader]]:
        """
        Get the readers able to read this filename.
        """

        matches = [reader_cls for reader_cls in cls.get_candidates() if reader_cls.guess_can_open(filename_or_obj)]

        if not matches:
            raise EONoRegisteredReaderError(f"No registered reader compatible with filename : {filename_or_obj}")

        return matches

    @classmethod
    def get_by_target(
        cls,
        target: str | Path,
        **kwargs: Any,
    ) -> type[EOReader]:
        """Get a reader by target."""

        for reader_cls in cls.get_candidates():
            if reader_cls.guess_can_open(target, **kwargs):
                return reader_cls

        raise EONoRegisteredReaderError(f"No reader found for target {target!r}")

    @classmethod
    def get_by_name(cls, name: str) -> type[EOReader]:
        """Get a reader by name."""

        cls._load_reader(name)

        if name in cls._readers and cls._enabled.get(name, True):
            return cls._readers[name]

        if name in cls._readers:
            raise EONoRegisteredReaderError(f"Reader {name!r} is disabled")

        raise EONoRegisteredReaderError(f"No registered reader with name : {name}")

    @classmethod
    def available(cls) -> dict[str, type[EOReader]]:
        """Get enabled readers."""

        cls._discover_entry_points()

        for name in cls._entry_points:
            cls._load_reader(name)

        return {name: reader_cls for name, reader_cls in cls._readers.items() if cls._enabled.get(name, True)}

    @classmethod
    def registered(cls) -> dict[str, type[EOReader]]:
        """Get all registered readers, including disabled ones."""

        cls._discover_entry_points()

        for name in cls._entry_points:
            cls._load_reader(name)

        return dict(cls._readers)

    @classmethod
    def enable(cls, reader_name: str) -> None:
        """Enable a registered reader."""

        cls._load_reader(reader_name)

        if reader_name not in cls._readers:
            raise EONoRegisteredReaderError(f"No registered reader with format : {reader_name}")

        cls._enabled[reader_name] = True

    @classmethod
    def disable(cls, reader_name: str) -> None:
        """Disable a registered reader."""

        cls._load_reader(reader_name)

        if reader_name not in cls._readers:
            raise EONoRegisteredReaderError(f"No registered reader with format : {reader_name}")

        cls._enabled[reader_name] = False

    @classmethod
    def is_enabled(cls, reader_name: str) -> bool:
        """Return whether a reader is enabled."""

        cls._load_reader(reader_name)

        return reader_name in cls._readers and cls._enabled.get(reader_name, True)

    @classmethod
    def priority(cls, reader_name: str) -> int:
        """Return reader priority."""

        cls._load_reader(reader_name)

        if reader_name not in cls._readers:
            raise EONoRegisteredReaderError(f"No registered reader with format : {reader_name}")

        return cls._priorities.get(reader_name, 0)

    @classmethod
    def is_discoverable_by_target(cls, reader_name: str) -> bool:
        """Return whether a reader participates in discovery."""

        cls._load_reader(reader_name)

        return cls._discoverable_by_target.get(reader_name, True)

    @classmethod
    def contains(cls, reader_name: str) -> bool:
        """Test if a reader exists."""

        cls._discover_entry_points()

        return reader_name in cls._readers or reader_name in cls._entry_points

    @classmethod
    def clear(cls) -> None:
        """Clear all registered readers."""

        cls._readers.clear()
        cls._entry_points.clear()
        cls._discoverable_by_target.clear()
        cls._enabled.clear()
        cls._priorities.clear()
