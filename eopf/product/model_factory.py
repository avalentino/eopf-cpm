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
"""Factory for loading product validation models."""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from eopf.common.constants import EOPF_CPM_PATH
from eopf.common.file_utils import load_json_file
from eopf.common.functions_utils import semver_key, validate_semver
from eopf.config.config import EOConfiguration
from eopf.exceptions.errors import ModelDefinitionError, ModelMissingError
from eopf.product.product_convention_provider import get_product_convention

logger = logging.getLogger(__name__)


# Pattern used to discover model files in directories
MODEL_FILE_PATTERN = "*.json"

# Mandatory keys expected inside model JSON files
PRODUCT_TYPE_FLAG = "product_type"
PROCESSING_VERSION_FLAG = "processing_version"
MODEL_VERSION_FLAG = "model_version"

# Alias for loaded model JSON content
ModelContentType = dict[str, Any]

EOConfiguration().register_requested_parameter(
    name="model__folder",
    default_value=os.path.join(EOPF_CPM_PATH, "product", "models"),
    param_is_optional=True,
    description="path to the folder where pydantic models are stored",
)


@dataclass(frozen=True)
class ModelDescription:
    """
    Description of a model file.

    Attributes
    ----------
    path : Path
        Path to the model JSON file.
    product_type : str
        Product type this model applies to.
    processing_version : str
        Version of the product specification.
    model_version : str
        Version of the model itself.
    """

    path: Path
    product_type: str
    processing_version: str
    model_version: str

    def __post_init__(self) -> None:
        """Validate model metadata versions after initialization."""
        get_product_convention().validate_processing_version(self.processing_version, "processing_version")
        validate_semver(self.model_version, "model_version")


def _select_latest_model(
    candidates: list[ModelDescription],
    version_getter: Callable[[ModelDescription], str],
    version_key: Callable[[str], Any],
) -> ModelDescription:
    """
    Select the candidate with the highest semantic version.

    Parameters
    ----------
    candidates : list[ModelDescription]
        List of candidate models.
    version_getter : Callable[[ModelDescription], str]
        Function extracting the version string from a candidate.

    Returns
    -------
    ModelDescription
        The candidate with the highest version.

    Raises
    ------
    ModelMissingError
        If no candidates are provided.
    """
    try:
        return max(candidates, key=lambda candidate: version_key(version_getter(candidate)))
    except ValueError as exc:
        raise ModelMissingError("No model candidate available for version selection.") from exc


class EOPFModelFactory:
    """
    Factory responsible for discovering and selecting model files.

    This factory:

    - scans configured model folders
    - registers model files with version metadata
    - selects the appropriate model based on product_type,
      processing_version and model_version

    Selection rules
    ---------------
    - product_type is mandatory
    - processing_version defaults to latest if not provided
    - model_version defaults to latest if not provided
    - duplicates (same product_type, processing_version, model_version) are forbidden
    """

    def __init__(self, model_path: str | Path | None = "default") -> None:
        """
        Initialize the model factory and register model files.

        Parameters
        ----------
        model_path : Optional[str | Path]
            Path to model directory or file.
            If "default", uses configuration (model__folder and model__alt_folder).

        Raises
        ------
        FileNotFoundError
            If no valid model path is found.
        """
        self.model_set: set[ModelDescription] = set()

        # Resolve model search paths
        if model_path == "default":
            paths = self._get_default_model_paths()
        elif model_path is None:
            raise FileNotFoundError("The model folder can not be None")
        else:
            paths = [Path(model_path)]

        # Register all existing paths
        registered_any = False
        for path in paths:
            if path.exists():
                self.register_model(path)
                registered_any = True

        if not registered_any:
            formatted_paths = ", ".join(str(path) for path in paths)
            raise FileNotFoundError(
                f"None of the configured model paths exist: {formatted_paths}",
            )

    def _get_default_model_paths(self) -> list[Path]:
        """
        Resolve default model search paths from configuration.

        Returns
        -------
        list[Path]
            List of directories to search for model files.
        """
        paths: list[Path] = []

        # Main model folder
        model_folder = EOConfiguration().get("model__folder")
        if model_folder is None:
            raise ModelMissingError("model__folder EOConfiguration is not set")

        main_path = Path(str(model_folder))
        if not main_path.is_absolute():
            main_path = Path(EOPF_CPM_PATH) / main_path
        paths.append(main_path)

        # Optional alternative folder
        if EOConfiguration().has_value("model__alt_folder"):
            alt_folder = EOConfiguration().get("model__alt_folder")
            if alt_folder is not None:
                alt_path = Path(str(alt_folder))
                if not alt_path.is_absolute():
                    alt_path = Path(EOPF_CPM_PATH) / alt_path
                paths.append(alt_path)

        return paths

    def register_model(self, path: str | Path) -> None:
        """
        Register model(s) from a file or directory.

        Parameters
        ----------
        path : str | Path
            Path to a model file or directory.
        """
        path = Path(path)
        if path.is_dir():
            self._register_dir(path)
        else:
            self._register_file(path)

    def _register_dir(self, model_dir: Path) -> None:
        """
        Register all model files in a directory.

        Parameters
        ----------
        model_dir : Path
            Directory containing model files.
        """
        if not model_dir.is_dir():
            raise FileNotFoundError(f"Given model_dir is not a directory: {model_dir}")

        model_paths = list(model_dir.glob(MODEL_FILE_PATTERN))
        for model_path in model_paths:
            self._register_file(model_path)

    def _register_file(self, model_path: Path) -> None:
        """
        Register a single model file.

        Validates mandatory fields and ensures uniqueness.

        Parameters
        ----------
        model_path : Path
            Path to the model JSON file.
        """
        if not model_path.is_file():
            raise FileNotFoundError(f"Given model_path is not a file: {model_path}")

        content = load_json_file(model_path)

        # Validate mandatory metadata fields
        for key in (PRODUCT_TYPE_FLAG, PROCESSING_VERSION_FLAG, MODEL_VERSION_FLAG):
            if key not in content:
                raise ModelDefinitionError(f"Model at {model_path} does not define mandatory field '{key}'.")

        model_description = ModelDescription(
            path=model_path,
            product_type=content[PRODUCT_TYPE_FLAG],
            processing_version=content[PROCESSING_VERSION_FLAG],
            model_version=content[MODEL_VERSION_FLAG],
        )

        # Ensure uniqueness of (product_type, processing_version, model_version)
        duplicate = next(
            (
                existing
                for existing in self.model_set
                if existing.product_type == model_description.product_type
                and existing.processing_version == model_description.processing_version
                and existing.model_version == model_description.model_version
            ),
            None,
        )
        if duplicate is not None:
            raise ModelDefinitionError(
                f"Duplicate model registration for product_type={model_description.product_type}, "
                f"processing_version={model_description.processing_version}, "
                f"model_version={model_description.model_version}: "
                f"{duplicate.path} and {model_path}",
            )

        self.model_set.add(model_description)

    def get_model_path(
        self,
        product_type: str,
        processing_version: str | None = None,
        model_version: str | None = None,
    ) -> Path:
        """
        Retrieve the path of the selected model file.

        Returns
        -------
        Path
            Path to the selected model.
        """
        selected_model = self._select_model(
            product_type=product_type,
            processing_version=processing_version,
            model_version=model_version,
        )
        logger.debug(
            f"Found model file: {selected_model.path} "
            f"with processing_version={selected_model.processing_version} "
            f"and model_version={selected_model.model_version}",
        )
        return selected_model.path

    def get_model_content(
        self,
        product_type: str,
        processing_version: str | None = None,
        model_version: str | None = None,
    ) -> ModelContentType:
        """
        Retrieve the JSON content of the selected model.

        Returns
        -------
        ModelContentType
            Parsed JSON content of the model.
        """
        selected_model = self._select_model(
            product_type=product_type,
            processing_version=processing_version,
            model_version=model_version,
        )
        content = load_json_file(selected_model.path)
        logger.debug(
            f"Found model file: {selected_model.path} "
            f"with processing_version={selected_model.processing_version} "
            f"and model_version={selected_model.model_version}",
        )
        return content

    def _select_model(
        self,
        product_type: str,
        processing_version: str | None = None,
        model_version: str | None = None,
    ) -> ModelDescription:
        """
        Core selection logic for model resolution.

        Applies filtering and version selection rules.
        """
        candidates = self._filter_models_by_type(product_type)
        if not candidates:
            raise ModelMissingError(
                f"No model found for product_type={product_type}, "
                f"processing_version={processing_version}, "
                f"model_version={model_version}",
            )

        selected_processing_version = self._resolve_processing_version(
            candidates,
            processing_version,
        )
        candidates = self._filter_models_by_processing_version(
            candidates,
            selected_processing_version,
        )

        if not candidates:
            raise ModelMissingError(
                f"No model found for product_type={product_type}, processing_version={selected_processing_version}",
            )

        return self._select_model_version(
            candidates,
            product_type,
            selected_processing_version,
            model_version,
        )

    def _filter_models_by_type(self, product_type: str) -> list[ModelDescription]:
        """Return all registered models matching a product type."""
        return [
            model_description for model_description in self.model_set if model_description.product_type == product_type
        ]

    @staticmethod
    def _resolve_processing_version(
        candidates: list[ModelDescription],
        processing_version: str | None,
    ) -> str:
        """Return the requested product version or the latest available one."""
        if processing_version is not None:
            return processing_version
        return _select_latest_model(
            candidates,
            lambda item: item.processing_version,
            get_product_convention().processing_version_key,
        ).processing_version

    @staticmethod
    def _filter_models_by_processing_version(
        candidates: list[ModelDescription],
        processing_version: str,
    ) -> list[ModelDescription]:
        """Keep only models matching the selected product version."""
        return [
            model_description
            for model_description in candidates
            if model_description.processing_version == processing_version
        ]

    @staticmethod
    def _select_model_version(
        candidates: list[ModelDescription],
        product_type: str,
        selected_processing_version: str,
        model_version: str | None,
    ) -> ModelDescription:
        """Select a model by explicit version or fall back to the latest one."""
        if model_version is None:
            return _select_latest_model(candidates, lambda item: item.model_version, semver_key)

        candidates = [
            model_description for model_description in candidates if model_description.model_version == model_version
        ]

        if not candidates:
            raise ModelMissingError(
                f"No model found for product_type={product_type}, "
                f"processing_version={selected_processing_version}, "
                f"model_version={model_version}",
            )

        if len(candidates) > 1:
            raise ModelDefinitionError(
                f"Multiple models found for product_type={product_type}, "
                f"processing_version={selected_processing_version}, "
                f"model_version={model_version}",
            )

        return candidates[0]
