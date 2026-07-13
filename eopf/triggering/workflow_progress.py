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
"""Progress logging for triggering workflows."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import TYPE_CHECKING

from eopf import EOConfiguration
from eopf.logging import (
    ProgressLogFormat,
    format_progress_log_message,
    get_configured_progress_log_format,
    get_configured_progress_log_level,
)

if TYPE_CHECKING:
    from eopf.triggering.workflow_plan import WorkFlowUnitDescription

logger = logging.getLogger(__name__)

_PROGRESS_BEFORE_FINAL_COMPLETION = 90
_INPUT_PRODUCT_READ_WEIGHT = 0.1
_OUTPUT_PRODUCT_WRITE_WEIGHT = 1.0


class WorkflowProgressLogger:
    """Log coarse workflow progress estimates at stable orchestration milestones."""

    def __init__(self, total_units: int) -> None:
        """Initialize progress tracking for a workflow run."""
        self._total_units = max(total_units, 0)
        self._input_read_weight = 0.0
        self._unit_processing_weights = [1.0] * self._total_units
        self._unit_output_weights = [0.0] * self._total_units
        self._total_work_weight = sum(self._unit_processing_weights)
        self._current_percent = 0
        self._terminal_logged = False
        self._level: int | None = None
        self._log_format: ProgressLogFormat | None = None

    @classmethod
    def from_workflow_units(
        cls,
        workflow_units: Sequence[WorkFlowUnitDescription],
        *,
        input_product_count: int = 0,
    ) -> "WorkflowProgressLogger":
        """Create a progress logger using static workflow work markers."""
        progress_logger = cls(total_units=len(workflow_units))
        progress_logger._input_read_weight = max(input_product_count, 0) * _INPUT_PRODUCT_READ_WEIGHT
        progress_logger._unit_processing_weights = [_get_unit_processing_complexity(unit) for unit in workflow_units]
        progress_logger._unit_output_weights = [
            len(unit.outputs) * _OUTPUT_PRODUCT_WRITE_WEIGHT for unit in workflow_units
        ]
        progress_logger._total_work_weight = (
            progress_logger._input_read_weight
            + sum(progress_logger._unit_processing_weights)
            + sum(progress_logger._unit_output_weights)
        )
        return progress_logger

    @property
    def enabled(self) -> bool:
        """Return whether progress logging is enabled."""
        return bool(EOConfiguration().get("triggering__progress_logging", True))

    @property
    def level(self) -> int:
        """Return the logging level used for workflow progress records."""
        if self._level is None:
            self._level = get_configured_progress_log_level()
        return self._level

    @property
    def log_format(self) -> ProgressLogFormat:
        """Return the message format used for workflow progress records."""
        if self._log_format is None:
            self._log_format = get_configured_progress_log_format()
        return self._log_format

    def start(self) -> None:
        """Log workflow start."""
        self._log(0, "starting workflow")

    def inputs_opened(self) -> None:
        """Log that input products have been opened."""
        self._log(self._work_percent(self._input_read_weight), "input products opened")

    def unit_started(self, unit_index: int, unit_description: WorkFlowUnitDescription) -> None:
        """Log that a processing unit is starting."""
        percent = self._unit_percent(unit_index)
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
        percent = self._unit_percent(unit_index, include_processing=True, include_outputs=False)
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
        percent = self._unit_percent(unit_index, include_processing=True, include_outputs=True)
        self._log(
            percent,
            f"unit {unit_index + 1}/{self._total_units} outputs handled: "
            f"{unit_description.identifier} in {elapsed_seconds:.2f}s",
        )

    def flushing_outputs(self) -> None:
        """Log that pending output write jobs are being flushed."""
        self._log(_PROGRESS_BEFORE_FINAL_COMPLETION, "flushing pending output write jobs")

    def complete(self) -> None:
        """Log workflow completion."""
        self._log(100, "workflow completed")
        self._terminal_logged = True

    def failed(self) -> None:
        """Log workflow failure if no terminal progress was logged yet."""
        if not self.enabled or self._terminal_logged:
            return
        logger.log(
            self.level,
            self._format_message(self._current_percent, "workflow failed before completion"),
        )
        self._terminal_logged = True

    def _unit_percent(
        self,
        unit_index: int,
        *,
        include_processing: bool = False,
        include_outputs: bool = False,
    ) -> int:
        """Compute the estimated progress percentage for a unit phase."""
        if self._total_units == 0:
            return self._work_percent(self._input_read_weight)
        clamped_index = max(0, min(unit_index, self._total_units - 1))
        completed_weight = self._input_read_weight
        completed_weight += sum(self._unit_processing_weights[:clamped_index])
        completed_weight += sum(self._unit_output_weights[:clamped_index])
        if include_processing:
            completed_weight += self._unit_processing_weights[clamped_index]
        if include_outputs:
            completed_weight += self._unit_output_weights[clamped_index]
        return self._work_percent(completed_weight)

    def _work_percent(self, completed_weight: float) -> int:
        """Convert completed workflow work into a bounded progress percentage."""
        if self._total_work_weight <= 0:
            return 0
        bounded_weight = max(0.0, min(completed_weight, self._total_work_weight))
        return int((bounded_weight / self._total_work_weight) * _PROGRESS_BEFORE_FINAL_COMPLETION)

    def _log(self, percent: int, message: str, note: str | None = None) -> None:
        """Log a progress message if progress logging is enabled."""
        percent = max(self._current_percent, min(percent, 100))
        self._current_percent = percent
        if not self.enabled:
            return
        logger.log(self.level, self._format_message(percent, message, note))

    def _format_message(self, percent: int, message: str, note: str | None = None) -> str:
        """Format a progress log message according to configuration."""
        return format_progress_log_message(
            percent,
            message,
            log_format=self.log_format,
            note=note,
            prefix="Workflow progress",
        )


def _get_unit_processing_complexity(unit_description: WorkFlowUnitDescription) -> float:
    """Return a non-negative processing complexity for one workflow unit."""
    try:
        complexity = unit_description.processing_unit.get_processing_complexity(**unit_description.parameters)
    except (AttributeError, TypeError, ValueError):
        complexity = getattr(unit_description.processing_unit, "PROCESSING_COMPLEXITY", 1.0)
    try:
        return max(float(complexity), 0.0)
    except (TypeError, ValueError):
        return 1.0
