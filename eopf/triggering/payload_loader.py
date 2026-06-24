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
"""Triggering payload loading helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from eopf.common import file_utils
from eopf.common.env_utils import resolve_env_vars
from eopf.common.yaml_codecs import register_yaml_codecs
from eopf.config.config import EOConfiguration
from eopf.exceptions.errors import TriggerInvalidWorkflow
from eopf.triggering.parsers import DotEnvSection, load_section

INCLUDABLE_PAYLOAD_SECTIONS = ("workflow", "breakpoints", "io", "I/O", "context_managers", "workflow_callbacks")


def load_triggering_payload_file(payload_file: str | Path) -> dict[str, Any]:
    """Load a triggering payload file and resolve supported section includes.

    The ``workflow``, ``breakpoints``, ``io``/``I/O`` and ``context_managers``
    sections may be replaced by a YAML file path. Relative include paths are
    resolved from the file that declares them.
    """
    register_yaml_codecs()
    payload = _load_triggering_yaml_file(Path(payload_file).resolve())
    if not isinstance(payload, dict):
        raise TriggerInvalidWorkflow(f"Triggering payload {payload_file} must contain a YAML mapping")
    return payload


def prepare_triggering_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Load payload dotenv files, then resolve environment variables.

    Dotenv file paths are resolved against the current environment first. Once
    the files are loaded, environment values are refreshed in EOConfiguration
    and the complete payload is resolved.
    """
    dotenvs = [resolve_env_vars(dotenv).resolve() for dotenv in load_section(payload, DotEnvSection).dotenv]
    _load_dotenvs(dotenvs)
    return resolve_env_vars(payload)


def _load_triggering_yaml_file(payload_file: Path) -> Any:
    payload = file_utils.load_yaml_file(payload_file)
    if not isinstance(payload, dict):
        return payload

    for section in INCLUDABLE_PAYLOAD_SECTIONS:
        section_value = payload.get(section)
        if isinstance(section_value, str):
            include_path = Path(resolve_env_vars(section_value))
            if not include_path.is_absolute():
                include_path = payload_file.parent / include_path
            payload[section] = _load_triggering_yaml_file(include_path.resolve())

    return payload


def _load_dotenvs(dotenvs: list[Path]) -> None:
    for envfile in dotenvs:
        if not envfile.is_file():
            raise TriggerInvalidWorkflow(f"{envfile} dotenv file from dotenv  section doesn't exists")
        load_dotenv(str(envfile))
    if dotenvs:
        EOConfiguration().refresh_environ()
