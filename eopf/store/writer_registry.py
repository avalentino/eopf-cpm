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
writer_registry.py

EOWriterRegistry

"""

from pathlib import Path
from typing import Any, Callable, Type

from eopf.exceptions.errors import EOAmbiguousWriterError, EONoRegisteredWriterError
from eopf.store.abstract import EOWriter


class EOWriterRegistry:
    """ "
    The EOWriter registry
    """

    _writers: dict[str, Type[EOWriter]] = {}

    @classmethod
    def register(
        cls,
        name: str,
    ) -> Callable[
        [Type[EOWriter]],
        Type[EOWriter],
    ]:
        """
        Register a writer
        Parameters
        ----------
        name

        Returns
        -------

        """

        def decorator(
            writer_cls: Type[EOWriter],
        ) -> Type[EOWriter]:
            if name in cls._writers:
                raise ValueError(f"Writer {name!r} already registered")
            cls._writers[name] = writer_cls
            return writer_cls

        return decorator

    @classmethod
    def get_by_target(cls, filename_or_obj: str | Path | Any) -> Type[EOWriter]:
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
        matches = [writer_cls for writer_cls in cls._writers.values() if writer_cls.guess_can_write(filename_or_obj)]
        if not matches:
            raise EONoRegisteredWriterError(f"No registered writer compatible with filename : {filename_or_obj}")

        if len(matches) > 1:
            names = ", ".join(writer.__name__ for writer in matches)
            raise EOAmbiguousWriterError(f"Multiple writers are compatible with {filename_or_obj!r}: {names}")

        return matches[0]

    @classmethod
    def get_by_name(cls, name: str) -> Type[EOWriter]:
        """
        Get the product writer by asking with a specific name ( zarr etc)
        Parameters
        ----------
        name

        Returns
        -------

        """
        if name in cls._writers:
            return cls._writers[name]
        raise EONoRegisteredWriterError(
            f"No registered writer with format : {name}, available : {list(cls._writers.keys())}",
        )

    @classmethod
    def available(
        cls,
    ) -> dict[str, Type[EOWriter]]:
        """
        Get the available product writer dict
        Returns
        -------

        """
        return dict(cls._writers)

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
        return writer_name in cls._writers

    @classmethod
    def clear(cls) -> None:
        """

        Returns
        -------

        """
        cls._writers.clear()
