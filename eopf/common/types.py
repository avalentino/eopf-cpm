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
types.py

utilities to handle type issues

Numpy etc


"""

from __future__ import annotations

import warnings
import weakref
from abc import ABC, abstractmethod
from types import TracebackType
from typing import (
    TYPE_CHECKING,
    Any,
    Literal,
    Mapping,
    Optional,
    Protocol,
    Self,
    Type,
    Union,
    cast,
)

import numpy as np

if TYPE_CHECKING:
    try:
        from zarr import Array as ZarrArray
        from zarr import Group as ZarrGroup
    except ImportError:
        ZarrArray = np.ndarray  # type: ignore[misc, assignment, unused-ignore]
        ZarrGroup = Any  # type: ignore[misc, assignment, unused-ignore]
    try:
        # this is V3 only
        from zarr.storage import StoreLike as ZarrStoreLike
    except ImportError:
        ZarrStoreLike = Any  # type: ignore[misc, assignment, unused-ignore]

ZarrFormat = Literal[2, 3]

__all__ = [
    "ZarrStoreLike",
    "ZarrFormat",
    "ZarrArray",
    "ZarrGroup",
    "Job",
    "ImmediateJob",
]
ChunkType = Union[
    None,
    int,
    Literal["auto"],
    tuple[int, ...],
    Mapping[Any, int | Literal["auto"] | tuple[int, ...] | None],
]


def ensure_zarr_format(value: int) -> ZarrFormat:
    if value not in (2, 3):
        raise ValueError(f"Invalid zarr_format={value}, expected 2 or 3")
    return cast(ZarrFormat, value)


class Singleton(type):
    """
    Singleton pattern holder to use as metaclass

    Can hold multiple singleton in the same

    """

    _instances: dict[Any, Any] = {}

    def __call__(cls, *args: Any, **kwargs: Any) -> Any:
        """Return the existing singleton instance or create it."""
        if cls not in cls._instances:
            cls._instances[cls] = super(Singleton, cls).__call__(*args, **kwargs)
        return cls._instances[cls]

    def clear(cls, *, gc_collect: bool = False) -> None:
        """Clear the cached singleton instance for this class."""
        cls._instances.pop(cls, None)
        if gc_collect:
            import gc

            gc.collect()

    def is_instantiated(cls) -> bool:
        return cls in cls._instances


# --------------------------------
# Future protocol
# --------------------------------


class Job(Protocol):
    """
    Minimal Future-like protocol representing the completion of an asynchronous
    or background operation.

    This protocol is intentionally compatible with common future implementations
    such as:

    - ``concurrent.futures.Future``
    - ``distributed.Future`` (Dask)
    - simple synchronous placeholders (e.g. ImmediateFuture)

    It provides the minimal subset of methods required to monitor the execution
    of an operation and retrieve its result.

    Implementations may represent operations executed:
    - synchronously
    - in background threads
    - on a distributed cluster
    """

    def done(self) -> bool:
        """
        Return True if the operation has completed.

        Completion includes both successful execution and failure.
        """

    def result(self, timeout: float | None = None) -> Any:
        """
        Return the result of the operation.

        Parameters
        ----------
        timeout : float | None, optional
            Maximum time in seconds to wait for completion. If None, wait
            indefinitely.

        Returns
        -------
        Any
            The result produced by the operation.

        Raises
        ------
        Exception
            Re-raises the exception raised by the operation if it failed.
        TimeoutError
            If the operation does not complete before the timeout expires.
        """

    def exception(self, timeout: float | None = None) -> BaseException | None:
        """
        Return the exception raised by the operation, if any.

        Parameters
        ----------
        timeout : float | None, optional
            Maximum time in seconds to wait for completion.

        Returns
        -------
        BaseException | None
            The exception raised by the operation, or None if it completed
            successfully.
        """

    def cancel(self) -> bool:
        """
        Attempt to cancel the operation.

        Returns
        -------
        bool
            True if the cancellation request was accepted, False otherwise.

        Notes
        -----
        Cancellation is cooperative and may not be supported by all
        implementations.
        """


class ImmediateJob:
    """
    Synchronous implementation of the :class:`Job` protocol.

    This class represents an operation that has already completed
    at the time the object is created.

    It is typically used when an API expects a ``Job`` but the
    underlying implementation performs the work synchronously.

    Examples
    --------

    Successful operation::

        job = ImmediateJob(result=42)
        job.done()        # True
        job.result()      # 42

    Failed operation::

        job = ImmediateJob(exception=ValueError("boom"))
        job.done()        # True
        job.exception()   # ValueError("boom")
        job.result()      # raises ValueError
    """

    def __init__(
        self,
        *,
        result: Any = None,
        exception: BaseException | None = None,
    ) -> None:
        self._result = result
        self._exception = exception

    def done(self) -> bool:
        """Return True since the operation has already completed."""
        return True

    def result(self, timeout: float | None = None) -> Any:
        """
        Return the result of the operation.

        The ``timeout`` argument is accepted for API compatibility
        but is ignored since the job is already finished.
        """
        if self._exception is not None:
            raise self._exception
        return self._result

    def exception(self, timeout: float | None = None) -> BaseException | None:
        """
        Return the exception raised by the operation, if any.

        The ``timeout`` argument is accepted for API compatibility
        but is ignored.
        """
        return self._exception

    def cancel(self) -> bool:
        """
        Attempt to cancel the operation.

        Since the job is already completed, cancellation is not possible.
        """
        return False

    def __repr__(self) -> str:
        if self._exception is not None:
            return f"ImmediateJob(exception={self._exception!r})"
        return f"ImmediateJob(result={self._result!r})"


class EOHandle(ABC):
    """
    Base for closeable context manager.

    - Public identity is immutable-ish (url, storage_options).
    - Runtime resources are lazy; explicit close() is the correct lifecycle.
    - weakref.finalize is a safety net if users forget close().

    Finalizer behavior:
      - emits a ResourceWarning
      - performs best-effort non-blocking clean-up
      - never raises
    """

    def __init__(self) -> None:
        self._closed = False

        # Don't capture self strongly in finalizer.
        self._finalizer = weakref.finalize(
            self,
            EOHandle._finalize,
            type(self).__name__,
            weakref.ref(self),
        )

    def close(self) -> None:
        """Explicit lifecycle shutdown. Idempotent."""
        if self._closed:
            return
        self._closed = True
        try:
            self._close_impl(blocking=True)
        finally:
            if self._finalizer.alive:
                self._finalizer.detach()

    @abstractmethod
    def _close_impl(self, *, blocking: bool) -> None:
        """
        Implementation hook.

        blocking=True  -> explicit close(): may wait/join/flush deterministically and raise on failure
        blocking=False -> finalizer: MUST NOT BLOCK (cancel, drop resources, best-effort)
        """

    @property
    def closed(self) -> bool:
        return self._closed

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError(f"{type(self).__name__} is closed")

    @staticmethod
    def _finalize(type_name: str, self_ref: "weakref.ReferenceType[EOHandle]") -> None:
        """
        Best-effort cleanup if user forgot close().

        MUST NOT BLOCK.
        """
        # Encourage correct usage during dev/test runs.
        warnings.warn(
            f"{type_name} was garbage-collected without an explicit close(). "
            f"Use a context manager or call close() to release resources deterministically.",
            ResourceWarning,
            stacklevel=2,
        )

        obj = self_ref()
        if obj is None:
            return

        try:
            obj._close_impl(blocking=False)
        except Exception as exc:  # nosec B110 - finalizers must never raise
            warnings.warn(
                f"Suppressed exception during finalization of {type_name}: {exc}",
                RuntimeWarning,
                stacklevel=2,
            )

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc_value: Optional[BaseException],
        traceback: Optional[TracebackType],
    ) -> None:
        self.close()
