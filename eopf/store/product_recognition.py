#
# Copyright 2026 CS - SOPRA STERIA
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""
product_recognition.py

Recognition functions to establish matching mapping

"""

import re
from abc import ABC, abstractmethod
from typing import Any, Callable, Optional, Type

from lxml import etree

from eopf.common.file_utils import AnyPath
from eopf.common.xml_utils import xml_tag_text
from eopf.exceptions.errors import RecognitionFunctionNotDefinedError


class EOProductRecognition(ABC):
    @abstractmethod
    def guess_compatible(self, product_path: AnyPath, **kwargs: Any) -> bool:
        """
        Function that should contain the code for a mapping to recognize a given input product.
        """


class EOPFAbstractProductRecognitionFactory(ABC):
    """
    Product version recognition abstract factory
    """

    @classmethod
    @abstractmethod
    def get_recognition_function(cls, *args: Any, **kwargs: Any) -> Any:
        """

        Parameters
        ----------
        args
        kwargs

        Returns
        -------

        """

    @classmethod
    @abstractmethod
    def register_recognition_function(cls, *args: Any, **kwargs: Any) -> Any:
        """ """


class EOPFProductRecognitionFactory(EOPFAbstractProductRecognitionFactory):
    """
    Product recognition factory impl
    """

    function_uids: dict[str, Type[EOProductRecognition]] = {}

    @classmethod
    def register_recognition_function(
        cls,
        *args: Any,
        **kwargs: Any,
    ) -> Callable[[Type[EOProductRecognition]], Type[EOProductRecognition]]:
        def inner_register(wrapped: Type[EOProductRecognition]) -> Type[EOProductRecognition]:
            for mapping in args:
                cls.function_uids[mapping] = wrapped
            return wrapped

        return inner_register

    @classmethod
    def get_recognition_function(
        cls,
        function_uid: Optional[str] = None,
        **kwargs: Any,
    ) -> Type[EOProductRecognition]:
        if function_uid is not None:
            if function_uid in cls.function_uids:
                return cls.function_uids[function_uid]
        raise RecognitionFunctionNotDefinedError(
            f"Recognition function with uid : {function_uid} is not registered in the RecognitionFactory",
        )


@EOPFProductRecognitionFactory.register_recognition_function("regexp_recognition")
class EORegexpProductRecognition(EOProductRecognition):
    """
    Example of a class with a product recognition function
    """

    def __init__(self) -> None:
        pass

    def guess_compatible(self, product_path: AnyPath, **kwargs: Any) -> bool:
        """
        Example function that checks if the product name matches a filename pattern
        """
        filename_pattern = "S3._OL_1_ERR.*SEN3|S03OLCERR.*"
        product_name = product_path.fs_path.split("/")[-1]
        return re.match(filename_pattern, product_name) is not None


@EOPFProductRecognitionFactory.register_recognition_function("rec_S02MSIL1C_PSD15")
class EOS02MSIL1CPSD15Recognition(EOProductRecognition):
    """
    Product recognition function for S02MSIL1C PSD15
    """

    def __init__(self) -> None:
        pass

    def guess_compatible(self, product_path: AnyPath, **kwargs: Any) -> bool:
        """
        Recognize L2A as defined by PSD 15
        """
        # the recognition is done based on the namespaces in MTD_MSIL2A.xml
        mtd_msil1c_path = product_path / "MTD_MSIL1C.xml"
        if mtd_msil1c_path.exists():
            with mtd_msil1c_path.open() as xml_fobj:
                xml_str = xml_fobj.read()

            tree = etree.fromstring(xml_str)
            return "psd-15" in xml_tag_text(tree.tag)
        return False


@EOPFProductRecognitionFactory.register_recognition_function("rec_S02MSIL1C_PSD14")
class EOS02MSIL1CPSD14Recognition(EOProductRecognition):
    """
    Product recognition function for S02MSIL1C PSD14
    """

    def guess_compatible(self, product_path: AnyPath, **kwargs: Any) -> bool:
        """
        Recognize L2A as defined by PSD 14
        """
        # the recognition is done based on the namespaces in MTD_MSIL2A.xml
        mtd_msil1c_path = product_path / "MTD_MSIL1C.xml"
        if mtd_msil1c_path.exists():
            with mtd_msil1c_path.open() as xml_fobj:
                xml_str = xml_fobj.read()

            tree = etree.fromstring(xml_str)
            return "psd-14" in xml_tag_text(tree.tag)
        return False


@EOPFProductRecognitionFactory.register_recognition_function("rec_S02MSIL2A_PSD14")
class EOS02MSIL2APSD14Recognition(EOProductRecognition):
    """
    Example of a class with a product recognition function
    """

    def guess_compatible(self, product_path: AnyPath, **kwargs: Any) -> bool:
        """
        Recognize L2A as defined by PSD 14
        """
        # the recognition is done based on the namespaces in MTD_MSIL2A.xml
        mtd_msil2a_path = product_path / "MTD_MSIL2A.xml"
        if mtd_msil2a_path.exists():
            with mtd_msil2a_path.open() as xml_fobj:
                xml_str = xml_fobj.read()

            tree = etree.fromstring(xml_str)
            return "psd-14" in xml_tag_text(tree.tag)
        return False


@EOPFProductRecognitionFactory.register_recognition_function("rec_S02MSIL2A_PSD15")
class EOS02MSIL2APSD15Recognition(EOProductRecognition):
    """
    Example of a class with a product recognition function
    """

    def guess_compatible(self, product_path: AnyPath, **kwargs: Any) -> bool:
        """
        Recognize L2A as defined by PSD 15
        """
        # the recognition is done based on the namespaces in MTD_MSIL2A.xml
        mtd_msil2a_path = product_path / "MTD_MSIL2A.xml"
        if mtd_msil2a_path.exists():
            with mtd_msil2a_path.open() as xml_fobj:
                xml_str = xml_fobj.read()

            tree = etree.fromstring(xml_str)
            return "psd-15" in xml_tag_text(tree.tag)

        return False
