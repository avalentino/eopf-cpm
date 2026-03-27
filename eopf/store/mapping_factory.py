#
# Copyright (C) 2025 ESA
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

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional, TypeAlias, Union

from eopf.common.constants import EOPF_CPM_PATH
from eopf.common.file_utils import AnyPath, check_for_substring, load_json_file, replace_text_in_json
from eopf.config.config import EOConfiguration
from eopf.exceptions.errors import (
    MappingDefinitionError,
    MappingMissingError,
    MappingRegistrationError,
    MissingArgumentError,
)
from eopf.logging import EOLogging
from eopf.store.product_recognition import EOPFProductRecognitionFactory

FILENAME_RECO = "filename_pattern"
FUNCTION_RECO = "function_uid"
PRODUCT_TYPE_REGOCNITION = "product_type"
REPLACE_FOR_LEGACY_KEY = "replace_for_legacy"
VERSION_RECOGNITION = "processing_version"
MAPPING_RECOGNITION_SECTION = "recognition"
MAPPING_FILE_PATTERN = "*.json"
MappingContentType: TypeAlias = dict[str, Any]

EOConfiguration().register_requested_parameter(
    name="mapping__folder",
    default_value="store/mapping/",
    param_is_optional=False,
    description="path to the folder where mappings are stored",
)


@dataclass
class MapDescription:
    """Class to define the description of a mapping"""

    path: Path
    product_type: str
    processing_version: str

    def __hash__(self) -> int:
        return hash((self.product_type, self.processing_version, self.path))


class EOPFAbstractMappingFactory(ABC):
    """
    Abstract mapping factory
    """

    @abstractmethod
    def get_mapping(self, *args: Any, **kwargs: Any) -> Any:
        """
        Get a mapping
        Parameters
        ----------
        args
        kwargs

        Returns
        -------

        """

    @abstractmethod
    def register_mapping(self, *args: Any, **kwargs: Any) -> Any:
        """
        Register a mapping to the factory

        Parameters
        ----------
        args
        kwargs

        Returns
        -------

        """


class EOPFMappingFactory(EOPFAbstractMappingFactory):
    """
    Class allowing the matching of legacy products with mappings
    """

    # Initialize the product recognition factory
    my_pr_factory = EOPFProductRecognitionFactory()

    def __init__(self, mapping_path: Optional[Union[Path, str]] = "default") -> None:
        """
        Initialization of mapping set from a folder

        Parameters
        ----------
        mapping_path : Optional[Union[Path, str]]
            path to the mapping folder/file


        """
        self._logger = EOLogging().get_logger("eopf.mapping_factory")
        self.mapping_set: set[MapDescription] = set()
        if mapping_path == "default":
            # use the default mappings
            mapping_folder = EOConfiguration().get("mapping__folder")
            if mapping_folder is None:
                raise MappingMissingError("mapping_folder EOOConfiguration is  not set")
            config_mapping_folder = Path(str(mapping_folder))
            if not config_mapping_folder.is_absolute():
                # if the mapping_folder path is not absolute consider it as relative to EOPF-CPM
                path = Path(EOPF_CPM_PATH) / config_mapping_folder
            else:
                path = config_mapping_folder
        elif mapping_path is None:
            raise FileNotFoundError("The mapping folder can not be None")
        else:
            # use mappings under a dir provided by user
            path = Path(mapping_path)

        if not path.exists():
            raise FileNotFoundError(f"The mapping folder {str(path)} does not exist")
        self.register_mapping(path)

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
            raise FileNotFoundError(f"Given mapping_dir is not a directory: {str(mapping_dir)}")
        try:
            map_paths = list(mapping_dir.glob(MAPPING_FILE_PATTERN))
            if len(map_paths) == 0:
                raise MappingRegistrationError(
                    f"No file inside the mapping_dir {str(mapping_dir)} "
                    f"match the required mapping pattern: {MAPPING_FILE_PATTERN}",
                )

            for map_path in map_paths:
                self._register_file(map_path)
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
            raise FileNotFoundError(f"Given map_path is not a file: {str(map_path)}")
        try:
            json_data = load_json_file(map_path)
            if MAPPING_RECOGNITION_SECTION not in json_data:
                raise MappingDefinitionError(
                    f"Map at: {str(map_path)}; does not have the mandatory recognition section",
                )
            file_name_pattern_present = FILENAME_RECO in json_data[MAPPING_RECOGNITION_SECTION]
            recognition_function_present = FUNCTION_RECO in json_data[MAPPING_RECOGNITION_SECTION]
            if not file_name_pattern_present and not recognition_function_present:
                raise MappingDefinitionError(
                    f"Map at: {str(map_path)}; doest not have any product recognition method specified",
                )

            if PRODUCT_TYPE_REGOCNITION not in json_data[MAPPING_RECOGNITION_SECTION]:
                raise MappingDefinitionError(
                    f"Map at: {str(map_path)}; doest not have any product_type defined",
                )

            if VERSION_RECOGNITION not in json_data[MAPPING_RECOGNITION_SECTION]:
                raise MappingDefinitionError(
                    f"Map at: {str(map_path)}; does not have any processing_version defined",
                )

            map_description = MapDescription(
                path=map_path,
                product_type=json_data[MAPPING_RECOGNITION_SECTION][PRODUCT_TYPE_REGOCNITION],
                processing_version=json_data[MAPPING_RECOGNITION_SECTION][VERSION_RECOGNITION],
            )
            self.mapping_set.add(map_description)
        except Exception as err:
            raise MappingRegistrationError(f"Can not register map at {str(map_path)} due to: {err}") from err

    def _replace_for_legacy(self, mapping_content: MappingContentType, product_path: AnyPath) -> MappingContentType:
        """Ensure S01 mapping use the right tag for noise for different product version"""
        recognition = mapping_content["recognition"]
        if REPLACE_FOR_LEGACY_KEY not in recognition:
            return mapping_content
        replace_info = recognition[REPLACE_FOR_LEGACY_KEY]
        for info in replace_info:
            pattern = info.pop("pattern")
            for text, replacement in info.items():
                if not check_for_substring(product_path, pattern, text):
                    mapping_content = replace_text_in_json(mapping_content, text, replacement)
                    self._logger.warning(f"Replacing '{text}' with '{replacement}' for '{pattern}' in mapping.")
        return mapping_content

    def get_mapping(
        self,
        product_path: Optional[str | AnyPath] = None,
        product_type: Optional[str] = None,
        processing_version: Optional[str] = None,
        **kwargs: Any,
    ) -> Optional[MappingContentType]:
        """
        Get the mapping contents associated with a product at product_path

        Parameters
        ----------
        product_type
        processing_version
        product_path : str | AnyPath
            path to the product
        kwargs: Any
            kwargs relative to AnyPath

        Raises
        ----------
        MappingMissingError

        Returns
        ----------
        mapping contents Optional[MappingContentType]
        """
        if product_path is not None:
            product_path = AnyPath.cast(product_path, kwargs=kwargs)
        for mapping_description in self.mapping_set:
            if product_path is not None:
                mapping_content = load_json_file(mapping_description.path)
                if self.guess_can_read(mapping_content, product_path):
                    self._logger.debug(f"Found {mapping_description.path} for product {product_path}")
                    mapping_content = self._replace_for_legacy(mapping_content, product_path)
                    return mapping_content
            elif (product_type is not None) and (processing_version is not None):
                if (product_type == mapping_description.product_type) and (
                    processing_version == mapping_description.processing_version
                ):
                    mapping_content = load_json_file(mapping_description.path)
                    self._logger.debug(
                        f"Found {mapping_description.path} for product_type {product_type}"
                        f" with processing_version {processing_version}",
                    )
                    return mapping_content
            else:
                raise MissingArgumentError(
                    "One must provider the product_path or the product_type and processing_version",
                )

        raise MappingMissingError(f"No mapping was found for product: {product_path}")

    def guess_can_read(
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
        product_path = AnyPath.cast(product_path, kwargs=kwargs)
        try:
            if FILENAME_RECO in mapping_content[MAPPING_RECOGNITION_SECTION]:
                filename_pattern = mapping_content[MAPPING_RECOGNITION_SECTION][FILENAME_RECO]
                return re.match(filename_pattern, product_path.basename) is not None
            if FUNCTION_RECO in mapping_content[MAPPING_RECOGNITION_SECTION]:
                function_uid = mapping_content[MAPPING_RECOGNITION_SECTION][FUNCTION_RECO]
                recognition_cls = self.my_pr_factory.get_recognition_function(function_uid)
                return recognition_cls().guess_can_read(product_path)
            return False
        except Exception:
            return False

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
        path = Path(path)
        if path.is_dir():
            self._register_dir(path)
        else:
            # should be a file
            self._register_file(path)
