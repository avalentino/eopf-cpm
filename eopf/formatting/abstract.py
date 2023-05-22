from abc import ABC, abstractmethod
from typing import Any


class EOAbstractFormatter(ABC):
    """Abstract formatter representation"""

    @property
    @abstractmethod
    def name(self) -> str:
        """Set the name of the formatter, for registering it"""
        raise NotImplementedError()

    @abstractmethod
    def format(self, input: Any) -> Any:
        """Function that returns the formatted input"""
        raise NotImplementedError()

    def reverse_format(self, input: Any) -> Any:
        """Function that returns the reverse of the formatted input"""
        return input
<<<<<<< HEAD


class EOAbstractXMLFormatter(EOAbstractFormatter):
    """ "
    specialization for xml input formatter
    """

    @abstractmethod
    def format(self, input: List[lxml.etree._Element]) -> Any:
        """Function that returns the formatted input"""
        raise NotImplementedError()
=======
>>>>>>> c05bc9b3 (feat: BIG refactor)
