import re
from abc import ABC, abstractmethod
from typing import Any, Optional, TypeAlias, Union

from eopf.common.constants import EOPF_CPM_PATH
from eopf.common import file_utils
from eopf.common.file_utils import AnyPath, load_json_file

from eopf.config.config import EOConfiguration
from eopf.exceptions.errors import (
    MappingDefinitionError,
    MappingMissingError,
    MappingRegistrationError,
    MappingRecognitionMissingError,
    MissingArgumentError
)
from eopf.logging import EOLogging
from eopf.store.product_recognition_factory import EOPFProductRecognitionFactory

FILENAME_RECO = "filename_pattern"
FUNCTION_RECO = "function_uid"
MAPPING_RECOGNITION_SECTION = "recognition"
MAPPING_FILE_PATTERN = "*.json"
MappingContentType: TypeAlias = dict[str, Any]

EOConfiguration().register_requested_parameter("mapping__folder", default_value="store/mapping/")


class EOPFAbstractMappingFactory(ABC):

    @abstractmethod
    def get_mapping(self, *args: Any, **kwargs: Any) -> Any:
        pass

    @abstractmethod
    def register_mapping(self, *args: Any, **kwargs: Any) -> Any:
        pass


class EOPFMappingFactory(EOPFAbstractMappingFactory):
    """
    Class allowing the matching of legacy products with mappings
    """

    def __init__(self, mapping_path: Optional[Union[AnyPath, str]] = "default", **kwargs: Any) -> None:
        """
        Initialisation of mapping set from a folder

        Parameters
        ----------
        mapping_path : Optional[Union[AnyPath, str]]
            path to the mapping folder/file
        kwargs: Any
            kwargs related to AnyPath

        """
        self._logger = EOLogging().get_logger("eopf.mapping_factory")
        self.mapping_set: set[AnyPath] = set()
        if mapping_path == "default":
            # use the default mappings
            eopf_cpm_path = AnyPath.cast(EOPF_CPM_PATH)
            default_mapping_path = EOConfiguration().get("mapping__folder")
            dir_path = eopf_cpm_path / default_mapping_path
            self.register_mapping(dir_path)
        elif mapping_path is not None:
            # use mappings under a dir provided by user
            path = AnyPath.cast(mapping_path, kwargs=kwargs)
            self.register_mapping(path)
        else:
            # allow the user to have an empty mapping_set
            pass

    def _register_dir(self, mapping_dir: AnyPath) -> None:
        """
        Register all mappings from a directory given by mapping_dir parameter

        Parameters
        ----------
        mapping_dir : AnyPath
            path to the mapping folder

        Raises
        ----------
        FileNotFoundError
        MappingMissingError
        MappingRegistrationError
        """
        if not mapping_dir.isdir():
            raise FileNotFoundError(f"Given mapping_dir is not a directory: {str(mapping_dir)}")
        try:
            map_paths = mapping_dir.glob(MAPPING_FILE_PATTERN)
            if len(map_paths) == 0:
                raise MappingRegistrationError(
                    f"No file inside the mapping_dir {str(mapping_dir)}",
                    f" match the required mapping pattern: {MAPPING_FILE_PATTERN}",
                )

            for map_path in map_paths:
                self._register_file(map_path)
        except Exception as err:
            raise MappingRegistrationError(f"{err}")

    def _register_file(self, map_path: AnyPath) -> None:
        """
        Register a mapping given at location given by map_path

        Parameters
        ----------
        map_path : AnyPath
            path to the mapping

        Raises
        ----------
        FileNotFoundError
        MappingRegistrationError
        MappingDefinitionError
        """
        if not map_path.isfile():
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
            self.mapping_set.add(map_path)
        except Exception as err:
            raise MappingRegistrationError(f"Can not register map at {str(map_path)} due to: {err}")

    def get_mapping(self, product_path: str | AnyPath, **kwargs: Any) -> Optional[MappingContentType]:
        """
        Get the mapping contents assoaciated with a product at product_path

        Parameters
        ----------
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
        product_path = AnyPath.cast(product_path, kwargs=kwargs)
        for json_mapping_path in self.mapping_set:
            mapping_content = load_json_file(json_mapping_path)
            if self.guess_can_read(mapping_content, product_path, json_mapping_path):
                self._logger.debug(f"Found {json_mapping_path} for product {product_path}")
                return mapping_content

        raise MappingMissingError(f"No mapping was found for product: {product_path}")

    @staticmethod
    def guess_can_read(mapping_content: MappingContentType, product_path: str | AnyPath, json_mapping_path, **kwargs: Any) -> bool:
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
            logger = EOLogging().get_logger("eopf.mapping_factory") ###
            if FILENAME_RECO in mapping_content[MAPPING_RECOGNITION_SECTION]:
                logger.info(f"Current mapping: {json_mapping_path.path.split('/')[-1]} -> use regexp") ###
                filename_pattern = mapping_content[MAPPING_RECOGNITION_SECTION][FILENAME_RECO]
                return re.match(filename_pattern, product_path.basename) is not None
            elif FUNCTION_RECO in mapping_content[MAPPING_RECOGNITION_SECTION]:
                logger.info(f"Current mapping: {json_mapping_path.path.split('/')[-1]} -> use recognition function !!!!!")
                # Initialize product recognition factory
                function_uid = mapping_content[MAPPING_RECOGNITION_SECTION][FUNCTION_RECO]
                my_pr_factory = EOPFProductRecognitionFactory()
                return my_pr_factory.get_recognition_function(function_uid)(product_path)
        
            else:
                return False
        except Exception:
            return False
        

    def register_mapping(self, path: str | AnyPath, **kwargs: Any) -> None:
        """
        Method to register new mappigs

        Parameters
        ----------
        path : str | AnyPath
            path to the mappings
        kwargs: Any
            kwargs relative to AnyPath
        """
        path = AnyPath.cast(path, kwargs=kwargs)
        if path.isdir():
            self._register_dir(path)
        else:
            # should be a file
            self._register_file(path)
