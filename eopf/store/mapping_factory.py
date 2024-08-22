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
FUNCTION_RECO = "function_name"
MAPPING_RECOGNITION_SECTION = "recognition"
MAPPING_FILE_PATTERN = "*.json"
MappingContentType: TypeAlias = dict[str, Any]

EOConfiguration().register_requested_parameter("mapping__folder", default_value="/store/mapping/")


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

    def __init__(self, mapping_dir: Optional[Union[AnyPath, str]] = None, **kwargs: Any) -> None:
        """
        Initialisation of mapping set from a folder

        Parameters
        ----------
        mapping_dir : Optional[Union[AnyPath, str]]
            path to the mapping folder
        kwargs: Any
            kwargs related to AnyPath

        """
        self._logger = EOLogging().get_logger("eopf.mapping_factory")
        self.mapping_set: set[AnyPath] = set()
        if mapping_dir is None:
            eopf_cpm_path = AnyPath.cast(EOPF_CPM_PATH)
            default_mapping_path = EOConfiguration().get("mapping__folder")
            dir_path = eopf_cpm_path / default_mapping_path
        else:
            dir_path = AnyPath.cast(mapping_dir, kwargs=kwargs)

        self._register_dir(dir_path)

    def _register_dir(self, mapping_dir: AnyPath) -> None:
        """
        Register all mappings from a directory given by mapping_dir parameter

        Parameters
        ----------
        mapping_dir : AnyPath
            path to the mapping folder

        Raises
        ----------
        MappingMissingError
        MappingRegistrationError
        """
        if not mapping_dir.isdir():
            raise FileNotFoundError(f"Given mapping folder does not exist: {str(mapping_dir)}")
        try:
            map_paths = mapping_dir.glob(MAPPING_FILE_PATTERN)
            if len(map_paths) == 0:
                raise MappingMissingError(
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
        MappingRegistrationError
        MappingDefinitionError
        """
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
            if self.guess_can_read(mapping_content, product_path):
                self._logger.debug(f"Found {json_mapping_path} for product {product_path}")
                return mapping_content

        raise MappingMissingError(f"No mapping was found for product: {product_path}")

    @staticmethod
    def guess_can_read(mapping_content: MappingContentType, product_path: str | AnyPath, **kwargs: Any) -> bool:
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
            elif FUNCTION_RECO in mapping_content[MAPPING_RECOGNITION_SECTION]:
                # TBD Mathieu
                return False
            else:
                return False
        except Exception:
            return False
        
        """
        pattern = json_mapping_data.get("recognition", {}).get(recogniton_key)
        function_uid = json_mapping_data.get("recognition", {}).get("function_uid")
        
        if pattern:
            return re.match(pattern, recognised) is not None
        
        # If there is no "filename_pattern" or "product_type" in the recognition part of the mapping, 
        # check if there is a "function_uid" which will allow to get a function to do test if the current mapping 
        # matches with the input product 
        elif function_uid:
            logger = EOLogging().get_logger("eopf.mapping_factory")
            logger.info("LAUNCHING FUNCTION RECOGNITION...")
            # Initialize product recognition factory
            my_pr_factory = EOPFProductRecognitionFactory()
            return my_pr_factory.get_recognition_function(AnyPath(file_path), function_uid)
        
        else:
            raise MappingRecognitionMissingError(f"Recognition data are missing in the current mapping")
        
        # TODO
        ### Recognition pattern or function
        ### function -> pass path of the input product

        # Check if recognition pattern
        # check if recog pattern -> Call the factory, get name of function, call function, return boolean
        # Define recog function using regexp
        # Add documentation on this
        # Else error -> No recog way
        """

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
