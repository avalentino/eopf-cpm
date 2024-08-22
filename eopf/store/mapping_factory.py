import re
from abc import ABC, abstractmethod
from typing import Any, Optional

from eopf.common.constants import EOPF_CPM_PATH
from eopf.common.file_utils import AnyPath, load_json_file
from eopf.config.config import EOConfiguration
from eopf.exceptions.errors import MappingDefinitionError, MappingMissingError
from eopf.logging import EOLogging

FILENAME_RECO = "filename_pattern"
FUNCTION_RECO = "function_name"
MAPPING_RECOGNITION_SECTION = "recognition"
MAPPING_FILE_PATTERN = "*.json"


class EOPFAbstractMappingFactory(ABC):

    @abstractmethod
    def get_mapping(self, *args: Any, **kwargs: Any) -> Any:
        pass

    @abstractmethod
    def register_mapping(self, *args: Any, **kwargs: Any) -> Any:
        pass


class EOPFMappingFactory(EOPFAbstractMappingFactory):
    """"""

    def __init__(self, mapping_folder: Optional[AnyPath] = None) -> None:
        """"""
        self._logger = EOLogging().get_logger("eopf.mapping_factory")
        self.mapping_set: set[AnyPath] = set()
        if mapping_folder is None:
            eopf_cpm_path = AnyPath.cast(EOPF_CPM_PATH)
            default_mapping_path = EOConfiguration().mapping["folder"]
            mapping_folder = eopf_cpm_path / default_mapping_path

        self._register_folder(mapping_folder)

    def _register_folder(self, mapping_folder: AnyPath) -> None:
        """"""
        if not mapping_folder.isdir():
            raise FileNotFoundError(f"Given mapping folder does not exist: {str(mapping_folder)}")
        try:
            map_paths = mapping_folder.glob(MAPPING_FILE_PATTERN)
            if len(map_paths) == 0:
                raise (
                    f"No file inside the mapping_folder {str(mapping_folder)}",
                    f" match the required file pattern {MAPPING_FILE_PATTERN}",
                )

            for map_path in map_paths:
                self._register_file(map_path)
        except Exception as err:
            raise KeyError(f"{err}")

    def _register_file(self, map_path: AnyPath) -> None:
        """"""
        json_data = load_json_file(map_path)
        if MAPPING_RECOGNITION_SECTION not in json_data:
            raise MappingDefinitionError(f"Map at: {str(map_path)}; does not have the mandatory recognition section")
        file_name_pattern_present = FILENAME_RECO in json_data[MAPPING_RECOGNITION_SECTION]
        recognition_function_present = FUNCTION_RECO in json_data[MAPPING_RECOGNITION_SECTION]
        if not file_name_pattern_present and not recognition_function_present:
            raise MappingDefinitionError(
                f"Map at: {str(map_path)}; doest not have any product recognition method specified",
            )
        self.mapping_set.add(map_path)

    def get_mapping(self, product_path: str | AnyPath, **kwargs: Any) -> Optional[dict[str, Any]]:
        """"""
        product_path = AnyPath.cast(product_path, kwargs=kwargs)
        for json_mapping_path in self.mapping_set:
            json_mapping_data = load_json_file(json_mapping_path)
            if self.guess_can_read(json_mapping_data, product_path):
                self._logger.debug(f"Found {json_mapping_path} for product {product_path}")
                return json_mapping_data

        raise MappingMissingError(f"No mapping was found for product: {product_path}")

    @staticmethod
    def guess_can_read(json_mapping_data: dict[str, Any], product_path: str | AnyPath, **kwargs: Any) -> bool:
        """"""
        product_path = AnyPath.cast(product_path, kwargs=kwargs)
        try:
            if FILENAME_RECO in json_mapping_data[MAPPING_RECOGNITION_SECTION]:
                filename_pattern = json_mapping_data[MAPPING_RECOGNITION_SECTION][FILENAME_RECO]
                return re.match(filename_pattern, product_path.basename) is not None
            elif FUNCTION_RECO in json_mapping_data[MAPPING_RECOGNITION_SECTION]:
                # TBD Mathieu
                return False
            else:
                return False
        except Exception:
            return False

    def register_mapping(self, path: str | AnyPath, **kwargs: Any) -> None:
        """"""
        path = AnyPath.cast(path, kwargs=kwargs)
        if path.isdir():
            self._register_folder(path)
        else:
            # should be a file
            self._register_file(path)
