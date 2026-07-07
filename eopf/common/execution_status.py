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
"""Thread-safe process-global status for an execution."""

from __future__ import annotations

from dataclasses import dataclass
from threading import RLock


@dataclass(frozen=True)
class ExecutionStatusSnapshot:
    """Immutable snapshot of the current execution status."""

    exit_code: int = 0
    progress_percent: int = 0


class ExecutionStatus:
    """Thread-safe mutable status shared by an execution and its processing units."""

    def __init__(self) -> None:
        """Initialize an empty execution status."""
        self._lock = RLock()
        self._exit_code = 0
        self._progress_percent = 0

    def reset(self) -> None:
        """Reset status before a new execution."""
        with self._lock:
            self._exit_code = 0
            self._progress_percent = 0

    def snapshot(self) -> ExecutionStatusSnapshot:
        """Return a consistent status snapshot."""
        with self._lock:
            return ExecutionStatusSnapshot(
                exit_code=self._exit_code,
                progress_percent=self._progress_percent,
            )

    def set_exit_code(self, exit_code: int) -> int:
        """Request a process exit code for a successful execution.

        The highest requested non-zero exit code is kept. Use ``reset`` before a
        new execution instead of trying to clear the code during a run.
        """
        if isinstance(exit_code, bool) or not isinstance(exit_code, int) or exit_code < 0:
            raise ValueError(f"Invalid execution exit code: {exit_code!r}")
        with self._lock:
            self._exit_code = max(self._exit_code, exit_code)
            return self._exit_code

    def update_progress(self, percent: int) -> int:
        """Update execution progress percentage monotonically."""
        if isinstance(percent, bool) or not isinstance(percent, int):
            raise ValueError(f"Invalid execution progress percentage: {percent!r}")
        normalized_percent = max(0, min(percent, 100))
        with self._lock:
            if normalized_percent < self._progress_percent:
                raise ValueError(
                    f"Invalid execution progress percentage: {percent!r} "
                    f"can't be less than current progress {self._progress_percent!r}",
                )
            self._progress_percent = normalized_percent
            return self._progress_percent


execution_status = ExecutionStatus()


def reset_execution_status() -> None:
    """Reset the process-global execution status."""
    execution_status.reset()


def get_execution_status() -> ExecutionStatusSnapshot:
    """Return the process-global execution status snapshot."""
    return execution_status.snapshot()


def set_execution_exit_code(exit_code: int) -> int:
    """Request a process exit code for an execution that did not raise."""
    return execution_status.set_exit_code(exit_code)


def update_execution_progress(percent: int) -> int:
    """Update execution progress percentage without logging it."""
    return execution_status.update_progress(percent)
