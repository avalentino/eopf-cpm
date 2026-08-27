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
abstract.py

EOStore abstract classes

"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar

if TYPE_CHECKING:  # pragma: no cover
    from xarray import DataTree


class EOWriter(ABC):
    """Abstract base class for product writers."""

    EXTENSIONS: ClassVar[tuple[str, ...]] = ()
    DEFAULT_EXTENSION: ClassVar[str | None] = None
    ALLOWED_MODE: ClassVar[tuple[str, ...]] = ()
    # Set to true when the writer can return a lazy/asynchronous write result.
    SUPPORTS_ASYNC_WRITE: ClassVar[bool] = False

    @abstractmethod
    def write(
        self,
        dtree: "DataTree",
        filename_or_obj: str | Path | Any,
        **kwargs: Any,
    ) -> Any:
        """
        Write ``dtree`` to ``filename_or_obj``.

        Parameters
        ----------
        dtree
            DataTree to write. It may be an in-memory tree without a backing
            Zarr store, for example when it comes from the SAFE reader.
        filename_or_obj
            Output path, URL, store, or file-like object accepted by the
            concrete writer backend.
        kwargs
            Writer-specific options.

            Concrete writers that expose named options in their signature
            should make every option after ``filename_or_obj`` keyword-only.

        Returns
        -------
        Any
            Backend-specific write result.

            Synchronous writes must be complete before returning. Their return
            value is intentionally backend-specific and callers must not rely
            on it being the output path.

            Lazy writes, for example when a writer supports ``compute=False``,
            must return a Dask delayed object representing the pending write.
            Callers that need to schedule asynchronous writes should detect and
            compute that delayed object.
        """
        raise NotImplementedError

    def validate_write_options(
        self,
        filename_or_obj: str | Path | Any,
        **kwargs: Any,
    ) -> None:
        """Validate writer-specific options without writing data."""
        mode = kwargs.get("mode")
        if mode is not None and mode not in self.allowed_mode():
            raise ValueError(f"{mode} not allowed by store {self.__class__.__name__}")

    @classmethod
    def guess_can_write(cls, filename_or_obj: str | Path | Any) -> bool:
        """
        Test if the filename looks compatible with this writer.
        No existence check is performed.

        Parameters
        ----------
        filename_or_obj : path/obj to test

        Returns
        -------
        bool
        """
        if not cls.EXTENSIONS:
            return False

        if not isinstance(filename_or_obj, (str, Path)):
            return False

        suffixes = "".join(Path(filename_or_obj).suffixes).lower()

        return any(suffixes.endswith(ext) for ext in cls.EXTENSIONS)

    @classmethod
    def allowed_mode(cls) -> tuple[str, ...]:
        """Return the modes supported by this writer."""
        return cls.ALLOWED_MODE

    @classmethod
    def get_default_extension(cls) -> str:
        """Return the default file extension for this writer."""
        if cls.DEFAULT_EXTENSION is not None:
            return cls.DEFAULT_EXTENSION
        if cls.EXTENSIONS:
            return cls.EXTENSIONS[0]
        raise ValueError(f"No extension defined for {cls.__name__}")


class EOReader(ABC):
    """Abstract base class for product readers."""

    EXTENSIONS: ClassVar[tuple[str, ...]] = ()

    @abstractmethod
    def open_datatree(
        self,
        filename_or_obj: str | Path | Any,
        **kwargs: Any,
    ) -> "DataTree":
        """
        Open a DataTree .

        Parameters
        ----------
        filename_or_obj
            Path, URL, store, or file-like object to open.

        **kwargs
            Additional keyword arguments forwarded unchanged to the selected backend.

            Notes
            -----
            Accepted keyword arguments depend on the selected reader/backend.
            Reader-specific defaults, validation, and interpretation are handled
            by the underlying reader implementation, not by this interface.
            Concrete readers that expose named options in their signature should
            make every option after ``filename_or_obj`` keyword-only.
        """
        raise NotImplementedError

    @classmethod
    def guess_can_open(cls, filename_or_obj: str | Path | Any) -> bool:
        """
        Test if this reader can likely open the given path.
        No existence check is performed.
        """

        if not cls.EXTENSIONS:
            return False

        if not isinstance(filename_or_obj, (str, Path)):
            return False

        suffixes = "".join(Path(filename_or_obj).suffixes).lower()

        return any(suffixes.endswith(ext) for ext in cls.EXTENSIONS)
