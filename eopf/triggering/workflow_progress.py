#
# Copyright (C) 2026 CS Group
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
"""Progress logging for triggering workflows."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from eopf import EOConfiguration

if TYPE_CHECKING:
    from eopf.triggering.workflow_plan import WorkFlowUnitDescription

logger = logging.getLogger(__name__)


class WorkflowProgressLogger:
    """Log coarse workflow progress estimates at stable orchestration milestones."""

    def __init__(self, total_units: int) -> None:
        """Initialize progress tracking for a workflow run."""
        self._total_units = max(total_units, 0)
        self._current_percent = 0
        self._terminal_logged = False

    @property
    def enabled(self) -> bool:
        """Return whether progress logging is enabled."""
        return bool(EOConfiguration().get("triggering__progress_logging", True))

    def start(self) -> None:
        """Log workflow start."""
        self._log(0, "starting workflow")

    def inputs_opened(self) -> None:
        """Log that input products have been opened."""
        self._log(10, "input products opened")

    def unit_started(self, unit_index: int, unit_description: WorkFlowUnitDescription) -> None:
        """Log that a processing unit is starting."""
        percent = self._unit_percent(unit_index, 0.0)
        self._log(
            percent,
            f"running unit {unit_index + 1}/{self._total_units}: {unit_description.identifier}",
        )

    def unit_executed(
        self,
        unit_index: int,
        unit_description: WorkFlowUnitDescription,
        elapsed_seconds: float,
    ) -> None:
        """Log that a processing unit run call completed."""
        percent = self._unit_percent(unit_index, 0.6)
        self._log(
            percent,
            f"unit {unit_index + 1}/{self._total_units} run call completed: "
            f"{unit_description.identifier} in {elapsed_seconds:.2f}s",
        )

    def unit_outputs_handled(
        self,
        unit_index: int,
        unit_description: WorkFlowUnitDescription,
        elapsed_seconds: float,
    ) -> None:
        """Log that processing unit outputs have been handled."""
        percent = self._unit_percent(unit_index, 1.0)
        self._log(
            percent,
            f"unit {unit_index + 1}/{self._total_units} outputs handled: "
            f"{unit_description.identifier} in {elapsed_seconds:.2f}s",
        )

    def flushing_outputs(self) -> None:
        """Log that pending output write jobs are being flushed."""
        self._log(90, "flushing pending output write jobs")

    def complete(self) -> None:
        """Log workflow completion."""
        self._log(100, "workflow completed")
        self._terminal_logged = True

    def failed(self) -> None:
        """Log workflow failure if no terminal progress was logged yet."""
        if not self.enabled or self._terminal_logged:
            return
        logger.info(f"Workflow progress: {self._current_percent}% - workflow failed before completion")
        self._terminal_logged = True

    def _unit_percent(self, unit_index: int, unit_fraction: float) -> int:
        """Compute the estimated progress percentage for a unit phase."""
        if self._total_units == 0:
            return 80
        units_completed = unit_index + unit_fraction
        return 10 + int((units_completed / self._total_units) * 80)

    def _log(self, percent: int, message: str, note: str | None = None) -> None:
        """Log a progress message if progress logging is enabled."""
        enabled = self.enabled
        if not enabled:
            return
        percent = max(self._current_percent, min(percent, 100))
        self._current_percent = percent
        note_part = f" ({note})" if note else ""
        logger.info(f"Workflow progress: {percent}% - {message}{note_part}")
