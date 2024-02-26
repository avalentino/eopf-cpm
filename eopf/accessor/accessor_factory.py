from typing import Any, Callable, Optional, Type

from eopf.accessor import EOAccessor
from eopf.exceptions import AccessorNotDefinedError
from eopf.logging.log import EOLogging


class EOAccessorFactory:
    item_formats: dict[str, Type[EOAccessor]] = dict()
    accessor_types: set[Type[EOAccessor]] = set()

    @classmethod
    def register_accessor(cls, *args: str) -> Callable[[Type[EOAccessor]], Type[EOAccessor]]:
        def inner_register(wrapped: Type[EOAccessor]) -> Type[EOAccessor]:
            cls.accessor_types.add(wrapped)
            for mapping in args:
                cls.item_formats[mapping] = wrapped
            return wrapped

        return inner_register

    @classmethod
    def get_accessor(cls, file_path: str, item_format: Optional[str] = None, *args: Any, **kwargs: Any) -> EOAccessor:
        if item_format is not None:
            if item_format in cls.item_formats:
                return cls.item_formats[item_format](file_path, *args, **kwargs)
            raise AccessorNotDefinedError(f"No registered accessor with format : {item_format}")
        for accessor_type in cls.accessor_types:
            if accessor_type.guess_can_read(file_path):
                return accessor_type(file_path, *args, **kwargs)
        raise AccessorNotDefinedError(f"No registered accessor compatible with : {file_path}")

    @classmethod
    def list_accessors(cls) -> dict[str, str]:
        out_dict = {}
        logger = EOLogging().get_logger(name="eopf.accessor.factory")
        for mapping in cls.item_formats.keys():
            logger.info(f"{mapping}:{cls.item_formats[mapping]}")
            out_dict[f"{mapping}"] = f"{cls.item_formats[mapping]}"
        for accessor in cls.accessor_types:
            logger.info(f"{accessor}")
        return out_dict
