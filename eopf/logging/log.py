from json import load
from logging import CRITICAL, DEBUG, ERROR, INFO, NOTSET, WARNING, Logger, getLogger
from logging.config import dictConfig
from pathlib import Path
from typing import Any, Optional, Union

import yaml
from yaml import SafeLoader

from eopf.config.conf import conf_loader, register_requested_parameter

register_requested_parameter("logging_folder", None, False)
register_requested_parameter("logging_level", None, False)


class EOLogging(object):
    """A factory generating Python Logger based on given configuration"""

    DEFAULT_CFG_DIR = Path(__file__).parent / "conf"
    """Default directory containing configurations"""

    _instance: Optional["EOLogging"] = None
    _initialized: bool = False

    def __init__(self) -> None:
        """Initializes by registering logger configurations in the ``cfg_dir``

        Raises
        ----------
        LoggingConfigurationDirDoesNotExist
            When the preset or given logging directory does not exist
        """
        if not EOLogging._initialized:
            self.cfg_dir: Optional[Path] = None
            """path to the directory containing logger configurations"""
            self._cfgs: dict[str, Path] = {}
            """dictionary of logger configurations"""
            EOLogging._initialized = True

    def __new__(cls) -> "EOLogging":
        """Ensures there is only one object of EOLogFactory (singleton)"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def set_cfg_dir(self, url: Union[str, Path] = Path(__file__).parent / "conf") -> None:
        """Set the ``cfg_dir`` parameter, remove old configurations and add those in the new ``cfg_dir``

        Parameters
        ----------
        url: Union[str, Path]
            path to a directory containing logger configurations

        Raises
        ----------
        LoggingConfigurationDirDoesNotExist
            When the preset or given logging directory does not exist
        """
        from eopf.exceptions import LoggingConfigurationDirDoesNotExist

        if not isinstance(url, Path):
            self.cfg_dir = Path(url)
        else:
            self.cfg_dir = url
        if not self.cfg_dir.is_dir():
            raise LoggingConfigurationDirDoesNotExist("The logging configuration directory must exist")
        self.register_cfg_dir()

    def set_default_cfg_dir(self) -> None:
        """Set the default config dir according to the eopf configuration folder"""
        conf = conf_loader()
        if conf.has_value("logging_folder"):
            self.cfg_dir = Path(conf.logging_folder)
        else:
            self.cfg_dir = self.DEFAULT_CFG_DIR
        self.register_cfg_dir()

    def register_cfg(self, cfg_name: str, cfg_path: Union[Path, str]) -> None:
        """Register a logger configuration by name and path

        Parameters
        ----------
        cfg_name: str
            name of the logger configuration

        cfg_path: Union[Path, str]
            path of the logger configuration

        Raises
        ----------
        FileNotFoundError
            When a file is not found at given location
        LoggingConfigurationFileTypeNotSupported
            When the logging file name does not have a .json extension
        """
        from eopf.exceptions import (
            LoggingConfigurationFileTypeNotSupported,
            LoggingDictConfigurationInvalid,
        )

        # if the configuration does not exists register it
        if cfg_name not in self._cfgs:
            if not isinstance(cfg_path, Path):
                cfg_file_path = Path(cfg_path)
            else:
                cfg_file_path = cfg_path
            if not cfg_file_path.is_file():
                raise FileNotFoundError(f"File {cfg_file_path} can not be found")
            if cfg_file_path.suffix not in [".json", ".yaml"]:
                raise LoggingConfigurationFileTypeNotSupported("Unsuported configuration file type")
            if cfg_file_path.suffix == ".json":
                # load the json configuration
                try:
                    with open(cfg_file_path, "r") as f:
                        json_cfg = load(f)
                        EOLogging._dict_cfg(json_cfg)
                        self._cfgs[cfg_name] = cfg_file_path
                except Exception as e:
                    raise LoggingDictConfigurationInvalid(
                        f"Can not setup dict given logging configuration due to: {e} in file {cfg_file_path}",
                    )
            elif cfg_file_path.suffix == ".yaml":
                # load the json configuration
                try:
                    with open(cfg_file_path, "r") as f:
                        yaml_cfg = yaml.load(f, Loader=SafeLoader)
                        print(yaml_cfg)
                        EOLogging._dict_cfg(yaml_cfg)
                        self._cfgs[cfg_name] = cfg_file_path
                except Exception as e:
                    raise LoggingDictConfigurationInvalid(
                        f"Can not setup dict given logging configuration due to: {e} in file {cfg_file_path}",
                    )

    def register_cfg_dir(self) -> None:
        """Removes current logger configurations and registers new configurations from cfg_dir

        Raises
        ----------
        NoLoggingConfigurationFile
            When the preset/given logging configuration file does not contain .json files
        """
        from eopf.exceptions.warnings import NoLoggingConfigurationFile

        # remove current configurations
        self._cfgs = {}

        # register the configurations in the cfg_dir
        configuration_present = False
        if self.cfg_dir is not None:
            for cfg_path in self.cfg_dir.glob("*.json"):
                configuration_present = True
                self.register_cfg(cfg_path.stem, cfg_path)
            for cfg_path in self.cfg_dir.glob("*.yaml"):
                configuration_present = True
                self.register_cfg(cfg_path.stem, cfg_path)

        if not configuration_present:
            raise NoLoggingConfigurationFile(f"No logging configuration file .json/.yaml is present in {self.cfg_dir}")

    @staticmethod
    def _dict_cfg(cfg: dict[Any, Any]) -> None:
        """Setting a logger configuration by providing a config dict

        Parameters
        ----------
        cfg: dict
            dictionary containing the logger configuration

        Raises
        ----------
        LoggingDictConfigurationIsNotValid
            When the provided configuration is not valid

        """

        from eopf.exceptions.warnings import LoggingDictConfigurationIsNotValid

        try:
            dictConfig(cfg)
        except Exception as e:
            raise LoggingDictConfigurationIsNotValid(f"Invalid configuration, reason: {e}")

    def get_cfg_dir(self) -> Path:
        if self.cfg_dir is None:
            return Path()
        else:
            return self.cfg_dir

    def get_cfg_path(self, cfg_name: str) -> Path:
        """Retrieve a logger configuration path by its name

        Parameters
        ----------
        cfg_name: str
            name of the logger configuration

        Raises
        ----------
        LoggingConfigurationNotRegistered
            When a given logging configuration name is not registered
        """
        from eopf.exceptions import LoggingConfigurationNotRegistered

        if cfg_name not in self._cfgs:
            raise LoggingConfigurationNotRegistered(f"No log configuration {cfg_name} is registered")
        return self._cfgs[cfg_name]

    def get_logger(
        self,
        name: str = "eopf",
        level: Optional[int] = None,
    ) -> Logger:
        """Retrieve a logger by specifying the name of the configuration
        and set the logger's level
        Warning : this will set the level for all code having this logger

        Parameters
        ----------
        name: str
            name of the logger or actual configuration dictionary

        level: int
            logger level

        Raises
        ----------
        LoggingConfigurationFileIsNotValid
            When a given logging configuration file .conf/.yaml cannot be applied
        """
        from eopf.exceptions.warnings import LoggingLevelIsNoneStandard

        # if not init try to init with defaults
        if len(self._cfgs) == 0:
            self.set_default_cfg_dir()
        # if the requested logger is defined in the config file it will be returned else a new one will be created with
        # a default config
        logger = getLogger(name)
        # override the logging level from the cfg file
        if level and level != NOTSET:
            if level not in [DEBUG, INFO, WARNING, ERROR, CRITICAL]:
                raise LoggingLevelIsNoneStandard("The given log level is set to a value which is none Python standard")
            logger.setLevel(level=level)
        elif conf_loader().has_value("logging_level"):
            level_str: str = str(conf_loader().logging_level).upper()
            if level_str not in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]:
                raise LoggingLevelIsNoneStandard("The given log level is set to a value which is none Python standard")
            logger.setLevel(level_str)
        else:
            # if none of the above set the level to critical
            logger.setLevel(CRITICAL)

        return logger
