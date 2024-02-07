"""

General exceptions

"""


class MissingArgumentError(Exception):
    """Raised when missing an argument on a function call"""


class EOConfigurationError(Exception):
    """Parent class of all configuration errors"""


class MissingConfigurationParameterError(Exception):
    """Raised when object configuration is not register_requested_parameter"""


class InvalidConfigurationError(Exception):
    """Raised when object configuration is not register_requested_parameter"""


class NetcdfIncompatibilityError(Exception):
    """Raised when a request is incompatible with the netcdf format/libs"""


class XmlParsingError(Exception):
    """Raised when xml have different structure has expected"""


class XmlXpathError(Exception):
    """Raised when an error occurs on an XPath query"""


class JSONParsingError(Exception):
    """Raised when json have a non valid structure"""


class FormattingError(Exception):
    """When a formatter raises exceptions"""


class FormattingDecoratorMissingUri(Exception):
    """When the decorated function does not contain an argument path, url or key"""


class XmlManifestNetCDFError(Exception):
    """When trying to compile the manifest from NetCDF data (s3)"""


class DaskProfilerError(Exception):
    """When the dask_profiler raises any error"""


class SingleThreadProfilerError(Exception):
    """When the single_thread_profiler raises any error"""


class EOPathError(Exception):
    """Raised by any eopath error handling"""


"""

EOProduct exceptions
"""


class EOProductError(Exception):
    """Parent class of product Exception"""


class EOGroupExistError(EOProductError):
    """Raised by `EOGroup` when you redefine an existing key"""


class EOGroupResolutionError(EOProductError):
    """Raised by EOGroup when an issue with resolution occurs"""


class EOGroupInvalidRequestError(EOProductError):
    """When a bad request have been done in eogroup"""


class EOVariableSubSetError(EOProductError):
    """Raised by EOVariable when an error occurs when doing subsetting"""


class EOVariableInvalidDimensionsError(EOProductError):
    """Raised when an invalid dimension is detected"""


class EOVariableAssignCoordsError(EOProductError):
    """Raised when an coords could not be assign to ane EOVar"""


class EOObjectMultipleParentError(EOProductError):
    """Raised by `EOObject` with already register_requested_parameter parent and
    manipulate them in context with an other one"""


class InvalidProductError(EOProductError):
    """Raised when trying to manipulate a product without valid requirements"""


class ProductNotLoaded(EOProductError):
    """Raised when compute is called on an EOProduct that was not loaded"""


class ProductAlreadyOpened(EOProductError):
    """Raised when opening an already opened product"""


"""
Store Exceptions
"""


class EOStoreException(Exception):
    """Parent exception for all store exceptions"""


class EOStoreInvalidRequestError(EOStoreException):
    """When a bad request have been done in an eo store"""


class EOStoreAlreadyOpenRequestError(EOStoreException):
    """When a bad request have been done in an eo store"""


class EOStoreInvalidPathError(EOStoreException):
    """When a bad path have been register_requested_parameter in an eo store"""


class EOStoreProductAlreadyExistsError(EOStoreException):
    """When a bad path have been register_requested_parameter in an eo store"""


class MappingAccessorNotFoundError(EOStoreException):
    """Raised when the corresponding accessor is not found"""


class MappingMissingError(EOStoreException):
    """Raised when no mapping have been found for a product type"""


class MappingConfigurationError(EOStoreException):
    """Raised when an error occurs while retrieving an accessor config from the mapping"""


class EOSafeStoreInvalidPathError(EOStoreException):
    """Raised when a requested path doesn't exists in the store"""


class EOCogStoreInvalidPathError(EOStoreException):
    """Raise when a invalid path to a group/variable is requested"""


class EOStoreFactoryNoRegisteredStoreError(EOStoreException):
    """Raised when no store can be provided"""


class StoreNotDefinedError(EOStoreException):
    """Raised when store is None in the given context"""


class StoreNotOpenError(EOStoreException):
    """Raised when access to a closed store"""


class StoreMissingAttr(EOStoreException):
    """Raised when a store does not have defined an attribute"""


"""

Accessors exceptions
"""


class AccessorError(Exception):
    """Parent exception on all accessor exceptions"""


class AccessorNotDefinedError(AccessorError):
    """Raised when accessor is None in the given context"""


class AccessorNotOpenError(AccessorError):
    """Raised when access to a closed accessor"""


class AccessorInvalidRequestError(AccessorError):
    """Raised when an invalid request is done on an accessor for example non existing path"""


class AccessorInvalidPathError(EOStoreException):
    """When a bad path have been register_requested_parameter in an eo accessor"""


class AccessorRetrieveError(AccessorError):
    """Raised when retrieving the data via the accessor is failing"""


class AccessorInvalidMode(AccessorError):
    """Raised when opening an accessor in an invalid mode"""


class AccessorInvalidMappingParameters(AccessorError):
    """Raised when parameters from mapping are invalid"""


"""
Logging Exceptions
"""


class LoggingError(Exception):
    """ " Parent exception for all logging exceptions"""


class LoggingConfigurationDirDoesNotExist(LoggingError):
    """When the preset or given logging directory does not exist"""


class LoggingConfigurationFileTypeNotSupported(LoggingError):
    """When the logging file name does not have a .conf or .yaml extension"""


class LoggingConfigurationNotRegistered(LoggingError):
    """When a given logging configuration name is not registered"""


class LoggingConfigurationFileIsNotValid(LoggingError):
    """When a given logging configuration file .conf/.yaml cannot be applied"""


class LoggingDictConfigurationInvalid(LoggingError):
    """Raised when the logging configuration given as dict is not valid"""


"""
QualityControl Exceptions

"""


class EOQCError(Exception):
    """Parent class of Quality control Exceptions"""


class EOQCConfigFactoryNoDefaultConfiguration(EOQCError):
    """When their is no default configuration for the given product type"""


class EOQCConfigFactoryAlreadyDefaultConfiguration(EOQCError):
    """When their is already a default configuration for the given product type"""


"""
Triggering Exceptions

"""


class TriggeringError(Exception):
    """Parent class of Triggering Exceptions"""


class TriggeringConfigurationError(TriggeringError):
    """When Trigger configuration file is miss prepare"""


class TriggeringInternalError(TriggeringError):
    """Raised when an internal error occurs in triggering"""


class TriggerInvalidWorkflow(TriggeringError):
    """Raised when an error occurs in the workflow"""


"""
Tracing Exceptions
"""


class TracingError(Exception):
    """Parent class of Triggering Exceptions"""


class ProgressConfigurationError(TracingError):
    """When Progress configuration was not register_requested_parameter"""


class ProgressStepProgress(TracingError):
    """When the sum of each progress step is not sum _max_progress"""


class MaskingError(TracingError):
    """When an error is issued during the masking of an EOVariable"""


class ScalingError(TracingError):
    """When an error is issued during the scaling of an EOVariable"""
