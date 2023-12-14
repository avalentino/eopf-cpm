class AlreadyClose(Warning):
    """When a store is already close"""


class AlreadyOpen(Warning):
    """When a store is already open"""


class StoreNotOpen(Warning):
    """When a store is not open"""


class NoLoggingConfigurationFile(Warning):
    """When the preset/given logging configuration file does not contain any .conf or yaml file"""


class NoMappingFile(Warning):
    """When the preset/given logging configuration file does not contain any .conf or yaml file"""


class DaskProfilerHtmlDisplayNotWorking(Warning):
    """When the report display of the dask_profiler is not working"""


class LoggingLevelIsNoneStandard(Warning):
    """When the given log level is set to a value which is none Python standard"""


class FormatterAlreadyRegistered(Warning):
    """When a formatter with the same name was already registered"""


class LoggingDictConfigurationIsNotValid(Warning):
    """When a provided dict configuration is not valid"""


class EOPFDeprecated(Warning):
    """When a previous functionality is no longer used"""


class MaskingWarning(Warning):
    """When an warning is issued during the masking of an EOVariable"""


class ScalingWarning(Warning):
    """When an warning is issued during the scaling of an EOVariable"""
