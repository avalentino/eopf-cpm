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
Logging setup helpers.

This module intentionally stays independent from :class:`EOConfiguration`.
Callers that want to drive logging from configuration values must read those
values themselves, then call the helpers below explicitly.
"""

from __future__ import annotations

import copy
import logging
import re
from collections.abc import Iterator, Sequence
from json import load
from logging import CRITICAL, DEBUG, ERROR, INFO, NOTSET, WARNING, LogRecord
from logging.config import dictConfig
from pathlib import Path
from typing import Any

import yaml
from yaml import SafeLoader

from eopf.exceptions import (
    LoggingConfigurationDirDoesNotExist,
    LoggingConfigurationFileTypeNotSupported,
    LoggingDictConfigurationInvalid,
)
from eopf.exceptions.warnings import (
    LoggingDictConfigurationIsNotValid,
    LoggingLevelIsNoneStandard,
    NoLoggingConfigurationFile,
)

DEFAULT_CFG_DIR = Path(__file__).parent / "conf"
DEFAULT_LOG_FORMAT = "%(asctime)s : [%(levelname)s] %(name)s : %(module)s : %(funcName)s :: %(message)s"
DEFAULT_LOG_LEVEL = logging.INFO
PROGRESS_LOG_LEVEL = 25
PROGRESS_LOG_LEVEL_NAME = "PROGRESS"
STANDARD_LOG_LEVELS = {DEBUG, INFO, PROGRESS_LOG_LEVEL, WARNING, ERROR, CRITICAL}

logging.addLevelName(PROGRESS_LOG_LEVEL, PROGRESS_LOG_LEVEL_NAME)


class PasswordFilter(logging.Filter):
    def filter(self, record: LogRecord) -> bool:
        record.msg = obfuscate_passwords(record.getMessage())
        record.args = ()
        return True


SENSITIVE_TAGS = ["password", "pwd", "passphrase", "api_token", "username", "key", "secret", "token"]


def obfuscate_passwords(text: str, mask: str = "****") -> str:
    """
    Obfuscates sensitive data in a given string.

    Supports common formats like key-value pairs and JSON-like structures.
    """
    sensitive_pattern = rf'(["\']?({"|".join(SENSITIVE_TAGS)})["\']?\s*[:=]\s*["\']?)([^"\'\s]+)(["\']?)'
    return re.sub(sensitive_pattern, lambda m: m.group(1) + mask + m.group(4), text)


def _normalize_level(level: int | str | None, *, default: int = DEFAULT_LOG_LEVEL) -> int:
    if level is None:
        return default
    if isinstance(level, str):
        level_name = level.upper()
        normalized = logging.getLevelName(level_name)
        if isinstance(normalized, int):
            return normalized
        raise LoggingLevelIsNoneStandard(
            "The given log level is set to a value which is not Python standard",
        )
    if level == NOTSET:
        return level
    if level not in STANDARD_LOG_LEVELS:
        raise LoggingLevelIsNoneStandard(
            "The given log level is set to a value which is not Python standard",
        )
    return level


def configure_logging_from_dict(
    cfg: dict[Any, Any],
    *,
    disable_existing_loggers: bool | None = None,
) -> None:
    """
    Apply a standard Python logging ``dictConfig``.

    ``disable_existing_loggers`` is only injected when explicitly provided by
    the caller. This avoids hidden policy in the logging module.
    """
    try:
        config = copy.deepcopy(cfg)
        if disable_existing_loggers is not None:
            config.setdefault("disable_existing_loggers", disable_existing_loggers)
        dictConfig(config)
    except Exception as e:
        raise LoggingDictConfigurationIsNotValid(f"Invalid configuration, reason: {e}") from e


def configure_logging_from_file(
    cfg_path: Path | str,
    *,
    disable_existing_loggers: bool | None = None,
) -> None:
    """Load and apply a JSON or YAML logging configuration file."""
    cfg_file_path = Path(cfg_path)
    if not cfg_file_path.is_file():
        raise FileNotFoundError(f"File {cfg_file_path} can not be found")
    if cfg_file_path.suffix not in [".json", ".yaml", ".yml"]:
        raise LoggingConfigurationFileTypeNotSupported("Unsupported configuration file type")

    try:
        with cfg_file_path.open("r", encoding="utf-8") as f:
            if cfg_file_path.suffix == ".json":
                cfg = load(f)
            else:
                cfg = yaml.load(f, Loader=SafeLoader)
        configure_logging_from_dict(cfg, disable_existing_loggers=disable_existing_loggers)
    except Exception as e:
        raise LoggingDictConfigurationInvalid(
            f"Can not setup dict given logging configuration due to: {e} in file {cfg_file_path}",
        ) from e


def _iter_logging_config_files(cfg_dir: Path) -> Iterator[Path]:
    yielded: set[Path] = set()
    for pattern in ("root*.json", "root*.yaml", "root*.yml", "*.json", "*.yaml", "*.yml"):
        for cfg_path in sorted(cfg_dir.glob(pattern)):
            if cfg_path not in yielded:
                yielded.add(cfg_path)
                yield cfg_path


def configure_logging_from_directory(
    cfg_dir: Path | str,
    *,
    mandatory: bool = False,
    disable_existing_loggers: bool | None = None,
) -> dict[str, Path]:
    """Apply all JSON/YAML logging configurations from a directory."""
    cfg_dir_path = Path(cfg_dir)
    if not cfg_dir_path.is_dir():
        raise LoggingConfigurationDirDoesNotExist("The logging configuration directory must exist")

    registered: dict[str, Path] = {}
    for cfg_path in _iter_logging_config_files(cfg_dir_path):
        configure_logging_from_file(
            cfg_path,
            disable_existing_loggers=disable_existing_loggers,
        )
        registered[cfg_path.stem] = cfg_path

    if not registered and mandatory:
        raise NoLoggingConfigurationFile(
            f"No logging configuration file .json/.yaml is present in {cfg_dir_path}",
        )
    return registered


def configure_logging_from_default(
    *,
    mandatory: bool = True,
    disable_existing_loggers: bool | None = None,
) -> dict[str, Path]:
    """Apply logging configurations shipped in ``eopf.logging.conf``."""
    return configure_logging_from_directory(
        DEFAULT_CFG_DIR,
        mandatory=mandatory,
        disable_existing_loggers=disable_existing_loggers,
    )


def _has_password_filter(filters: Sequence[Any]) -> bool:
    return any(isinstance(filter_, PasswordFilter) for filter_ in filters)


def install_password_filter(logger_name: str | None = None) -> None:
    """
    Install the password filter on loggers and existing handlers.

    By default this covers the root logger and all currently registered
    loggers. Pass ``logger_name`` to limit installation to one logger. This is
    idempotent. DictConfig users can also reference
    ``eopf.logging.log.PasswordFilter`` directly in their logging file.
    """
    if logger_name is None:
        _install_password_filter_on_logger(logging.getLogger())
        for logger in logging.Logger.manager.loggerDict.values():
            if isinstance(logger, logging.Logger):
                _install_password_filter_on_logger(logger)
        return

    logger = logging.getLogger(logger_name)
    _install_password_filter_on_logger(logger)


def _install_password_filter_on_logger(logger: logging.Logger) -> None:
    if not _has_password_filter(logger.filters):
        logger.addFilter(PasswordFilter())
    for handler in logger.handlers:
        if not _has_password_filter(handler.filters):
            handler.addFilter(PasswordFilter())


def setup_basic_logging(
    level: int | str | None = None,
    format: str | None = None,  # pylint: disable=redefined-builtin
    file: str | None = None,
    *,
    obfuscate: bool = False,
) -> None:
    """Set up a standard ``logging.basicConfig`` configuration."""
    format_str = DEFAULT_LOG_FORMAT if format is None else format
    normalized_level = _normalize_level(level)
    if file is not None:
        logging.basicConfig(level=normalized_level, format=format_str, filename=file, force=True)
    else:
        logging.basicConfig(level=normalized_level, format=format_str, force=True)
    if obfuscate:
        install_password_filter()


def set_dask_log_level(level: int | str) -> None:
    """Set the level of Dask and distributed loggers."""
    normalized_level = _normalize_level(level)
    for logger_name in ("distributed", "dask"):
        logging.getLogger(logger_name).setLevel(normalized_level)
    for name, logger in logging.Logger.manager.loggerDict.items():
        if isinstance(logger, logging.Logger) and name.startswith(("distributed", "dask")):
            logger.setLevel(normalized_level)


def reset_logging() -> None:
    """Reset existing loggers without orphaning module-level logger instances."""
    logging.disable(logging.NOTSET)

    root = logging.getLogger()
    for handler in root.handlers[:]:
        root.removeHandler(handler)
        handler.close()
    root.filters.clear()
    root.setLevel(logging.WARNING)

    for obj in list(logging.root.manager.loggerDict.values()):
        if not isinstance(obj, logging.Logger):
            continue

        obj.disabled = False
        obj.setLevel(logging.NOTSET)
        obj.propagate = True
        obj.filters.clear()

        for handler in obj.handlers[:]:
            obj.removeHandler(handler)
            handler.close()
