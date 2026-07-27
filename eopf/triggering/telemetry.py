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
"""Optional OpenTelemetry workflow callback for triggering."""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from typing import Any

from eopf import EOConfiguration, __version__
from eopf.common.type_utils import module_available
from eopf.triggering.workflow_callbacks import (
    WORKFLOW_EVENT_AFTER_OUTPUT_WRITE_FLUSH,
    WORKFLOW_EVENT_AFTER_OUTPUT_WRITE_SUBMIT,
    WORKFLOW_EVENT_AFTER_UNIT,
    WORKFLOW_EVENT_BEFORE_OUTPUT_WRITE_FLUSH,
    WORKFLOW_EVENT_BEFORE_OUTPUT_WRITE_SUBMIT,
    WORKFLOW_EVENT_BEFORE_UNIT,
    WORKFLOW_EVENT_ON_OUTPUT_WRITE_FLUSH_ERROR,
    WORKFLOW_EVENT_ON_OUTPUT_WRITE_SUBMIT_ERROR,
    WORKFLOW_EVENT_ON_UNIT_ERROR,
    WORKFLOW_EVENT_SETUP,
    WORKFLOW_EVENT_TEARDOWN,
    WorkflowCallbackContext,
)

logger = logging.getLogger(__name__)

DEFAULT_SERVICE_NAME = "eopf-cpm-triggering"
_TRACER: Any | None = None
_SDK_CONFIGURED = False

EOConfiguration().register_requested_parameter(
    "triggering__opentelemetry_enabled",
    False,
    description="Enable optional OpenTelemetry spans for triggering",
)
EOConfiguration().register_requested_parameter(
    "triggering__opentelemetry_configure_sdk",
    True,
    description="Configure OpenTelemetry SDK from standard OTEL_* environment variables when available",
)


class OpenTelemetryWorkflowCallback:
    """Workflow callback creating OpenTelemetry spans for workflow, units, and output writes."""

    def __init__(self, tracer: Any | None = None) -> None:
        """Initialize span state and resolve the tracer."""
        self._tracer = tracer if tracer is not None else _get_tracer()
        self._workflow_span_context: Any | None = None
        self._workflow_span: Any | None = None
        self._unit_span_context: Any | None = None
        self._unit_span: Any | None = None
        self._output_write_submit_span_context: Any | None = None
        self._output_write_submit_span: Any | None = None
        self._output_write_flush_span_context: Any | None = None
        self._output_write_flush_span: Any | None = None

    @property
    def active(self) -> bool:
        """Return whether OpenTelemetry tracing is active."""
        return self._tracer is not None

    def __call__(self, context: WorkflowCallbackContext) -> None:
        """Handle workflow events and maintain the corresponding spans."""
        tracer = self._tracer
        if tracer is None:
            return
        handler = self._event_handlers().get(context.event)
        if handler is not None:
            handler(context, tracer)

    def _event_handlers(self) -> dict[str, Callable[[WorkflowCallbackContext, Any], None]]:
        """Return workflow event handlers keyed by event name."""
        return {
            WORKFLOW_EVENT_SETUP: self._handle_workflow_setup,
            WORKFLOW_EVENT_BEFORE_UNIT: self._handle_before_unit,
            WORKFLOW_EVENT_AFTER_UNIT: self._handle_after_unit,
            WORKFLOW_EVENT_ON_UNIT_ERROR: self._handle_unit_error,
            WORKFLOW_EVENT_BEFORE_OUTPUT_WRITE_SUBMIT: self._handle_before_output_write_submit,
            WORKFLOW_EVENT_AFTER_OUTPUT_WRITE_SUBMIT: self._handle_after_output_write_submit,
            WORKFLOW_EVENT_ON_OUTPUT_WRITE_SUBMIT_ERROR: self._handle_output_write_submit_error,
            WORKFLOW_EVENT_BEFORE_OUTPUT_WRITE_FLUSH: self._handle_before_output_write_flush,
            WORKFLOW_EVENT_AFTER_OUTPUT_WRITE_FLUSH: self._handle_after_output_write_flush,
            WORKFLOW_EVENT_ON_OUTPUT_WRITE_FLUSH_ERROR: self._handle_output_write_flush_error,
            WORKFLOW_EVENT_TEARDOWN: self._handle_workflow_teardown,
        }

    def _handle_workflow_setup(self, context: WorkflowCallbackContext, tracer: Any) -> None:
        """Start the root workflow span."""
        self._start_workflow_span(context, tracer)

    def _handle_before_unit(self, context: WorkflowCallbackContext, tracer: Any) -> None:
        """Start a processing unit span."""
        self._start_unit_span(context, tracer)

    def _handle_after_unit(self, _context: WorkflowCallbackContext, _tracer: Any) -> None:
        """End the current processing unit span."""
        self._end_unit_span()

    def _handle_unit_error(self, context: WorkflowCallbackContext, _tracer: Any) -> None:
        """Record a unit error and end the unit span."""
        self._record_unit_error(context)
        self._end_unit_span()

    def _handle_before_output_write_submit(self, context: WorkflowCallbackContext, tracer: Any) -> None:
        """Start an output write submit span."""
        self._start_output_write_submit_span(context, tracer)

    def _handle_after_output_write_submit(self, context: WorkflowCallbackContext, _tracer: Any) -> None:
        """Finish an output write submit span."""
        self._set_output_write_submit_attributes(context)
        self._end_output_write_submit_span()

    def _handle_output_write_submit_error(self, context: WorkflowCallbackContext, _tracer: Any) -> None:
        """Record an output write submit error and end the span."""
        self._record_output_write_error(context, self._output_write_submit_span)
        self._end_output_write_submit_span()

    def _handle_before_output_write_flush(self, context: WorkflowCallbackContext, tracer: Any) -> None:
        """Start an output write flush span."""
        self._start_output_write_flush_span(context, tracer)

    def _handle_after_output_write_flush(self, _context: WorkflowCallbackContext, _tracer: Any) -> None:
        """End the current output write flush span."""
        self._end_output_write_flush_span()

    def _handle_output_write_flush_error(self, context: WorkflowCallbackContext, _tracer: Any) -> None:
        """Record an output write flush error and end the span."""
        self._record_output_write_error(context, self._output_write_flush_span)
        self._end_output_write_flush_span()

    def _handle_workflow_teardown(self, context: WorkflowCallbackContext, _tracer: Any) -> None:
        """Close any open child spans and end the workflow span."""
        self._end_output_write_flush_span()
        self._end_output_write_submit_span()
        self._end_unit_span()
        self._end_workflow_span(context)

    def _start_workflow_span(self, context: WorkflowCallbackContext, tracer: Any) -> None:
        """Start the root workflow span with workflow metadata."""
        self._end_workflow_span(context)
        self._workflow_span_context = tracer.start_as_current_span(
            "eopf.triggering.workflow",
            attributes={
                "eopf.cpm.version": __version__,
                "eopf.workflow.units": len(context.plan.workflow),
                "eopf.workflow.id": context.metadata.get(
                    "workflow_id",
                    EOConfiguration().get("triggering__id", ""),
                ),
            },
        )
        self._workflow_span = self._workflow_span_context.__enter__()

    def _end_workflow_span(self, context: WorkflowCallbackContext | None = None) -> None:
        """End the root workflow span and record final metadata."""
        if self._workflow_span is not None and context is not None:
            error_count = context.metadata.get("error_count")
            if error_count is not None:
                self._workflow_span.set_attribute("eopf.workflow.error_count", error_count)
            exception = context.metadata.get("exception")
            if isinstance(exception, BaseException):
                self._workflow_span.record_exception(exception)
                self._workflow_span.set_attribute(
                    "eopf.workflow.error_type",
                    context.metadata.get("exception_type", ""),
                )
                self._workflow_span.set_attribute(
                    "eopf.workflow.error_message",
                    context.metadata.get("exception_message", ""),
                )
        if self._workflow_span_context is not None:
            self._workflow_span_context.__exit__(None, None, None)
        self._workflow_span_context = None
        self._workflow_span = None

    def _start_unit_span(self, context: WorkflowCallbackContext, tracer: Any) -> None:
        """Start a span for a processing unit."""
        self._end_unit_span()
        unit_identifier = context.unit.identifier if context.unit is not None else None
        processing_unit_identifier = context.unit.processing_unit.identifier if context.unit is not None else None
        self._unit_span_context = tracer.start_as_current_span(
            "eopf.triggering.unit",
            attributes={
                "eopf.workflow.unit": unit_identifier,
                "eopf.processing_unit": processing_unit_identifier,
                "eopf.workflow.unit_index": context.metadata.get("unit_index"),
            },
        )
        self._unit_span = self._unit_span_context.__enter__()

    def _record_unit_error(self, context: WorkflowCallbackContext) -> None:
        """Record exception metadata on the active unit span."""
        if self._unit_span is None:
            return
        exception = context.metadata.get("exception")
        if isinstance(exception, BaseException):
            self._unit_span.record_exception(exception)
        self._unit_span.set_attribute(
            "eopf.workflow.error_type",
            context.metadata.get("exception_type", ""),
        )
        self._unit_span.set_attribute(
            "eopf.workflow.error_message",
            context.metadata.get("exception_message", ""),
        )

    def _end_unit_span(self) -> None:
        """End the active unit span, if any."""
        if self._unit_span_context is not None:
            self._unit_span_context.__exit__(None, None, None)
        self._unit_span_context = None
        self._unit_span = None

    def _start_output_write_submit_span(self, context: WorkflowCallbackContext, tracer: Any) -> None:
        """Start a span for submitting an output write."""
        self._end_output_write_submit_span()
        self._output_write_submit_span_context = tracer.start_as_current_span(
            "eopf.triggering.output_write.submit",
            attributes=self._output_write_attributes(context),
        )
        self._output_write_submit_span = self._output_write_submit_span_context.__enter__()

    def _set_output_write_submit_attributes(self, context: WorkflowCallbackContext) -> None:
        """Add final write submit attributes to the active span."""
        if self._output_write_submit_span is None:
            return
        for key, value in self._output_write_attributes(context).items():
            self._output_write_submit_span.set_attribute(key, value)

    def _end_output_write_submit_span(self) -> None:
        """End the active output write submit span, if any."""
        if self._output_write_submit_span_context is not None:
            self._output_write_submit_span_context.__exit__(None, None, None)
        self._output_write_submit_span_context = None
        self._output_write_submit_span = None

    def _start_output_write_flush_span(self, context: WorkflowCallbackContext, tracer: Any) -> None:
        """Start a span for flushing an output write job."""
        self._end_output_write_flush_span()
        self._output_write_flush_span_context = tracer.start_as_current_span(
            "eopf.triggering.output_write.flush",
            attributes=self._output_write_attributes(context),
        )
        self._output_write_flush_span = self._output_write_flush_span_context.__enter__()

    def _end_output_write_flush_span(self) -> None:
        """End the active output write flush span, if any."""
        if self._output_write_flush_span_context is not None:
            self._output_write_flush_span_context.__exit__(None, None, None)
        self._output_write_flush_span_context = None
        self._output_write_flush_span = None

    @staticmethod
    def _output_write_attributes(context: WorkflowCallbackContext) -> dict[str, Any]:
        """Build OpenTelemetry attributes for output write spans."""
        attributes = {
            "eopf.output.id": context.metadata.get("output_id"),
            "eopf.output.name": context.metadata.get("output_name"),
            "eopf.output.path": context.metadata.get("product_path", context.metadata.get("output_path")),
            "eopf.output.engine": context.metadata.get("engine"),
            "eopf.output.write_is_delayed": context.metadata.get("write_is_delayed"),
            "eopf.output.write_action": context.metadata.get("action"),
            "eopf.workflow.unit": context.unit.identifier if context.unit is not None else None,
        }
        return {key: value for key, value in attributes.items() if value is not None}

    @staticmethod
    def _record_output_write_error(context: WorkflowCallbackContext, span: Any | None) -> None:
        """Record output write exception metadata on a span."""
        if span is None:
            return
        exception = context.metadata.get("exception")
        if isinstance(exception, BaseException):
            span.record_exception(exception)
        span.set_attribute("eopf.output.write_error_type", context.metadata.get("exception_type", ""))
        span.set_attribute("eopf.output.write_error_message", context.metadata.get("exception_message", ""))


def build_opentelemetry_workflow_callback() -> OpenTelemetryWorkflowCallback | None:
    """Build the optional OpenTelemetry callback if it is enabled and available."""
    callback = OpenTelemetryWorkflowCallback()
    return callback if callback.active else None


def _opentelemetry_enabled() -> bool:
    """Return whether triggering OpenTelemetry instrumentation is enabled."""
    if os.getenv("OTEL_SDK_DISABLED", "").lower() == "true":
        return False
    return bool(EOConfiguration().get("triggering__opentelemetry_enabled", False))


def _get_tracer() -> Any | None:
    """Return the cached tracer, creating and configuring it when requested."""
    global _TRACER

    if not _opentelemetry_enabled():
        return None
    if _TRACER is not None:
        return _TRACER
    if not module_available("opentelemetry.trace"):
        logger.warning("OpenTelemetry triggering instrumentation disabled: opentelemetry-api is not installed")
        return None

    from opentelemetry import trace

    if bool(EOConfiguration().get("triggering__opentelemetry_configure_sdk", True)):
        _configure_sdk_from_environment(trace)
    _TRACER = trace.get_tracer("eopf.triggering")
    return _TRACER


def _configure_sdk_from_environment(trace: Any) -> None:
    """Configure the OpenTelemetry SDK from environment variables once."""
    global _SDK_CONFIGURED

    if _SDK_CONFIGURED:
        return
    _SDK_CONFIGURED = True
    if not module_available("opentelemetry.sdk.trace"):
        logger.warning("OpenTelemetry SDK configuration skipped: opentelemetry-sdk is not installed")
        return

    try:
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
    except ImportError as exc:
        logger.warning("OpenTelemetry SDK configuration skipped: %s", exc)
        return

    provider = TracerProvider(
        resource=Resource.create(
            {
                "service.name": os.getenv("OTEL_SERVICE_NAME", DEFAULT_SERVICE_NAME),
            },
        ),
    )
    exporter = _build_span_exporter(ConsoleSpanExporter)
    if exporter is not None:
        provider.add_span_processor(BatchSpanProcessor(exporter))

    try:
        trace.set_tracer_provider(provider)
    except Exception as exc:  # pragma: no cover - depends on external OpenTelemetry process state
        logger.debug("OpenTelemetry tracer provider was not installed by triggering: %s", exc)


def _build_span_exporter(console_exporter_cls: Any) -> Any | None:
    """Build the configured span exporter, if one is available."""
    exporter_names = {
        exporter.strip().lower()
        for exporter in os.getenv("OTEL_TRACES_EXPORTER", "otlp").split(",")
        if exporter.strip()
    }
    if not exporter_names or "none" in exporter_names:
        return None
    if "console" in exporter_names:
        return console_exporter_cls()
    if "otlp" not in exporter_names:
        logger.warning("Unsupported OTEL_TRACES_EXPORTER value for triggering: %s", sorted(exporter_names))
        return None
    if not module_available("opentelemetry.exporter.otlp.proto.grpc.trace_exporter"):
        logger.warning("OpenTelemetry OTLP exporter skipped: opentelemetry-exporter-otlp is not installed")
        return None

    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

    return OTLPSpanExporter()
