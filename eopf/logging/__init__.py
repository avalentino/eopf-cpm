#
# Copyright 2026 CS - SOPRA STERIA
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License atf
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Explicit helpers for configuring Python standard logging."""

# PEP 328 explicit relative imports are intentional here for package re-exports.
from .log import (
    PROGRESS_LOG_LEVEL,
    PROGRESS_LOG_LEVEL_NAME,
    PasswordFilter,
    configure_logging_from_default,
    configure_logging_from_dict,
    configure_logging_from_directory,
    configure_logging_from_file,
    install_password_filter,
    obfuscate_passwords,
    reset_logging,
    set_dask_log_level,
    setup_basic_logging,
)
from .progress import (
    ProgressLogFormat,
    format_progress_log_message,
    get_configured_progress_log_format,
    get_configured_progress_log_level,
    log_progress,
    resolve_progress_log_format,
    resolve_progress_log_level,
)

__all__ = [
    "PROGRESS_LOG_LEVEL",
    "PROGRESS_LOG_LEVEL_NAME",
    "PasswordFilter",
    "ProgressLogFormat",
    "configure_logging_from_default",
    "configure_logging_from_dict",
    "configure_logging_from_directory",
    "configure_logging_from_file",
    "format_progress_log_message",
    "get_configured_progress_log_format",
    "get_configured_progress_log_level",
    "install_password_filter",
    "log_progress",
    "obfuscate_passwords",
    "reset_logging",
    "resolve_progress_log_format",
    "resolve_progress_log_level",
    "set_dask_log_level",
    "setup_basic_logging",
]
