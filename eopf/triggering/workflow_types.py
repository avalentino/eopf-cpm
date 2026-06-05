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

"""Shared workflow execution types used by triggering helper modules."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, TypeAlias

from eopf.common.types import Job
from eopf.computing.types import MutableMappingDataType


@dataclass
class OutputWriteStatus:
    """Status for one output write operation."""

    writer_params: dict[str, Any]
    reopen_params: dict[str, Any] | None
    product_path: str
    product_name: str | None
    product_id: str
    job: Job | None
    write_started_at: float
    write_is_delayed: bool
    engine: str | None = None
    unit_identifier: str | None = None
    output_name: str | None = None
    write_submit_seconds: float | None = None
    write_finished_at: float | None = None

    @property
    def write_total_seconds(self) -> float | None:
        """Return total write time when the write completion time is known."""
        if self.write_finished_at is None:
            return None
        return self.write_finished_at - self.write_started_at


@dataclass
class WorkflowUnitReport:
    """Timing report for one processing unit execution.

    Attributes
    ----------
    identifier
        Workflow unit identifier, for example ``Calibration.1``.
    processing_seconds
        Time spent inside the processing unit ``run`` call.
    output_writing_seconds
        Time spent submitting declared outputs to writers for this unit.
    output_names
        Output names returned by the processing unit.
    """

    identifier: str
    processing_seconds: float
    output_writing_seconds: float
    output_names: list[str] = field(default_factory=list)


@dataclass
class WrittenProductReport:
    """Report entry for one product written by the workflow.

    Attributes
    ----------
    product_id
        Payload output id used to select the output declaration.
    path
        Resolved destination path passed to the writer.
    unit_identifier
        Workflow unit that produced this product, when known.
    output_name
        Processing-unit output name matched by the workflow output declaration.
    engine
        Writer engine used for this product.
    write_total_seconds
        Total write time when known. For delayed writes this includes the later flush.
    """

    product_id: str
    path: str
    unit_identifier: str | None
    output_name: str | None
    engine: str | None
    write_total_seconds: float | None


@dataclass
class WorkflowExecutionReport:
    """Summary of the latest workflow execution.

    Attributes
    ----------
    workflow_id
        Optional workflow id from ``triggering__id``.
    status
        Final execution status: ``not_started``, ``running``, ``completed``, ``dry_run`` or ``failed``.
    dry_run
        Whether the workflow ran in triggering dry-run mode.
    overall_seconds
        End-to-end workflow duration measured by triggering.
    input_opening_seconds
        Time spent opening declared input products.
    processing_seconds
        Sum of processing-unit ``run`` call durations.
    output_writing_seconds
        Sum of output writer submission durations measured while handling unit outputs.
    output_flush_seconds
        Time spent flushing pending output write jobs at workflow shutdown.
    error_count
        Number of errors collected by the workflow error policy.
    exception_type
        Type name of the exception that ended the workflow, when available.
    exception_message
        Exception message for failed workflows, when available.
    input_ids
        Declared input product ids.
    adf_ids
        Declared ADF ids.
    output_ids
        Declared output product ids.
    units
        Per-unit timing report entries.
    written_products
        Products written by the workflow.
    """

    workflow_id: str
    status: str = "not_started"
    dry_run: bool = False
    overall_seconds: float = 0.0
    input_opening_seconds: float = 0.0
    processing_seconds: float = 0.0
    output_writing_seconds: float = 0.0
    output_flush_seconds: float = 0.0
    error_count: int = 0
    exception_type: str | None = None
    exception_message: str | None = None
    input_ids: list[str] = field(default_factory=list)
    adf_ids: list[str] = field(default_factory=list)
    output_ids: list[str] = field(default_factory=list)
    units: list[WorkflowUnitReport] = field(default_factory=list)
    written_products: list[WrittenProductReport] = field(default_factory=list)

    def written_product_paths(self) -> list[str]:
        """Return the destination paths of products written by the workflow."""
        return [product.path for product in self.written_products]

    def format(self) -> str:
        """Return a readable multi-line report for logs."""
        return "\n".join(_format_execution_report_lines(self))


def _format_execution_report_lines(report: WorkflowExecutionReport) -> list[str]:
    """Return formatted report lines."""
    return [
        *_format_summary_lines(report),
        *_format_optional_summary_lines(report),
        *_format_unit_lines(report.units),
        *_format_written_product_lines(report.written_products),
    ]


def _format_summary_lines(report: WorkflowExecutionReport) -> list[str]:
    """Return the always-present report summary lines."""
    return [
        "Workflow execution report",
        f"  workflow_id: {report.workflow_id or '-'}",
        f"  status: {report.status}",
        f"  dry_run: {report.dry_run}",
        f"  overall: {report.overall_seconds:.2f}s",
        f"  input_opening: {report.input_opening_seconds:.2f}s",
        f"  processing_units: {report.processing_seconds:.2f}s",
        f"  output_writing: {report.output_writing_seconds:.2f}s",
        f"  output_flush: {report.output_flush_seconds:.2f}s",
        f"  errors: {report.error_count}",
    ]


def _format_optional_summary_lines(report: WorkflowExecutionReport) -> list[str]:
    """Return optional report summary lines."""
    lines = []
    if report.exception_type is not None:
        lines.append(f"  exception: {report.exception_type}: {report.exception_message}")
    lines.extend(_format_id_lines(report))
    return lines


def _format_id_lines(report: WorkflowExecutionReport) -> list[str]:
    """Return declared input, ADF and output id lines."""
    labels_and_ids = (
        ("inputs", report.input_ids),
        ("adfs", report.adf_ids),
        ("declared_outputs", report.output_ids),
    )
    return [f"  {label}: {', '.join(ids)}" for label, ids in labels_and_ids if ids]


def _format_unit_lines(units: list[WorkflowUnitReport]) -> list[str]:
    """Return per-unit report lines."""
    if not units:
        return []
    return ["  units:", *[_format_unit_line(unit) for unit in units]]


def _format_unit_line(unit: WorkflowUnitReport) -> str:
    """Return one per-unit report line."""
    outputs = ", ".join(unit.output_names) if unit.output_names else "-"
    return (
        f"    - {unit.identifier}: processing={unit.processing_seconds:.2f}s, "
        f"output_writing={unit.output_writing_seconds:.2f}s, outputs={outputs}"
    )


def _format_written_product_lines(products: list[WrittenProductReport]) -> list[str]:
    """Return written product report lines."""
    if not products:
        return []
    return ["  written_products:", *[_format_written_product_line(product) for product in products]]


def _format_written_product_line(product: WrittenProductReport) -> str:
    """Return one written product report line."""
    total = "-" if product.write_total_seconds is None else f"{product.write_total_seconds:.2f}s"
    return (
        f"    - {product.product_id}: {product.path} "
        f"(unit={product.unit_identifier or '-'}, output={product.output_name or '-'}, "
        f"engine={product.engine or '-'}, write={total})"
    )


WorkflowProducts: TypeAlias = MutableMappingDataType
OutputWriteStatuses: TypeAlias = dict[str, list[OutputWriteStatus]]
WORKFLOW_CACHE_OUTPUT = "cache"
