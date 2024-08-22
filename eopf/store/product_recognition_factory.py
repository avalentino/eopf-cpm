from abc import ABC, abstractmethod
from typing import Any, Optional
from typing import Callable, Optional, Type
from eopf.exceptions import RecognitionFunctionNotDefinedError
from eopf.store.regexp_product_recognition import EOProductRecognition


class EOPFAbstractProductRecognitionFactory(ABC):

    @abstractmethod
    def get_recognition_function(self, *args: Any, **kwargs: Any) -> Any:
        pass

    @abstractmethod
    def register_recognition_function(self, *args: Any, **kwargs: Any) -> Any:
        pass


class EOPFProductRecognitionFactory(EOPFAbstractProductRecognitionFactory):
    function_uids: dict[str, Type[EOProductRecognition]] = dict()

    @classmethod
    def register_recognition_function(cls, *args: str) -> Callable[[Type[EOProductRecognition]], Type[EOProductRecognition]]:
        def inner_register(wrapped: Type[EOProductRecognition]) -> Type[EOProductRecognition]:
            for mapping in args:
                cls.function_uids[mapping] = wrapped
            return wrapped

        return inner_register

    @classmethod
    def get_recognition_function(
        cls,
        file_path: str,
        function_uid: Optional[str] = None,
    ) -> Type[EOProductRecognition]:
        if function_uid is not None:
            if function_uid in cls.function_uids:
                return cls.function_uids[function_uid]
            raise RecognitionFunctionNotDefinedError(f"Recognition function with uid : {function_uid} is not registered in the RecognitionFactory")