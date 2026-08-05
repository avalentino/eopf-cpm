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

    @classmethod
    def register(
        cls,
        name: str,
    ) -> Callable[
        [type[EOReader]],
        type[EOReader],
    ]:
        """
        Register a EOReader
        Parameters
        ----------
        name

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
            return writer_cls

        return decorator

    @classmethod
    def get_candidates_by_target(cls, filename_or_obj: str | Path | Any) -> list[type[EOReader]]:
        """
        Get the reader able to read this filename, this is a simple dummy test on the filename
        Parameters
        ----------
        filename_or_obj

        Returns
        -------
        A reader that can read this filename

        Raises
        ------
        EONoRegisteredReaderError is none found
        """
        matches = [reader_cls for reader_cls in cls._readers.values() if reader_cls.guess_can_open(filename_or_obj)]
        if not matches:
            raise EONoRegisteredReaderError(f"No registered reader compatible with filename : {filename_or_obj}")

        return matches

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
        if name in cls._readers:
            return cls._readers[name]
        raise EONoRegisteredWriterError(
            f"No registered reader with format : {name}, available : {list(cls._readers.keys())}",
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
        return dict(cls._readers)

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
