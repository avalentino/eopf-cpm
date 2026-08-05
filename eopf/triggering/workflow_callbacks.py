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
"""Callback contracts used by triggering workflow execution."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Protocol

from eopf import EOConfiguration
from eopf.common.functions_utils import parse_flag_expr
from eopf.common.type_utils import module_available
from eopf.exceptions.errors import DaskMonitorCriticalError

if TYPE_CHECKING:
    from eopf.triggering.workflow_plan import WorkflowPlan, WorkFlowUnitDescription

logger = logging.getLogger(__name__)

WORKFLOW_EVENT_SETUP = "workflow_setup"
WORKFLOW_EVENT_BEFORE_UNIT = "before_unit"
WORKFLOW_EVENT_AFTER_UNIT = "after_unit"
WORKFLOW_EVENT_ON_UNIT_ERROR = "on_unit_error"
WORKFLOW_EVENT_BEFORE_OUTPUT_WRITE_SUBMIT = "before_output_write_submit"
WORKFLOW_EVENT_AFTER_OUTPUT_WRITE_SUBMIT = "after_output_write_submit"
WORKFLOW_EVENT_ON_OUTPUT_WRITE_SUBMIT_ERROR = "on_output_write_submit_error"
WORKFLOW_EVENT_BEFORE_OUTPUT_WRITE_FLUSH = "before_output_write_flush"
WORKFLOW_EVENT_AFTER_OUTPUT_WRITE_FLUSH = "after_output_write_flush"
WORKFLOW_EVENT_ON_OUTPUT_WRITE_FLUSH_ERROR = "on_output_write_flush_error"
WORKFLOW_EVENT_TEARDOWN = "workflow_teardown"

EOConfiguration().register_requested_parameter(
    "triggering__dask_monitor__enabled",
    False,
    description="Activate dask cluster monitoring",
)
EOConfiguration().register_requested_parameter(
    "triggering__dask_monitor__cancel",
    True,
    description="Cancel dask computation when the monitor detects a configured error state",
)
EOConfiguration().register_requested_parameter(
    "triggering__dask_monitor__cancel_state",
    "PAUSED | STUCK_SPILL",
    description="Dask monitor state expression that triggers cancellation",
)


@dataclass(frozen=True)
class WorkflowCallbackContext:
    """Runtime information passed to workflow callbacks.

    Attributes
    ----------
    event
        Workflow event name. Built-in events include workflow lifecycle,
        unit execution, and output write events.
    plan
        Prepared workflow plan for read-only inspection.
    unit
        Processing unit associated with the event, when the event has one.
    metadata
        Event-specific extension data for future callback points.
    """

    event: str
    plan: WorkflowPlan
    unit: WorkFlowUnitDescription | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class WorkflowCallback(Protocol):
    """Callable invoked by the workflow at registered execution points."""

    def __call__(self, context: WorkflowCallbackContext) -> None:
        """Handle a workflow callback event."""


@dataclass(frozen=True)
class ExternalWorkflowCallback:
    """Adapter for callback functions declared in the triggering payload."""

    callback: Callable[..., None]
    parameters: dict[str, Any] = field(default_factory=dict)

    def __call__(self, context: WorkflowCallbackContext) -> None:
        """Invoke the external callback with its configured parameters."""
        self.callback(context, **self.parameters)


class DaskClusterMonitorCallback:
    """Workflow callback preserving the legacy Dask cluster health check."""

    def __init__(self) -> None:
        self._cluster_state_type: Any | None = None
        self._dask_monitor: Any | None = None
        if not EOConfiguration().triggering__dask_monitor__enabled:
            return
        if not module_available("distributed"):
            logger.warning("Dask cluster monitoring disabled: distributed is not installed")
            return

        from eopf.dask_utils.dask_cluster_monitor import ClusterState, DaskClusterMonitor

        self._dask_monitor = DaskClusterMonitor()
        self._cluster_state_type = ClusterState

    @property
    def active(self) -> bool:
        """Return whether the underlying Dask monitor is available."""
        return self._dask_monitor is not None

    def __call__(self, context: WorkflowCallbackContext) -> None:
        """Check Dask cluster health before a processing unit starts."""
        if context.event != WORKFLOW_EVENT_BEFORE_UNIT or self._dask_monitor is None:
            return

        cluster_state = self._dask_monitor.check()
        if self._cluster_state_type is None:
            return

        cancel_state = parse_flag_expr(
            EOConfiguration().triggering__dask_monitor__cancel_state,
            self._cluster_state_type,
        )
        if EOConfiguration().triggering__dask_monitor__cancel and cancel_state == cluster_state:
            state_names = [state.name for state in cluster_state]
            logger.error(f"Cluster is in error state ! {state_names}")
            raise DaskMonitorCriticalError(f"Cluster is in error state ! {state_names}")


def build_default_workflow_callbacks() -> list[WorkflowCallback]:
    """Build callbacks controlled by standard triggering configuration."""
    callbacks: list[WorkflowCallback] = []

    monitor = DaskClusterMonitorCallback()
    if monitor.active:
        callbacks.append(monitor)

    from eopf.triggering.telemetry import build_opentelemetry_workflow_callback

    telemetry = build_opentelemetry_workflow_callback()
    if telemetry is not None:
        callbacks.append(telemetry)

    return callbacks
