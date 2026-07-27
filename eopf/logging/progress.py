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
"""Progress logging helpers independent from triggering orchestration."""

from __future__ import annotations

import logging
from enum import StrEnum

from eopf.common.execution_status import get_execution_status, update_execution_progress
from eopf.config.config import EOConfiguration
from eopf.logging.log import PROGRESS_LOG_LEVEL as _PROGRESS_LOG_LEVEL  # noqa: F401

PROGRESS_LOG_LEVEL_PARAM = "logging__progress_level"
PROGRESS_LOG_FORMAT_PARAM = "logging__progress_format"

EOConfiguration().register_requested_parameter(
    PROGRESS_LOG_LEVEL_PARAM,
    "INFO",
    description="Log level used for progress messages. Use PROGRESS for the custom progress level.",
)
EOConfiguration().register_requested_parameter(
    PROGRESS_LOG_FORMAT_PARAM,
    "FULL",
    description="Message format used for progress logs. Use PERCENTAGE to log only the percentage.",
)


class ProgressLogFormat(StrEnum):
    """Supported progress log message formats."""

    FULL = "FULL"
    PERCENTAGE = "PERCENTAGE"


def resolve_progress_log_level(level: int | str) -> int:
    """Resolve a configured progress log level name or value."""
    if isinstance(level, int) and not isinstance(level, bool):
        return level
    if isinstance(level, str):
        level_value = level.strip()
        if level_value.isdecimal():
            return int(level_value)
        resolved_level = logging.getLevelName(level_value.upper())
        if isinstance(resolved_level, int):
            return resolved_level
    raise ValueError(f"Invalid progress log level: {level!r}")


def resolve_progress_log_format(log_format: ProgressLogFormat | str) -> ProgressLogFormat:
    """Resolve the configured progress log message format."""
    if isinstance(log_format, ProgressLogFormat):
        return log_format
    normalized_format = log_format.strip().upper()
    if normalized_format in {ProgressLogFormat.FULL.value, "MESSAGE"}:
        return ProgressLogFormat.FULL
    if normalized_format in {ProgressLogFormat.PERCENTAGE.value, "PERCENT", "PERCENTAGE_ONLY"}:
        return ProgressLogFormat.PERCENTAGE
    raise ValueError(f"Invalid progress log format: {log_format!r}")


def get_configured_progress_log_level() -> int:
    """Return the configured progress logging level."""
    raw_level: object = EOConfiguration().get(PROGRESS_LOG_LEVEL_PARAM, "INFO")
    if raw_level is None:
        return resolve_progress_log_level("INFO")
    if isinstance(raw_level, int | str) and not isinstance(raw_level, bool):
        return resolve_progress_log_level(raw_level)
    raise ValueError(f"Invalid progress log level: {raw_level!r}")


def get_configured_progress_log_format() -> ProgressLogFormat:
    """Return the configured progress logging message format."""
    raw_format: object = EOConfiguration().get(PROGRESS_LOG_FORMAT_PARAM, ProgressLogFormat.FULL.value)
    if raw_format is None:
        return resolve_progress_log_format(ProgressLogFormat.FULL)
    if isinstance(raw_format, ProgressLogFormat | str):
        return resolve_progress_log_format(raw_format)
    raise ValueError(f"Invalid progress log format: {raw_format!r}")


def format_progress_log_message(
    percent: int,
    message: str,
    *,
    log_format: ProgressLogFormat,
    note: str | None = None,
    prefix: str = "Progress",
) -> str:
    """Format a progress log message."""
    if log_format == ProgressLogFormat.PERCENTAGE:
        return f"{percent}%"
    note_part = f" ({note})" if note else ""
    return f"{prefix}: {percent}% - {message}{note_part}"


def log_progress(
    percent: int,
    message: str = "progress",
    *,
    logger_name: str | None = None,
    note: str | None = None,
    prefix: str = "Progress",
) -> int:
    """Update execution progress and emit a progress log record."""
    current_percent = get_execution_status().progress_percent
    progress_percent = update_execution_progress(max(percent, current_percent))
    logger = logging.getLogger(logger_name)
    logger.log(
        get_configured_progress_log_level(),
        format_progress_log_message(
            progress_percent,
            message,
            log_format=get_configured_progress_log_format(),
            note=note,
            prefix=prefix,
        ),
    )
    return get_execution_status().progress_percent
