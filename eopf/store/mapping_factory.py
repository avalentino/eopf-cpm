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
mapping_factory.py

mapping factory pattern for EOSafeStore conversion

"""

import logging
import os
import re
from collections.abc import Callable, Iterable
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar, TypeVar

from eopf.common.constants import EOPF_CPM_PATH
from eopf.common.file_utils import (
    AnyPath,
    load_json_file,
    pattern_missing_in_matching_files,
    replace_text_in_json,
)
from eopf.common.functions_utils import semver_key, validate_semver
from eopf.config.config import EOConfiguration
from eopf.exceptions.errors import (
    MappingDefinitionError,
    MappingMissingError,
    MappingRegistrationError,
    MissingArgumentError,
)
from eopf.store.product_recognition import EOPFProductRecognitionFactory

logger = logging.getLogger(__name__)

FILENAME_RECO = "filename_pattern"
FUNCTION_RECO = "function_uid"
PARAM_RECO = "function_params"
PRODUCT_TYPE_FLAG = "product_type"
PROCESSING_VERSION_FLAG = "processing_version"
MAPPING_VERSION_FLAG = "mapping_version"
NORMALIZATION_RULES_KEY = "normalization_rules"
MAPPING_RECOGNITION_SECTION = "recognition"
MAPPING_FILE_PATTERN = "*.json"
type MappingContentType = dict[str, Any]
type MappingFileSignature = tuple[Path, int, int]
type MappingRegistrySignature = tuple[MappingFileSignature, ...]

EOConfiguration().register_requested_parameter(
    name="mapping__default_folder",
    default_value=os.path.join(EOPF_CPM_PATH, "store/mapping/"),
    param_is_optional=False,
    description="path to the folder where mappings are stored",
)


@dataclass(frozen=True)
class MapDescription:
    """Class to define the description of a mapping"""

    path: Path
    product_type: str
    processing_version: str
    mapping_version: str

    def __post_init__(self) -> None:
        """Validate semantic versions after initialization."""
        validate_semver(self.processing_version, "processing_version")
        validate_semver(self.mapping_version, "mapping_version")


T = TypeVar("T")


def _select_latest_by_version[T](
    candidates: Iterable[T],
    version_getter: Callable[[T], str],
) -> T:
    """Return the candidate with the highest semantic version."""
    try:
        return max(candidates, key=lambda candidate: semver_key(version_getter(candidate)))
    except ValueError as exc:
        raise MappingMissingError("No mapping candidate available for version selection.") from exc


class EOPFMappingFactory:
    """
    Class allowing the matching of legacy products with mappings
    """

    _registry_cache: ClassVar[dict[Path, tuple[MappingRegistrySignature, frozenset[MapDescription]]]] = {}
    _mapping_content_cache: ClassVar[dict[Path, tuple[tuple[int, int], MappingContentType]]] = {}

    @classmethod
    def clear_cache(cls) -> None:
        """Clear cached mapping registrations and loaded mapping contents."""
        cls._registry_cache.clear()
        cls._mapping_content_cache.clear()

    def __init__(self, mapping_path: Path | str | None = "default") -> None:
        """
        Initialization of mapping set from a folder

        Parameters
        ----------
        mapping_path : Optional[Union[Path, str]]
            path to the mapping folder/file


        """
        self._mapping_set: set[MapDescription] = set()
        # Initialize the product recognition factory
        self._product_recognition_factory = EOPFProductRecognitionFactory()
        if mapping_path == "default":
            # use the default mappings
            mapping_folder = EOConfiguration().get("mapping__default_folder")
            if mapping_folder is None:
                raise MappingMissingError("mapping_folder EOOConfiguration is  not set")
            path = Path(str(mapping_folder))
        elif mapping_path is None:
            raise FileNotFoundError("The mapping folder can not be None")
        elif isinstance(mapping_path, AnyPath):
            raise TypeError("mapping_path must be a local pathlib.Path or local path string, not AnyPath")
        else:
            # use mappings under a dir provided by user
            path = Path(mapping_path)

        if not path.exists():
            raise FileNotFoundError(f"The mapping folder/file {path!s} does not exist")
        self.register_mapping(path)

    def register_mapping(self, path: str | Path, *args: Any, **kwargs: Any) -> None:
        """
        Method to register new mappings

        Parameters
        ----------
        path : str | Path
            path to the mappings
        kwargs: Any
            kwargs relative to Path
        """
        if isinstance(path, AnyPath):
            raise TypeError("mapping registration path must be a local pathlib.Path or local path string, not AnyPath")
        path_used: Path = Path(path)
        if path_used.is_dir():
            self._register_dir(path_used)
        else:
            # should be a file
            self._register_file(path_used)

    def get_mapping(
        self,
        product_path: str | Path | AnyPath | None = None,
        product_type: str | None = None,
        processing_version: str | None = None,
        mapping_version: str | None = None,
        **kwargs: Any,
    ) -> MappingContentType:
        """
        Get the mapping content associated with a product.

        Selection rules
        ---------------
        - If product_type is provided, explicit selection is used.
        - If processing_version is not provided, the latest processing_version is selected.
        - If mapping_version is not provided, the latest mapping_version is selected.
        - If product_path is also provided, the selected mapping must be compatible with it.
        - If product_type is not provided, selection is guessed from product_path.

        Parameters
        ----------
        product_path : str | AnyPath | Path | None
            Path to the legacy product.
        product_type : str | None
            Normalized product type of the mapping.
        processing_version : str | None
            Normalized processing version of the mapping.
        mapping_version : str | None
            Mapping version to select.
        kwargs : Any
            Additional kwargs forwarded to ``AnyPath.cast``.

        Raises
        ------
        MissingArgumentError
            If neither product_path nor product_type is provided.
        MappingMissingError
            If no matching mapping is found.
        ValueError
            If an explicitly selected mapping is not compatible with product_path.

        Returns
        -------
        MappingContentType
            Loaded mapping content.
        """
        normalized_product_path: AnyPath | None = None
        if product_path is not None:
            normalized_product_path = AnyPath.cast(product_path, kwargs=kwargs)

        if normalized_product_path is None and product_type is None:
            raise MissingArgumentError(
                "One must provide either product_path or product_type.",
            )

        # Explicit selection path
        if product_type is not None:
            mapping_content = self._get_mapping_explicit_product_type(
                mapping_version,
                normalized_product_path,
                product_type,
                processing_version,
            )

            return mapping_content

        normalized_mapping_content = self._get_mapping_product_path(
            mapping_version,
            normalized_product_path,
            processing_version,
        )

        return normalized_mapping_content

    def _register_dir(self, mapping_dir: Path) -> None:
        """
        Register all mappings from a directory given by mapping_dir parameter

        Parameters
        ----------
        mapping_dir : Path
            path to the mapping folder

        Raises
        ----------
        FileNotFoundError
        MappingMissingError
        MappingRegistrationError
        """
        if not mapping_dir.is_dir():
            raise FileNotFoundError(f"Given mapping_dir is not a directory: {mapping_dir!s}")
        try:
            map_paths = list(mapping_dir.glob(MAPPING_FILE_PATTERN))
            if len(map_paths) == 0:
                raise MappingRegistrationError(
                    f"No file inside the mapping_dir {mapping_dir!s} "
                    f"match the required mapping pattern: {MAPPING_FILE_PATTERN}",
                )

            cache_key = mapping_dir.resolve()
            registry_signature = self._build_registry_signature(map_paths)
            cached = self._registry_cache.get(cache_key)
            if cached is not None and cached[0] == registry_signature:
                self._mapping_set.update(cached[1])
                return

            previous_mapping_set = set(self._mapping_set)
            for map_path in map_paths:
                self._register_file(map_path)

            registered_mappings = frozenset(self._mapping_set - previous_mapping_set)
            self._registry_cache[cache_key] = (registry_signature, registered_mappings)
        except Exception as err:
            raise MappingRegistrationError(f"{err}") from err

    def _register_file(self, map_path: Path) -> None:
        """
        Register a mapping given at location given by map_path

        Parameters
        ----------
        map_path : Path
            path to the mapping

        Raises
        ----------
        FileNotFoundError
        MappingRegistrationError
        MappingDefinitionError
        """
        if not map_path.is_file():
            raise FileNotFoundError(f"Given map_path is not a file: {map_path!s}")
        try:
            map_description = self._build_map_description(map_path)
            logger.debug(f"Registered mapping: {map_description}")
            self._mapping_set.add(map_description)
        except Exception as err:
            raise MappingRegistrationError(f"Can not register map at {map_path!s} due to: {err}") from err

    @classmethod
    def _build_registry_signature(cls, map_paths: list[Path]) -> MappingRegistrySignature:
        """Return a stable signature for mapping files registered from a folder."""
        return tuple(cls._build_file_signature(map_path) for map_path in sorted(map_paths))

    @staticmethod
    def _build_file_signature(map_path: Path) -> MappingFileSignature:
        stat_result = map_path.stat()
        return (map_path.resolve(), stat_result.st_mtime_ns, stat_result.st_size)

    @classmethod
    def _build_map_description(cls, map_path: Path) -> MapDescription:
        json_data = cls._load_mapping_content(map_path)
        if MAPPING_RECOGNITION_SECTION not in json_data:
            raise MappingDefinitionError(
                f"Map at: {map_path!s}; does not have the mandatory recognition section",
            )
        file_name_pattern_present = FILENAME_RECO in json_data[MAPPING_RECOGNITION_SECTION]
        recognition_function_present = FUNCTION_RECO in json_data[MAPPING_RECOGNITION_SECTION]
        if not file_name_pattern_present and not recognition_function_present:
            raise MappingDefinitionError(
                f"Map at: {map_path!s}; doest not have any product recognition method specified",
            )

        if PRODUCT_TYPE_FLAG not in json_data:
            raise MappingDefinitionError(
                f"Map at: {map_path!s}; doest not have any product_type defined",
            )

        return MapDescription(
            path=map_path,
            product_type=json_data[PRODUCT_TYPE_FLAG],
            processing_version=json_data[PROCESSING_VERSION_FLAG],
            mapping_version=json_data[MAPPING_VERSION_FLAG],
        )

    @classmethod
    def _load_mapping_content(cls, map_path: Path) -> MappingContentType:
        cache_key = map_path.resolve()
        stat_result = map_path.stat()
        file_signature = (stat_result.st_mtime_ns, stat_result.st_size)
        cached = cls._mapping_content_cache.get(cache_key)
        if cached is None or cached[0] != file_signature:
            cls._mapping_content_cache[cache_key] = (file_signature, load_json_file(map_path))
            cached = cls._mapping_content_cache[cache_key]
        return deepcopy(cached[1])

    def _apply_normalization_rules(
        self,
        mapping_content: MappingContentType,
        product_path: str | AnyPath,
    ) -> MappingContentType:
        """
        Apply optional normalization rules based on product file contents.

        Each rule may request a text replacement in the mapping when a given
        text pattern is missing from files matched in the product.

        Parameters
        ----------
        mapping_content : MappingContentType
            Mapping content that may define normalization rules.
        product_path : str | AnyPath
            Product path used to evaluate file-based normalization conditions.

        Returns
        -------
        MappingContentType
            Mapping content after applying the configured normalization rules.
        """
        rules: list[dict[str, Any]] = mapping_content.get(NORMALIZATION_RULES_KEY, [])
        if not rules:
            return mapping_content

        for rule in rules:
            condition = self._load_normalization_condition(rule)
            if condition is None:
                continue

            if self._should_apply_normalization(product_path, condition):
                mapping_content = self._apply_normalization_replacements(
                    mapping_content,
                    condition,
                    self._load_normalization_replacements(rule),
                )

        return mapping_content

    @staticmethod
    def _load_normalization_condition(rule: dict[str, Any]) -> dict[str, str] | None:
        condition = rule.get("if_pattern_missing")
        if condition is None:
            return None
        if not isinstance(condition, dict):
            raise ValueError("Invalid if_pattern_missing rule definition")

        file_search = condition.get("file_search")
        text_pattern = condition.get("text_pattern")
        if not isinstance(file_search, str) or not isinstance(text_pattern, str):
            raise ValueError("if_pattern_missing must define string values for file_search and text_pattern")
        return {"file_search": file_search, "text_pattern": text_pattern}

    @staticmethod
    def _load_normalization_replacements(rule: dict[str, Any]) -> list[dict[str, str]]:
        replace_rules = rule.get("replace_in_mapping", [])
        if not isinstance(replace_rules, list):
            raise ValueError("replace_in_mapping must be a list")
        return [EOPFMappingFactory._load_normalization_replacement(replace) for replace in replace_rules]

    @staticmethod
    def _load_normalization_replacement(replace: dict[str, Any]) -> dict[str, str]:
        src = replace.get("from")
        dst = replace.get("to")
        if not isinstance(src, str) or not isinstance(dst, str):
            raise ValueError("Each replace_in_mapping entry must define string values for from and to")
        return {"from": src, "to": dst}

    @staticmethod
    def _should_apply_normalization(product_path: str | AnyPath, condition: dict[str, str]) -> bool:
        return pattern_missing_in_matching_files(
            product_path,
            condition["file_search"],
            condition["text_pattern"],
        )

    def _apply_normalization_replacements(
        self,
        mapping_content: MappingContentType,
        condition: dict[str, str],
        replace_rules: list[dict[str, str]],
    ) -> MappingContentType:
        for replace in replace_rules:
            src = replace["from"]
            dst = replace["to"]
            text_pattern = condition["text_pattern"]
            file_search = condition["file_search"]
            mapping_content = replace_text_in_json(mapping_content, src, dst)
            logger.debug(
                f"Normalization applied: replacing '{src}' with '{dst}' "
                f"because pattern {text_pattern!r} was not found in files "
                f"matching {file_search!r}",
            )
        return mapping_content

    def _get_mapping_product_path(
        self,
        mapping_version: str | None,
        normalized_product_path: AnyPath | None,
        processing_version: str | None,
    ) -> dict[str, Any]:
        """
        Resolve a mapping when only the product path is available.

        Parameters
        ----------
        mapping_version : str | None
            Specific mapping version to select, or ``None`` for the latest.
        normalized_product_path : AnyPath | None
            Product path used to identify compatible mappings.
        processing_version : str | None
            Specific processing_version to select, or ``None`` for the latest.

        Returns
        -------
        MappingContentType
            Loaded mapping content matching the requested criteria.
        """
        if normalized_product_path is None:
            raise MissingArgumentError(
                "product_path must be provided.",
            )

        compatible_candidates = self._filter_compatible_candidates(
            self._load_all_candidates(),
            normalized_product_path,
        )
        if not compatible_candidates:
            raise MappingMissingError(
                self._format_product_path_missing_error(normalized_product_path),
            )

        selected_processing_version = self._resolve_selected_processing_version(
            compatible_candidates,
            processing_version,
        )
        compatible_candidates = self._filter_candidates_by_processing_version(
            compatible_candidates,
            selected_processing_version,
        )

        if not compatible_candidates:
            raise MappingMissingError(
                self._format_product_path_missing_error(
                    normalized_product_path,
                    processing_version=selected_processing_version,
                ),
            )

        selected_mapping, mapping_content = self._select_mapping_candidate(
            compatible_candidates,
            mapping_version,
        )
        if selected_mapping is None or mapping_content is None:
            raise MappingMissingError(
                self._format_product_path_missing_error(
                    normalized_product_path,
                    processing_version=selected_processing_version,
                    mapping_version=mapping_version,
                ),
            )

        logger.debug(
            f"Found {selected_mapping.path} for product {normalized_product_path}"
            f" with processing_version={selected_mapping.processing_version}"
            f" and mapping_version={selected_mapping.mapping_version}",
        )

        normalized_mapping_content = self._apply_normalization_rules(mapping_content, normalized_product_path)
        return normalized_mapping_content

    def _guess_compatible(
        self,
        mapping_content: MappingContentType,
        product_path: str | AnyPath,
        **kwargs: Any,
    ) -> bool:
        """
        Determine if a product given at product_path matches the current map contents given as mapping_content

        Parameters
        ----------
        mapping_content: MappingContentType
            the contents of the mapping
        product_path : str | AnyPath
            path to the product
        kwargs: Any
            kwargs relative to AnyPath

        Returns
        ----------
        bool
        """
        used_path: AnyPath = AnyPath.cast(product_path, kwargs=kwargs)
        if FILENAME_RECO in mapping_content[MAPPING_RECOGNITION_SECTION]:
            filename_pattern = mapping_content[MAPPING_RECOGNITION_SECTION][FILENAME_RECO]
            return re.match(filename_pattern, used_path.basename) is not None
        if FUNCTION_RECO in mapping_content[MAPPING_RECOGNITION_SECTION]:
            function_uid = mapping_content[MAPPING_RECOGNITION_SECTION][FUNCTION_RECO]
            recognition_cls = self._product_recognition_factory.get_recognition_function(function_uid)
            return recognition_cls().guess_compatible(used_path, **mapping_content.get(PARAM_RECO, {}))

        return False

    def _get_mapping_explicit_product_type(
        self,
        mapping_version: str | None,
        normalized_product_path: AnyPath | None,
        product_type: str,
        processing_version: str | None,
    ) -> MappingContentType:
        """
        Resolve a mapping when the product type is already known.

        Parameters
        ----------
        mapping_version : str | None
            Specific mapping version to select, or ``None`` for the latest.
        normalized_product_path : AnyPath | None
            Optional product path used to filter by compatibility.
        product_type : str
            Product type to match.
        processing_version : str | None
            Specific processing_version to select, or ``None`` for the latest.

        Returns
        -------
        MappingContentType
            Loaded mapping content matching the requested criteria.
        """
        candidates = self._load_candidates_for_product_type(product_type)
        if not candidates:
            raise MappingMissingError(f"No mapping found for product_type={product_type}")

        compatible_candidates = self._filter_compatible_candidates(
            candidates,
            normalized_product_path,
        )
        if not compatible_candidates:
            raise MappingMissingError(
                self._format_mapping_missing_error(
                    product_type=product_type,
                    normalized_product_path=normalized_product_path,
                ),
            )

        selected_processing_version = self._resolve_selected_processing_version(
            compatible_candidates,
            processing_version,
        )
        compatible_candidates = self._filter_candidates_by_processing_version(
            compatible_candidates,
            selected_processing_version,
        )

        if not compatible_candidates:
            raise MappingMissingError(
                self._format_mapping_missing_error(
                    product_type=product_type,
                    processing_version=selected_processing_version,
                    normalized_product_path=normalized_product_path,
                ),
            )

        selected_mapping, mapping_content = self._select_mapping_candidate(
            compatible_candidates,
            mapping_version,
        )

        if selected_mapping is None or mapping_content is None:
            raise MappingMissingError(
                self._format_mapping_missing_error(
                    product_type=product_type,
                    processing_version=selected_processing_version,
                    mapping_version=mapping_version,
                    normalized_product_path=normalized_product_path,
                ),
            )

        logger.debug(
            f"Found {selected_mapping.path} for product {normalized_product_path}"
            f" with processing_version={selected_mapping.processing_version}"
            f" and mapping_version={selected_mapping.mapping_version}",
        )

        if normalized_product_path is not None:
            mapping_content = self._apply_normalization_rules(
                mapping_content,
                normalized_product_path,
            )
        return mapping_content

    def _load_candidates_for_product_type(
        self,
        product_type: str,
    ) -> list[tuple[MapDescription, MappingContentType]]:
        """Load all mapping candidates matching a product type."""
        return [
            (mapping_description, self._load_mapping_content(mapping_description.path))
            for mapping_description in self._mapping_set
            if mapping_description.product_type == product_type
        ]

    def _load_all_candidates(self) -> list[tuple[MapDescription, MappingContentType]]:
        """Load all registered mapping candidates."""
        return [
            (mapping_description, self._load_mapping_content(mapping_description.path))
            for mapping_description in self._mapping_set
        ]

    def _filter_compatible_candidates(
        self,
        candidates: list[tuple[MapDescription, MappingContentType]],
        normalized_product_path: AnyPath | None,
    ) -> list[tuple[MapDescription, MappingContentType]]:
        """Filter candidates by product compatibility when a product path is provided."""
        if normalized_product_path is None:
            return candidates
        filtered_candidates = []
        for mapping_description, mapping_content in candidates:
            if self._guess_compatible(mapping_content, normalized_product_path):
                filtered_candidates.append((mapping_description, mapping_content))
        return filtered_candidates

    @staticmethod
    def _resolve_selected_processing_version(
        candidates: list[tuple[MapDescription, MappingContentType]],
        processing_version: str | None,
    ) -> str:
        """Return the requested produc
        version or the latest available one."""
        if processing_version is not None:
            return processing_version

        return max(
            {mapping_description.processing_version for mapping_description, _ in candidates},
            key=semver_key,
        )

    @staticmethod
    def _filter_candidates_by_processing_version(
        candidates: list[tuple[MapDescription, MappingContentType]],
        processing_version: str,
    ) -> list[tuple[MapDescription, MappingContentType]]:
        """Keep only candidates matching the selected product version."""
        return [
            (mapping_description, mapping_content)
            for mapping_description, mapping_content in candidates
            if mapping_description.processing_version == processing_version
        ]

    @staticmethod
    def _select_mapping_candidate(
        candidates: list[tuple[MapDescription, MappingContentType]],
        mapping_version: str | None,
    ) -> tuple[MapDescription | None, MappingContentType | None]:
        """Select a mapping candidate by explicit or latest mapping version."""
        if mapping_version is not None:
            matching_candidates = [
                (mapping_description, mapping_content)
                for mapping_description, mapping_content in candidates
                if mapping_description.mapping_version == mapping_version
            ]
            if not matching_candidates:
                return None, None
            return matching_candidates[0]

        return _select_latest_by_version(
            candidates,
            lambda item: item[0].mapping_version,
        )

    @staticmethod
    def _format_mapping_missing_error(
        product_type: str,
        processing_version: str | None = None,
        mapping_version: str | None = None,
        normalized_product_path: AnyPath | None = None,
    ) -> str:
        """Build a consistent missing-mapping error message."""
        qualifier = "compatible mapping" if normalized_product_path is not None else "mapping"
        message = f"No {qualifier} found for product_type={product_type}"

        if processing_version is not None:
            message += f", processing_version={processing_version}"

        if mapping_version is not None:
            message += f", mapping_version={mapping_version}"

        if normalized_product_path is not None:
            if processing_version is None and mapping_version is None:
                message += f" and product={normalized_product_path}"
            else:
                message += f" and product='{normalized_product_path}'."
                return message

        return message

    @staticmethod
    def _format_product_path_missing_error(
        normalized_product_path: AnyPath,
        processing_version: str | None = None,
        mapping_version: str | None = None,
    ) -> str:
        """Build a missing-mapping error message for product-path lookup."""
        if processing_version is None and mapping_version is None:
            return f"No compatible mapping found for product '{normalized_product_path}'."

        message = (
            f"No compatible mapping found for product '{normalized_product_path}' "
            f"with processing_version={processing_version}"
        )
        if mapping_version is not None:
            message += f" and mapping_version={mapping_version}"
        return f"{message}."
