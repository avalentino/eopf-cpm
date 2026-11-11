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
writer_registry.py

EOWriterRegistry

"""

from importlib.metadata import EntryPoint, entry_points
from pathlib import Path
from typing import Any

from eopf.exceptions.errors import EOAmbiguousWriterError, EONoRegisteredWriterError
from eopf.store.abstract import EOWriter

_ENTRY_POINT_GROUP = "eopf_writers"


class EOWriterRegistry:
    """ "
    The EOWriter registry
    """

    _writers: dict[str, type[EOWriter]] = {}
    _entry_points: dict[str, EntryPoint] = {}
    _discoverable_by_target: dict[str, bool] = {}
    _enabled: dict[str, bool] = {}
    _priorities: dict[str, int] = {}

    @classmethod
    def _discover_entry_points(cls) -> None:
        """Discover entry-points"""
        if cls._entry_points:
            return

        for ep in entry_points(group=_ENTRY_POINT_GROUP):
            cls._entry_points[ep.name] = ep

    @classmethod
    def _load_writer(cls, name: str) -> None:
        """Load a writer from its entry point."""
        if name in cls._writers:
            return

        cls._discover_entry_points()

        ep = cls._entry_points.get(name)
        if ep is None:
            return

        writer_cls = ep.load()

        cls._writers[name] = writer_cls
        cls._discoverable_by_target[name] = getattr(
            writer_cls,
            "DISCOVERABLE_BY_TARGET",
            True,
        )
        cls._enabled[name] = True
        cls._priorities[name] = getattr(
            writer_cls,
            "PRIORITY",
            0,
        )

    @classmethod
    def _is_matching_writer(
        cls,
        name: str,
        writer_cls: type[EOWriter],
        filename_or_obj: str | Path | Any,
    ) -> bool:
        return (
            cls._enabled.get(name, True)
            and cls._discoverable_by_target.get(name, True)
            and writer_cls.guess_can_write(filename_or_obj)
        )

    @classmethod
    def get_by_target(cls, filename_or_obj: str | Path | Any) -> type[EOWriter]:
        """
        Get the writer able to write this filename, this is a simple dummy test on the filename
        Parameters
        ----------
        filename_or_obj

        Returns
        -------
        A writer that can write this filename

        Raises
        ------
        EONoRegisteredWriterError is none found
        EOAmbiguousWriterError is multiple found
        """
        cls._discover_entry_points()

        all_names = set(cls._writers) | set(cls._entry_points)

        for name in all_names:
            cls._load_writer(name)

        matches = [
            (cls._priorities.get(name, 0), writer_cls)
            for name, writer_cls in cls._writers.items()
            if cls._is_matching_writer(name, writer_cls, filename_or_obj)
        ]
        if not matches:
            raise EONoRegisteredWriterError(f"No registered writer compatible with filename : {filename_or_obj}")

        highest_priority = max(priority for priority, _ in matches)
        highest_matches = [writer_cls for priority, writer_cls in matches if priority == highest_priority]
        if len(highest_matches) > 1:
            names = ", ".join(writer.__name__ for writer in highest_matches)
            raise EOAmbiguousWriterError(
                f"Multiple writers with priority {highest_priority} are compatible with {filename_or_obj!r}: {names}",
            )

        return highest_matches[0]

    @classmethod
    def get_by_name(cls, name: str) -> type[EOWriter]:
        """
        Get the product writer by asking with a specific name ( zarr etc)
        Parameters
        ----------
        name

        Returns
        -------

        """
        cls._load_writer(name)

        if name in cls._writers and cls._enabled.get(name, True):
            return cls._writers[name]

        if name in cls._writers:
            raise EONoRegisteredWriterError(f"Writer {name!r} is disabled")

        raise EONoRegisteredWriterError(
            f"No registered writer with name : {name}",
        )

    @classmethod
    def available(cls) -> dict[str, type[EOWriter]]:
        """
        Get the enabled product writer dict.
        Returns
        -------

        """
        cls._discover_entry_points()

        for name in cls._entry_points:
            cls._load_writer(name)

        return {name: writer_cls for name, writer_cls in cls._writers.items() if cls._enabled.get(name, True)}

    @classmethod
    def registered(cls) -> dict[str, type[EOWriter]]:
        """Get all registered product writers, including disabled writers."""
        cls._discover_entry_points()

        for name in cls._entry_points:
            cls._load_writer(name)

        return dict(cls._writers)

    @classmethod
    def enable(cls, writer_name: str) -> None:
        """Enable a registered writer engine."""
        cls._load_writer(writer_name)

        if writer_name not in cls._writers:
            raise EONoRegisteredWriterError(f"No registered writer with format : {writer_name}")
        cls._enabled[writer_name] = True

    @classmethod
    def disable(cls, writer_name: str) -> None:
        """Disable a registered writer engine."""
        cls._load_writer(writer_name)

        if writer_name not in cls._writers:
            raise EONoRegisteredWriterError(f"No registered writer with format : {writer_name}")
        cls._enabled[writer_name] = False

    @classmethod
    def is_enabled(cls, writer_name: str) -> bool:
        """Return whether a writer engine is enabled."""
        cls._load_writer(writer_name)

        return writer_name in cls._writers and cls._enabled.get(writer_name, True)

    @classmethod
    def priority(cls, writer_name: str) -> int:
        """Return the automatic selection priority of a registered writer."""
        cls._load_writer(writer_name)

        if writer_name not in cls._writers:
            raise EONoRegisteredWriterError(f"No registered writer with format : {writer_name}")
        return cls._priorities.get(writer_name, 0)

    @classmethod
    def is_discoverable_by_target(cls, writer_name: str) -> bool:
        """Return whether a registered writer participates in target-based discovery."""
        cls._load_writer(writer_name)

        return cls._discoverable_by_target.get(writer_name, True)

    @classmethod
    def contains(cls, writer_name: str) -> bool:
        """
        Test if a writer is available with this name
        Parameters
        ----------
        writer_name

        Returns
        -------

        """
        cls._discover_entry_points()

        return writer_name in cls._writers or writer_name in cls._entry_points

    @classmethod
    def clear(cls) -> None:
        """
        Clear all registered writers.

        Returns
        -------

        """
        cls._writers.clear()
        cls._entry_points.clear()
        cls._discoverable_by_target.clear()
        cls._enabled.clear()
        cls._priorities.clear()
