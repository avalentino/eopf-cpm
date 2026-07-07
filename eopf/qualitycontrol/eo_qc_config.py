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
eo_qc_config.py

Utilities for loading and resolving EO quality-control configurations.

This module discovers checklist configuration files and inspection definition
files from one or more folders, selects the appropriate checklist for a given
product type and product version, resolves parameter placeholders, and builds
runtime `EOQCConfig` instances containing typed inspection objects.

"""

import logging
import os
import re
from importlib import import_module
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Mapping, Optional, Sequence, Union

import dacite

from eopf.common.constants import EOPF_CPM_PATH
from eopf.common.file_utils import AnyPath, load_json_file
from eopf.common.functions_utils import nested_apply, semver_key, validate_semver
from eopf.config.config import EOConfiguration
from eopf.exceptions.errors import (
    EOQCConfigMalformed,
    EOQCConfigMissing,
    EOQCInspectionMalformed,
    EOQCInspectionMissing,
)
from eopf.qualitycontrol.eo_qc import EOQC
from eopf.qualitycontrol.eo_qc_factory import EOQCFactory


logger = logging.getLogger(__name__)

# Warning do not remove it initialise the factory
import_module("eopf.qualitycontrol.impl")

EOConfiguration().register_requested_parameter(
    name="qualitycontrol__folder",
    default_value=os.path.join(EOPF_CPM_PATH, "qualitycontrol/config/"),
    description="path to the folder where checklist *.json and inspections *_inspections.json are stored",
)


@dataclass
class EOQCConfig:
    """
    Fully resolved quality-control configuration for a product.

    Attributes
    ----------
    identifier : str
        Unique identifier of the selected checklist configuration.
    product_type : str
        Product type the configuration applies to.
    processing_version : str
        Processing version of the product to apply to
    version : str
        Version of the checklist configuration itself.
    inspection_map : Mapping[tuple[str, str], EOQC]
        Mapping from `(inspection_identifier, inspection_version)` to the
        instantiated inspection object.
    """

    identifier: str
    product_type: str
    processing_version: str
    version: str
    inspection_map: Mapping[str, EOQC]


class EOQCConfigRepository:
    """
    Discover, select, and build EOQC configurations from JSON definition files.

    The repository scans one or more configuration folders for:
    - checklist configuration files
    - inspection definition files

    For a given `(product_type, processing_version)`, it selects the highest
    checklist version among matching configurations, resolves parameter
    placeholders, instantiates inspection objects, and caches the result.

    Notes
    -----
    Checklist version selection currently relies on `max()` over version
    strings. If versions follow semantic versioning, they should ideally be
    parsed explicitly instead of compared lexicographically.
    """

    PATTERN_PLACEHOLDER = r"@@@(\w+)@@@"

    def __init__(self, config_folders: Optional[Sequence[Union[Path, str]]] = None) -> None:
        """
        Initialize the configuration repository.

        Parameters
        ----------
        config_folders : sequence of Path or str, optional
            Folders to scan for EOQC checklist and inspection JSON files.
            If omitted, the folder configured in
            `qualitycontrol__folder` EOConfiguration is used.
        """
        # Cache
        self._configs: dict[tuple[str, str], EOQCConfig] = {}
        self._inspections: dict[tuple[str, str], EOQC] = {}
        # Config
        self._qc_inspection_files: List[Path] = []
        self._qc_config_files: List[Path] = []
        # If set to None then no folder registered
        if config_folders is None:
            config_folders = [Path(EOConfiguration().qualitycontrol__folder)]
        for folder in config_folders:
            self.register_config_folder(folder)

    def register_config_folder(self, config_folder: Union[Path, str]) -> None:
        """
         Register a folder containing EOQC JSON configuration files.

        The folder is scanned for:
        - checklist files: `*.json` except `*_inspections.json`
        - inspection definition files: `*_inspections.json`

        Parameters
        ----------
        config_folder : Path or str
            Folder to scan.

        Raises
        ------
        ValueError
            If the provided path does not exist or is not a directory.
        """
        logger.debug(f"Added EOQC config folder : {str(config_folder)}")
        config_path = Path(config_folder)
        if not config_path.exists() or not config_path.is_dir():
            raise ValueError(f"No folder found under {config_path}")
        self._qc_config_files.extend(
            [j for j in config_path.glob("*json") if not j.name.endswith("_inspections.json")],
        )
        self._qc_inspection_files.extend(config_path.glob("*_inspections.json"))
        logger.debug(f"Loaded config files : {self._qc_config_files}")
        logger.debug(f"Loaded inspection files : {self._qc_inspection_files}")

    def get_config(
        self,
        product_type: str,
        processing_version: str,
        parameters: Optional[dict[str, Any]] = None,
    ) -> EOQCConfig:
        """
         Return the resolved EOQC configuration for a product type/version.

        The matching checklist configuration is selected by product type and
        product version. If several checklist files match, the one with the
        highest checklist version is used.

        Parameters
        ----------
        product_type : str
            Product type to resolve.
        processing_version : str
            Product version to resolve.
        parameters : dict[str, Any], optional
            Placeholder replacement values used when building inspections.

        Returns
        -------
        EOQCConfig
            The resolved quality-control configuration.

        Raises
        ------
        EOQCConfigMissing
            If no compatible checklist configuration is found.
        EOQCConfigMalformed
            If a matching checklist file is invalid.
        """
        validate_semver(processing_version, "processing_version")
        # caching
        if (product_type, processing_version) in self._configs:
            return self._configs[(product_type, processing_version)]

        qc_config_dict = self._select_config_dict(product_type, processing_version)
        config = self._build_config(qc_config_dict, parameters)
        self._configs[(product_type, processing_version)] = config
        return config

    def load_config_file(
        self,
        config_file: Union[AnyPath, str],
        parameters: Optional[dict[str, Any]] = None,
    ) -> EOQCConfig:
        """
         Load and resolve a checklist configuration directly from a JSON file.

        Unlike `get_config()`, this method does not perform product lookup.
        It reads the provided file, validates its required fields, resolves
        placeholders, and builds an `EOQCConfig`.

        Parameters
        ----------
        config_file : AnyPath or str
            Path to the checklist configuration file.
        parameters : dict[str, Any], optional
            Placeholder replacement values used when building inspections.

        Returns
        -------
        EOQCConfig
            The resolved quality-control configuration.

        Raises
        ------
        EOQCConfigMalformed
            If the file content is missing required fields.
        """
        config_content = load_json_file(config_file)
        if "identifier" not in config_content:
            raise EOQCConfigMalformed(f"No identifier found in {config_file}")
        if "product_type" not in config_content:
            raise EOQCConfigMalformed(f"No Product type info in {config_file}")
        if "processing_version" not in config_content:
            raise EOQCConfigMalformed(f"No Processing version info in {config_file}")
        if "version" not in config_content:
            raise EOQCConfigMalformed(f"No Version info in {config_file}")
        if "inspection_list" not in config_content:
            raise EOQCConfigMalformed(f"No inspection_list found in {config_file}")

        validate_semver(config_content["version"], "version")
        validate_semver(config_content["processing_version"], "processing_version")
        return self._build_config(config_content, parameters=parameters)

    def _select_config_dict(
        self,
        product_type: str,
        processing_version: str,
    ) -> dict[str, Any]:
        """
        Select the checklist configuration dictionary matching a product.

        All discovered checklist files are inspected. Among files matching the
        requested `product_type` and `processing_version`, the checklist with the
        highest configuration `version` is returned.

        Parameters
        ----------
        product_type : str
            Product type to match.
        processing_version : str
            Product version to match.

        Returns
        -------
        dict[str, Any]
            Parsed JSON content of the selected checklist configuration.

        Raises
        ------
        EOQCConfigMalformed
            If a candidate configuration file is missing required fields.
        EOQCConfigMissing
            If no matching checklist configuration is found.
        """
        matching_configs: list[tuple[str, dict[str, Any]]] = []
        for config_file in self._qc_config_files:
            config_content = load_json_file(config_file)
            if "product_type" not in config_content:
                raise EOQCConfigMalformed(f"No Product type info in {config_file}")
            if "processing_version" not in config_content:
                raise EOQCConfigMalformed(f"No Processing version info in {config_file}")
            if "version" not in config_content:
                raise EOQCConfigMalformed(f"No Version info in {config_file}")
            validate_semver(config_content["processing_version"], "processing_version")
            validate_semver(config_content["version"], "version")

            if (
                config_content["product_type"] == product_type
                and config_content["processing_version"] == processing_version
            ):
                if "inspection_list" not in config_content:
                    raise EOQCConfigMalformed(f"No inspection_list found in {config_file}")
                logger.debug(f"Found config file {config_file} : {product_type}:{processing_version}")
                matching_configs.append((config_content["version"], config_content))

        if matching_configs:
            selected_config_version, selected_config_checklist = max(
                matching_configs,
                key=lambda version_and_cfg: semver_key(version_and_cfg[0]),
            )
            logger.debug(f"Selected version: {selected_config_version}")
            return selected_config_checklist

        raise EOQCConfigMissing(
            f"No config was found for product_type : {product_type}/{processing_version} in {self._qc_config_files}",
        )

    def _build_config(self, config_dict: dict[str, Any], parameters: Optional[dict[str, Any]] = None) -> EOQCConfig:
        """
        Build an `EOQCConfig` from a checklist configuration dictionary.

        This method resolves placeholder values in inspection definitions,
        instantiates typed `EOQC` inspection objects through `EOQCFactory`,
        and assembles the final inspection mapping.

        Parameters
        ----------
        config_dict : dict[str, Any]
            Parsed checklist configuration content.
        parameters : dict[str, Any], optional
            Values used to resolve `@@@NAME@@@` placeholders.

        Returns
        -------
        EOQCConfig
            The fully resolved configuration.

        Raises
        ------
        KeyError
            If a required placeholder value is missing.
        EOQCInspectionMissing
            If a referenced inspection definition cannot be found.
        EOQCInspectionMalformed
            If an inspection definition file is invalid.
        """
        inspection_entries: dict[str, str] = config_dict["inspection_list"]
        resolved_inspections: dict[str, EOQC] = {}
        runtime_parameters = {} if parameters is None else parameters
        for inspection_id, inspection_version in inspection_entries.items():
            self._build_inspection(inspection_id, inspection_version, resolved_inspections, runtime_parameters)

        return EOQCConfig(
            product_type=config_dict["product_type"],
            processing_version=config_dict["processing_version"],
            version=config_dict["version"],
            identifier=config_dict["identifier"],
            inspection_map=resolved_inspections,
        )

    def _build_inspection(
        self,
        inspection_id: str,
        inspection_version: str,
        resolved_inspections: dict[str, EOQC],
        runtime_parameters: dict[Any, Any] | dict[str, Any],
    ) -> None:
        """
        Resolve and instantiate one inspection entry into the runtime mapping.

        The inspection definition is loaded by identifier and version, optional
        placeholders are substituted from `runtime_parameters`, and the result
        is converted to the corresponding `EOQC` type. Group inspections are
        expanded into their child inspections. Definitions without placeholders
        are cached in `_inspections`.

        Parameters
        ----------
        inspection_id : str
            Inspection identifier to resolve.
        inspection_version : str
            Version of the inspection definition to load.
        resolved_inspections : dict[str, EOQC]
            Mutable mapping populated with resolved inspection instances.
        runtime_parameters : dict[Any, Any] | dict[str, Any]
            Placeholder replacement values used during inspection resolution.

        Raises
        ------
        KeyError
            If a required placeholder value is missing.
        EOQCInspectionMissing
            If the requested inspection definition cannot be found.
        EOQCInspectionMalformed
            If an inspection definition is invalid.
        """
        inspection_json_base = self._load_inspection_definition(inspection_id, inspection_version)
        has_placeholders = EOQCConfigRepository._contains_placeholder(inspection_json_base)
        if (inspection_id, inspection_version) in self._inspections and not has_placeholders:
            resolved_inspections[inspection_id] = self._inspections[(inspection_id, inspection_version)]
        else:
            try:
                inspection_json = self._resolve_placeholders(
                    inspection_json_base,
                    parameters=runtime_parameters,
                )
            except KeyError as e:
                raise KeyError(f"Missing replacement parameter for inspection {inspection_id} : {e}") from e
            if inspection_json["type"] == "group":
                for sub_id, sub_version in inspection_json["inspections"].items():
                    sub_inspection_dict_base = self._load_inspection_definition(sub_id, sub_version)
                    try:
                        sub_inspection_dict = self._resolve_placeholders(
                            sub_inspection_dict_base,
                            parameters=runtime_parameters,
                        )
                    except KeyError as e:
                        raise KeyError(f"Missing replacement parameter for inspection {sub_id} : {e}") from e
                    sub_inspection_type = EOQCFactory.get_eoqc_type(sub_inspection_dict["type"])
                    sub_inspection = dacite.from_dict(sub_inspection_type, sub_inspection_dict)
                    resolved_inspections[sub_id] = sub_inspection
                    if not has_placeholders:
                        self._inspections[(sub_id, sub_version)] = sub_inspection
            else:
                inspection_type = EOQCFactory.get_eoqc_type(inspection_json["type"])
                inspection = dacite.from_dict(inspection_type, inspection_json)
                resolved_inspections[inspection_id] = inspection
                if not has_placeholders:
                    self._inspections[(inspection_id, inspection_version)] = inspection

    def _load_inspection_definition(self, inspection_id: str, inspection_version: str) -> dict[str, Any]:
        """
        Load a specific inspection definition by identifier and version.

        Parameters
        ----------
        inspection_id : str
            Inspection identifier.
        inspection_version : str
            Inspection version.

        Returns
        -------
        dict[str, Any]
            Parsed inspection definition.

        Raises
        ------
        EOQCInspectionMalformed
            If an inspection file does not contain the expected structure.
        EOQCInspectionMissing
            If the requested inspection definition cannot be found.
        """
        validate_semver(inspection_version, "inspection_version")
        for inspection_file in self._qc_inspection_files:
            inspection_content = load_json_file(inspection_file)
            if "quality_inspections" not in inspection_content:
                raise EOQCInspectionMalformed(f"No quality_inspection list in {inspection_file}")
            for inspection in inspection_content["quality_inspections"]:
                if "identifier" not in inspection:
                    raise EOQCInspectionMalformed(f"No identifier found in inspection entry from {inspection_file}")
                if "version" not in inspection:
                    raise EOQCInspectionMalformed(f"No version found in inspection entry from {inspection_file}")

                try:
                    validate_semver(inspection["version"], "inspection_version")
                except ValueError as e:
                    inspection_version = inspection["version"]
                    raise EOQCInspectionMalformed(
                        f"Invalid inspection version semver in {inspection_file}: {inspection_version}",
                    ) from e
                if inspection["identifier"] == inspection_id and inspection["version"] == inspection_version:
                    return inspection

        raise EOQCInspectionMissing(
            f"No inspection was found for identifier : {inspection_id} and version : "
            f"{inspection_version} in {self._qc_inspection_files}",
        )

    @staticmethod
    def _resolve_placeholders(config_dict: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
        """
        Replace placeholder tokens in a nested configuration structure.

        Supported placeholders must match the exact form `@@@NAME@@@`.
        When such a token is found as a full string value, it is replaced
        by `parameters["NAME"]`.

        Parameters
        ----------
        config_dict : dict[str, Any]
            Nested configuration structure to process.
        parameters : dict[str, Any]
            Replacement values keyed by placeholder name.

        Returns
        -------
        dict[str, Any]
            Configuration with placeholders resolved.

        Raises
        ------
        KeyError
            If a placeholder is encountered but no replacement value is provided.
        """

        def replace_with_dict_value(text: Any) -> Any:
            if isinstance(text, str):
                match = re.fullmatch(EOQCConfigRepository.PATTERN_PLACEHOLDER, text)
                if match:
                    key = match.group(1)  # Extract the key (FOO from @@@FOO@@@)
                    return parameters[key]  # Replace with dict value or leave as is
            return text

        # Substitute all placeholders in the text
        return nested_apply(config_dict, replace_with_dict_value)

    @staticmethod
    def _contains_placeholder(data: Any) -> bool:
        """
        Return whether a nested structure contains unresolved placeholder tokens.

        A placeholder token is a string matching the exact form `@@@NAME@@@`.

        Parameters
        ----------
        data : Any
            Value to inspect recursively.

        Returns
        -------
        bool
            True if at least one placeholder token is found, otherwise False.
        """
        if isinstance(data, str):
            return (
                re.fullmatch(EOQCConfigRepository.PATTERN_PLACEHOLDER, data) is not None
            )  # Check if the string contains @@@
        if isinstance(data, dict):
            # Check recursively for all values in the dictionary
            return any(EOQCConfigRepository._contains_placeholder(value) for value in data.values())
        if isinstance(data, list):
            # Check recursively for all elements in the list
            return any(EOQCConfigRepository._contains_placeholder(item) for item in data)
        if isinstance(data, tuple):
            # Check recursively for all elements in the tuple
            return any(EOQCConfigRepository._contains_placeholder(item) for item in data)
        # Other data types (int, float, None, etc.) are ignored
        return False
