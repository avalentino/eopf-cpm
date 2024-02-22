import configparser
import enum
import json
import logging
import os
import warnings
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Set, Tuple

import toml

from eopf.exceptions.errors import (
    InvalidConfigurationError,
    MissingConfigurationParameterError,
)
from eopf.exceptions.warnings import IgnoredConfigurationParameter


class ConfigFileType(enum.Enum):
    """
    Hold the possible types for config files
    """

    TOML = ".toml"
    INI = ".ini"
    JSON = ".json"


DEFAULT_CFG_DIR: Path = Path(__file__).parent / "default"
DEFAULT_CONFIG_FILE = os.path.join(DEFAULT_CFG_DIR, "eopf.toml")


class EOConfiguration:
    """Store and manage current configurations parameters

    Dict parameters coming from config files or dict are flattened and sublevel is separated with a __:
     { logging : {level : "DEBUG" } will become logging__level = "DEBUG"

    To register a parameter :
    EOConfiguration().register_requested_parameter("logging__level", default_value="DEBUG")

    To load a file:
    EOConfiguration().load_file("toto.toml")

    To load a file:
    EOConfiguration().load_file("toto.toml")

    To check if a parameter has a value:
    EOConfiguration().has_value("logging__level")

    To get the value of a parameter and throw is not register_requested_parameter:
    EOConfiguration().get("logging__level",throws=True)

    To reset all the configurations:
     conf.clear_loaded_configurations()

    To load_file an additional configuration file:
     conf.load_file("file.ini", ConfigType.INI)

    """

    _instance: Optional["EOConfiguration"] = None
    _initialized: bool = False

    _reserved_parameters: list[str] = ["CONFIGURATION_FOLDER"]

    def __init__(self) -> None:
        if not EOConfiguration._initialized:
            self._loader: dict[ConfigFileType, Callable[[str, str], None]] = {
                ConfigFileType.TOML: self._load_toml,
                ConfigFileType.INI: self._load_ini,
                ConfigFileType.JSON: self._load_json,
            }
            self._secrets_file_list: Set[str] = set()
            self._secrets: dict[str, dict[Any, Any]] = {}
            self._param_list_available: Set[str] = set()
            self._param_file_list: Set[str] = set()
            self._registered_params: List[Tuple[str, Any, bool]] = []
            self._param_list_requested_mandatory: Set[str] = set()
            self._param_list_requested_optional: Set[str] = set()
            # Flag to validate correct singleton creation
            EOConfiguration._initialized = True
            # Load the default installed
            if "EOPF_CONFIGURATION_FOLDER" in os.environ:
                try:
                    self.load_file(os.path.join(os.environ["EOPF_CONFIGURATION_FOLDER"], "eopf.toml"))
                except InvalidConfigurationError as e:
                    raise InvalidConfigurationError(
                        f"EOPF_CONFIGURATION_FOLDER env var provided has invalid eopf.toml file in it : {e}",
                    )
            else:
                self.load_file(DEFAULT_CONFIG_FILE)

    def __new__(cls, *args: List[Any], **kwargs: Dict[str, Any]) -> "EOConfiguration":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __getattr__(self, item: str) -> Any:
        try:
            # Refresh from environ if updated
            self._load_environ()
            return self.__getattribute__(item)
        except AttributeError:
            raise MissingConfigurationParameterError(
                f"Missing configuration parameter {item} in files {self._param_file_list}, "
                f"availables : {self._param_list_available}",
            )

    def __getitem__(self, item: str) -> Any:
        return self.__getattr__(item)

    def secrets(self, secret_name: Optional[str] = None) -> dict[str, Any]:
        """
        Return the secret dict for the secret name where keys are the first level groups:
        for example if you loaded a json file containing :
            {
            "common" : {
                            "key" : "key",
                            "secret" : "<SECRET>",
                            "endpoint_url" : "<URL>",
                            "region_name" : "<REGION>"
                        },
            "cpm-input" : {
                            "key" : "key",
                            "secret" : "<SECRET>",
                            "endpoint_url" : "<URL>",
                            "region_name" : "<REGION>"
                        }
            }

        If not found for the name will throw an exception


        """
        if secret_name:
            if secret_name not in self._secrets:
                raise MissingConfigurationParameterError(
                    f"Missing secret {secret_name} in secret files {self._secrets_file_list}",
                )
            return self._secrets[secret_name]
        else:
            return self._secrets

    @property
    def param_list_available(self) -> Set[str]:
        """
        Get the list of all available parameters loaded in conf either from a file or from the user

        Returns
        -------
        The list of available params

        """
        return self._param_list_available

    def mandatory_list(self, prefix: str = "") -> Set[str]:
        """
        Get the list of mandatory parameters registered
         Parameters
        ----------
        prefix: The prefix to search for. For example to get only the logging parameters do
                EOConfiguration().mandatory_list("logging")

        Returns
        -------
        The list of mandatory parameters for the suffix

        """
        return set([k for k in self._param_list_requested_mandatory if k.startswith(prefix)])

    def optional_list(self, prefix: str = "") -> Set[str]:
        """
        Get the list of optional parameters registered
        Parameters
        ----------
        prefix: The prefix to search for. For example to get only the logging parameters do
                EOConfiguration().mandatory_list("logging")

        Returns
        -------
        The list of mandatory parameters for the suffix
        """
        return set([k for k in self._param_list_requested_optional if k.startswith(prefix)])

    def load_secret_file(self, config: str) -> None:
        """
        Parse a secret JSON file and add these params to the SECRETS__ group or params

        """
        try:
            fid = open(config, "r")
            secrets = json.load(fid)
            fid.close()
            self._secrets.update(secrets)
        except Exception as e:
            raise InvalidConfigurationError(f"Error loading secret file {config} : {e}")

    def load_file(self, config: str, config_type: Optional[ConfigFileType] = None, prefix: str = "") -> None:
        """Parse and load_file the given configuration file

        Parameters
        ----------
        config: Union[str, Mapping[str, Any]]
            path to config file that store settings
        config_type: ConfigFileType, optional
            type of the config file given if not provided will use extension to define format
        prefix: prefix to register the file with, for example for logging params "logging__"

        Return
        ------
        None
        """

        try:
            logging.debug(f"Registering EOConfig file : {config}")
            if config_type is not None:
                self._loader[config_type](config, prefix)
            else:
                extension = os.path.splitext(config)[1]
                found: bool = False
                for config_type in ConfigFileType:
                    if config_type.value == extension:
                        self._loader[config_type](config, prefix)
                        found = True
                if not found:
                    raise InvalidConfigurationError(f"No loader found for {config}")
            self._param_file_list.add(config)
        except Exception as e:
            raise InvalidConfigurationError(f"Error loading configuration file {config} : {e}")
        # Env always prevails
        self._load_environ()

    def load_dict(self, entry_dict: Mapping[str, Any], prefix: str = "") -> None:
        """
        Load a dict into the config
        Parameters
        ----------
        entry_dict : A dict to load
        prefix: prefix to register the dict with, for example for logging params "logging__"

        Return
        ------
        None
        """
        for config_value in entry_dict:
            if isinstance(entry_dict[config_value], dict):
                self.load_dict(entry_dict[config_value], prefix + config_value + "__")
            else:
                canonical_name: str = prefix + config_value.replace("-", "_").replace(".", "__")
                if canonical_name.upper() in EOConfiguration._reserved_parameters:
                    warnings.warn(
                        f"{canonical_name} is a reserved name, behaviour is not guaranteed",
                        IgnoredConfigurationParameter,
                    )
                setattr(self, canonical_name, entry_dict[config_value])
                self._param_list_available.add(canonical_name)

    def register_requested_parameter(
        self,
        name: str,
        default_value: Optional[Any] = None,
        param_is_optional: bool = False,
    ) -> None:
        """

        Parameters
        ----------
        name
        default_value : default value to set if nobody provides this value
        param_is_optional : optional or not ?

        Returns
        -------
        Nothing
        """
        # Keep the track of user setting not to clean them at reset
        if (name, default_value, param_is_optional) not in self._registered_params:
            self._registered_params.append((name, default_value, param_is_optional))
        # No default values
        if default_value is None:
            if param_is_optional:
                self._param_list_requested_optional.add(name)
            else:
                self._param_list_requested_mandatory.add(name)
        else:
            # params with default value are always considered optional
            self._param_list_requested_optional.add(name)
            canonical_name = name.replace("-", "_").replace(".", "_")
            # Happens that there is already a provider of this one, so don't overload
            if not self.has_value(canonical_name):
                setattr(self, canonical_name, default_value)
                self._param_list_available.add(canonical_name)

    def has_value(self, param_name: str) -> bool:
        """
        Test if the param_name has a value register_requested_parameter
        Parameters
        ----------
        param_name: The name of the param in canonical form i.e with subgroup separated by __

        Returns
        -------
        True if either a file or a user has fill a value for this param

        """
        return param_name in self._param_list_available

    def get(self, param_name: str, throws: bool = False) -> Optional[Any]:
        """
        Get the value of a param.
        If throws==True and no value is available then will throw a MissingConfigurationParameter error
        If throws==False will simply return None

        Parameters
        ----------
        param_name: The name of the param in canonical form i.e with subgroup separated by __
        throws: flag to throw or not in case of unavailable value

        Returns
        -------
        the value of the parameter or None is throws==False and no value registered in conf

        """

        try:
            return self.__getattr__(param_name)
        except MissingConfigurationParameterError:
            if throws:
                raise
            else:
                return None

    def validate_mandatory_parameters(self, prefix: str = "", throws: bool = True) -> bool:
        """
        Validate that all the mandatory parameters with "prefix" have a value in the configuration
        If throws==True will throw a Error exception,
        If not will simply return False

        Parameters
        ----------
        prefix: prefix for parameters to validate
        throws: flag to throw or not in case of unavailable value

        Returns
        -------
        the boolean flag: True if all params are available, False if not

        """

        for param in self.mandatory_list(prefix):
            if param not in self._param_list_available:
                if throws:
                    raise MissingConfigurationParameterError(
                        f"Missing parameter {param} in configuration files {self._param_file_list}",
                    )
                else:
                    return False
        # No one to say the contrary
        return True

    @classmethod
    def reset(cls) -> None:
        """
        Will completely reset the configuration state, all declared parameters will be deleted and all
        Returns
        -------

        """
        cls._instance = None
        cls._initialized = False

    def clear_loaded_configurations(self) -> None:
        """
        Will clear_loaded_configurations all the configurations and states
        Basically only for testing purpose to reset state between tests

        Returns
        -------

        """
        self._param_list_available = set()
        self._param_file_list = set()
        self._param_list_requested_mandatory = set()
        self._param_list_requested_optional = set()
        for param_name, param_default_value, param_is_optional in self._registered_params:
            self.register_requested_parameter(param_name, param_default_value, param_is_optional)

    def export_list_of_requested(self, filename: str) -> None:
        """
        Export the list of requested params to toml file
        Parameters
        ----------
        filename : filename to export to in toml

        Returns
        -------

        """
        out_dict = {}
        for var in self._param_list_requested_optional:
            out_dict[var] = "optional"
        for var in self._param_list_requested_mandatory:
            out_dict[var] = "mandatory"

        with open(filename, "w") as toml_file:
            toml.dump(out_dict, toml_file)

    def _load_environ(self) -> None:
        self.load_dict(
            dict(
                (env_var[5:].lower().replace("_", "-"), value)
                for env_var, value in os.environ.items()
                if env_var.startswith("EOPF_")
            ),
        )

    def _load_ini(self, filename: str, prefix: str = "") -> None:
        base_config_data = configparser.ConfigParser()
        base_config_data.read(filenames=[filename])
        self.load_dict({s: dict(base_config_data.items(s)) for s in base_config_data.sections()}, prefix)

    def _load_toml(self, filename: str, prefix: str = "") -> None:
        with open(filename) as f:
            base_config_data = toml.load(f)
        self.load_dict(base_config_data, prefix)

    def _load_json(self, filename: str, prefix: str = "") -> None:
        with open(filename) as f:
            base_config_data = json.load(f)
        self.load_dict(base_config_data, prefix)
