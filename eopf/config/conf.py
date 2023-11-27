import configparser
import enum
import json
import os
from functools import cache
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple, Union

import toml


class ConfigFileType(enum.Enum):
    TOML = ".toml"
    INI = ".ini"
    JSON = ".json"


def register_requested_parameter(
    param_name: str,
    param_default_value: Optional[Any] = None,
    param_is_optional: bool = False,
) -> None:
    """ "
    To be used as decorator to register requested parameters
    """
    EOPFConfiguration().register_requested_param(param_name, param_default_value, param_is_optional)


class EOPFConfiguration:
    """Store and manage current configurations folders

    Default settings and secrets:
        - Looking for eopf.toml in the default_directory ( ~/.eopf by default but can be modified)
        - Automaticcaly loaded if the list of available parameter is requested or if a parameter is requested,
            for example conf.logging_level

    Dict parameters are flattened :
     { logging : {level : "DEBUG" } will become conf.logging_level = "DEBUG"

    To reset all the configurations:
     conf.clear_loaded_configurations()

    To load an additional configuration file:
     conf.load("file.ini", ConfigType.INI)

    Secrets are stored in conf.secrets and loaded from the <default_dir>/secrets.json file


    """

    _instance: Optional["EOPFConfiguration"] = None
    _initialized: bool = False
    DEFAULT_CFG_DIR: Path = Path(__file__).parent / "default"

    def __init__(self) -> None:
        if not EOPFConfiguration._initialized:
            self._loader = {
                ConfigFileType.TOML: self._load_toml,
                ConfigFileType.INI: self._load_ini,
            }
            self._default_configuration_folder: Union[Path, str] = self.DEFAULT_CFG_DIR
            self.secrets_file = os.path.join(self._default_configuration_folder, "secrets.json")
            self._param_list_available: List[str] = []
            self._param_file_list: List[str] = []
            self._registered_params: List[Tuple[str, Any, bool]] = []
            self._param_list_requested_mandatory: List[str] = []
            self._param_list_requested_optional: List[str] = []
            self._default_configuration_initialized: bool = False
            self._load_default_configuration: bool = True
            EOPFConfiguration._initialized = True

    def __new__(cls, *args: List[Any], **kwargs: Dict[str, Any]) -> "EOPFConfiguration":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __getattr__(self, item: str) -> Any:
        from eopf.exceptions.errors import MissingConfigurationParameter

        if not self._default_configuration_initialized and self._load_default_configuration:
            self.load_default_configuration_file()
        try:
            return self.__getattribute__(item)
        except AttributeError:
            raise MissingConfigurationParameter(
                f"Missing configuration parameter {item} in files {self._param_file_list}, "
                f"availables : {self._param_list_available}",
            )

    def set_default_configuration_folder(self, conf_folder: Union[Path, str]) -> None:
        """
        Configuration folder to find defaults configuration files
        """
        self._default_configuration_folder = conf_folder
        self.secrets_file = os.path.join(self._default_configuration_folder, "secrets.json")
        self._default_configuration_initialized = False

    @property
    def default_configuration_folder(self) -> Union[Path, str]:
        return self._default_configuration_folder

    def disable_default_configuration(self) -> None:
        """
        Disable the loading of the default configuration, allows to use this conf class in other project than eopf
        Returns
        -------

        """
        self._load_default_configuration = False

    def enable_default_configuration(self) -> None:
        self._load_default_configuration = True

    def default_config_file(self) -> tuple[str, ConfigFileType]:
        """supported default configuration file"""
        return os.path.join(self._default_configuration_folder, "eopf.toml"), ConfigFileType.TOML

    @property
    def secrets(self) -> Dict[Any, Any]:
        """load the secrets json file"""
        from eopf.exceptions.errors import EOQCConfigFactoryNoDefaultConfiguration

        try:
            fid = open(self.secrets_file, "r")
            secrets = json.load(fid)
            fid.close()
        except Exception as e:
            raise EOQCConfigFactoryNoDefaultConfiguration(f"Error loading configuration file {self.secrets_file} : {e}")

        return secrets

    @property
    def param_list_available(self) -> list[str]:
        """
        Get the list of available parameters loaded in conf
        Returns
        -------

        """
        if not self._default_configuration_initialized and self._load_default_configuration:
            self.load_default_configuration_file()
        return self._param_list_available

    @property
    def param_list_requested_mandatory(self) -> list[str]:
        return self._param_list_requested_mandatory

    @property
    def param_list_requested_optional(self) -> list[str]:
        return self._param_list_requested_optional

    def load_default_configuration_file(self) -> None:
        """Parse and load the default ``eopf.toml`` configuration file.

        Parameters
        ----------
        """
        from eopf.exceptions.errors import EOQCConfigFactoryNoDefaultConfiguration

        filename, kind = self.default_config_file()
        try:
            self._loader[kind](filename)
            self._param_file_list.append(filename)
        except Exception as e:
            raise EOQCConfigFactoryNoDefaultConfiguration(f"Error loading configuration file {filename} : {e}")
        self._default_configuration_initialized = True

        self._load_environ()

    def load(self, config_file: str, config_type: Optional[ConfigFileType] = None) -> None:
        """Parse and load the given configuration file.
        will load the default conf first if requested

        Parameters
        ----------
        config_file: str
            path to config file that store settings
        config_type: ConfigFileType, optional
            type of the config file given if not provided will use extension
        """
        from eopf.exceptions.errors import EOQCConfigFactoryNoDefaultConfiguration

        if not self._default_configuration_initialized and self._load_default_configuration:
            self.load_default_configuration_file()
        try:
            if config_type is not None:
                self._loader[config_type](config_file)
            else:
                extension = os.path.splitext(config_file)[1]
                found: bool = False
                for config_type in ConfigFileType:
                    if config_type.value == extension:
                        self._loader[config_type](config_file)
                        found = True
                if not found:
                    raise EOQCConfigFactoryNoDefaultConfiguration(f"No loader found for {config_file}")
            self._param_file_list.append(config_file)
        except Exception as e:
            raise EOQCConfigFactoryNoDefaultConfiguration(f"Error loading configuration file {config_file} : {e}")
        # Env always prevails
        self._load_environ()

    def register_requested_param(
        self,
        param_name: str,
        param_default_value: Optional[Any] = None,
        param_is_optional: bool = False,
    ) -> None:
        if (param_name, param_default_value, param_is_optional) not in self._registered_params:
            self._registered_params.append((param_name, param_default_value, param_is_optional))
        if param_default_value is None:
            if param_is_optional:
                self._param_list_requested_optional.append(param_name)
            else:
                self._param_list_requested_mandatory.append(param_name)
        else:
            self._param_list_requested_optional.append(param_name)
            setattr(self, param_name.replace("-", "_").replace(".", "_"), param_default_value)
            self._param_list_available.append(param_name.replace("-", "_"))

    def has_value(self, param_name: str) -> bool:
        return param_name in self._param_list_available

    def get_or_none(self, param_name: str) -> Optional[Any]:
        from eopf.exceptions.errors import MissingConfigurationParameter

        try:
            return self.__getattr__(param_name)
        except MissingConfigurationParameter:
            return None

    def get_or_throw(self, param_name: str) -> Optional[Any]:
        return self.__getattr__(param_name)

    def validate_mandatory_params(self) -> None:
        from eopf.exceptions.errors import MissingConfigurationParameter

        for param in self._param_list_requested_mandatory:
            if param not in self._param_list_available:
                raise MissingConfigurationParameter(
                    f"Missing parameter {param} in configuration files {self._param_file_list}",
                )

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
        self._param_list_available = []
        self._param_file_list = []
        self._param_list_requested_mandatory = []
        self._param_list_requested_optional = []
        self._default_configuration_initialized = False
        for param_name, param_default_value, param_is_optional in self._registered_params:
            self.register_requested_param(param_name, param_default_value, param_is_optional)

    def export_list_of_requested(self, filename: str) -> None:
        """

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

    def _load_dict(self, entry_dict: Mapping[str, Any], prefix: str = "") -> None:
        for config_value in entry_dict:
            if isinstance(entry_dict[config_value], dict):
                self._load_dict(entry_dict[config_value], prefix + config_value + "_")
            else:
                setattr(self, prefix + config_value.replace("-", "_").replace(".", "_"), entry_dict[config_value])
                self._param_list_available.append(prefix + config_value.replace("-", "_").replace(".", "_"))

    def _load_environ(self) -> None:
        self._load_dict(
            dict(
                (env_var[5:].lower().replace("_", "-"), value)
                for env_var, value in os.environ.items()
                if env_var.startswith("EOPF_")
            ),
        )

    def _load_ini(self, filename: str) -> None:
        base_config_data = configparser.ConfigParser()
        base_config_data.read(filenames=[filename])
        self._load_dict({s: dict(base_config_data.items(s)) for s in base_config_data.sections()})

    def _load_toml(self, filename: str) -> None:
        with open(filename) as f:
            base_config_data = toml.load(f)
        self._load_dict(base_config_data)


@cache
def conf_loader(config_file: Optional[str] = None, config_type: Optional[ConfigFileType] = None) -> EOPFConfiguration:
    """Cached configuration loader

    Parameters
    ----------
    config_file: str, optional
        path to ``.ini`` file that store settings
    config_type: ConfigFileType, optional
       type of the config file given if not provided will use extension
    """
    conf = EOPFConfiguration()
    if config_file is not None:
        conf.load(config_file, config_type)
    return conf
