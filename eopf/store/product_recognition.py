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
from typing import Any, Callable, Dict, Optional, Tuple, Type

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


class EOS01IPFProductRecognition(EOProductRecognition):
    """
    Generic super class to recognize different S01S IPF versions
    """

    def __init__(self, mode: str, min_valid_version: float, max_valid_version: float) -> None:
        self.mode = mode
        self.min_valid_version = min_valid_version
        self.max_valid_version = max_valid_version

    def get_level_namespace(self, tree: Any) -> Optional[str]:
        root = tree.getroot()
        ns = root.nsmap
        try:
            info = tree.xpath(
                "informationPackageMap/xfdu:contentUnit[@unitType='SAFE Archive Information Package']",
                namespaces=ns,
            )[0]
        except IndexError:
            return None
        sar_ns = "s1sarl1"
        if "Level-2" in info.attrib["textInfo"]:
            sar_ns = "s1sarl2"
        if "Level-0" in info.attrib["textInfo"]:
            sar_ns = "s1sar"
        return sar_ns

    def get_namespaces(self, tree: Any) -> Dict[str, str]:
        root = tree.getroot()
        ns = root.nsmap
        return ns

    def get_mode_and_ipf_version(self, product_path: AnyPath) -> Tuple[Any, Any]:
        manifest_path = product_path / "manifest.safe"
        if manifest_path.exists():
            with manifest_path.open() as xml_fobj:
                tree = etree.parse(xml_fobj)
            sar_ns = self.get_level_namespace(tree)
            if sar_ns is None:
                return None, None
            ns = self.get_namespaces(tree)
            mode_tag = tree.xpath(
                "metadataSection/metadataObject[@ID='platform']/metadataWrap/"
                "xmlData/safe:platform/safe:instrument/safe:extension/"
                f"{sar_ns}:instrumentMode/{sar_ns}:mode",
                namespaces=ns,
            )[0]
            if mode_tag is not None:
                mode = mode_tag.text
            else:
                raise ValueError(f"No {sar_ns}:mode found in {manifest_path}")

            ipf_version_tag = tree.xpath(
                "metadataSection/metadataObject[@ID='processing']/metadataWrap/"
                "xmlData/safe:processing/safe:facility/safe:software",
                namespaces=ns,
            )[0]
            if ipf_version_tag is not None:
                ipf_version = ipf_version_tag.attrib["version"]
            else:
                raise ValueError(f"No safe:software found in {manifest_path}")

            return mode, ipf_version

        return None, None

    def check_mode(self, mode: str) -> bool:
        return mode == self.mode

    def check_ipf_version(self, ipf_version: str) -> bool:
        return self.min_valid_version <= float(ipf_version) < self.max_valid_version

    def guess_compatible(self, product_path: AnyPath, **kwargs: Any) -> bool:
        # the recognition is done based on the IPF processing version in manifest.safe
        if not product_path.basename.startswith("S1"):
            # no point in checking products that are not Sentinel-1
            return False
        if "OCN" not in product_path.basename:
            # only L2 products should be recognized
            return False
        mode, ipf_version = self.get_mode_and_ipf_version(product_path)
        if mode is None or ipf_version is None:
            return False
        else:
            return self.check_mode(mode) and self.check_ipf_version(ipf_version)


class EOS01IPF3ProductRecognition(EOS01IPFProductRecognition):
    """
    Recognize S01S from IPF < 4 (before October 2025)
    """

    def __init__(self, mode: str) -> None:
        super().__init__(mode, 3.00, 3.999)


class EOS01IPF4ProductRecognition(EOS01IPFProductRecognition):
    """
    Recognize S01S from IPF4 (from October 2025)
    """

    def __init__(self, mode: str) -> None:
        super().__init__(mode, 4.00, 4.999)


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
        def inner_register(
            wrapped: Type[EOProductRecognition],
        ) -> Type[EOProductRecognition]:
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


@EOPFProductRecognitionFactory.register_recognition_function("rec_S01SSMOCN_IPF4")
class EOS01SSMOCNIPF4Recognition(EOS01IPF4ProductRecognition):
    """
    Recognize S01SSMOCN from IPF4 (from October 2025)
    """

    def __init__(self) -> None:
        super().__init__("SM")


@EOPFProductRecognitionFactory.register_recognition_function("rec_S01SSMOCN_IPF3")
class EOS01SSMOCNIPF3Recognition(EOS01IPF3ProductRecognition):
    """
    Recognize S01SSMOCN from IPF < 4 (before October 2025)
    """

    def __init__(self) -> None:
        super().__init__("SM")


@EOPFProductRecognitionFactory.register_recognition_function("rec_S01SIWOCN_IPF4")
class EOS01SIWOCNIPF4Recognition(EOS01IPF4ProductRecognition):
    """
    Recognize S01SIWOCN from IPF4 (from October 2025)
    """

    def __init__(self) -> None:
        super().__init__("IW")


@EOPFProductRecognitionFactory.register_recognition_function("rec_S01SIWOCN_IPF3")
class EOS01SIWOCNIPF3Recognition(EOS01IPF3ProductRecognition):
    """
    Recognize S01SIWOCN from IPF < 4 (before October 2025)
    """

    def __init__(self) -> None:
        super().__init__("IW")


@EOPFProductRecognitionFactory.register_recognition_function("rec_S01SEWOCN_IPF4")
class EOS01SEWOCNIPF4Recognition(EOS01IPF4ProductRecognition):
    """
    Recognize S01SEWOCN from IPF4 (from October 2025)
    """

    def __init__(self) -> None:
        super().__init__("EW")


@EOPFProductRecognitionFactory.register_recognition_function("rec_S01SEWOCN_IPF3")
class EOS01SEWOCNIPF3Recognition(EOS01IPF3ProductRecognition):
    """
    Recognize S01SEWOCN from IPF < 4 (before October 2025)
    """

    def __init__(self) -> None:
        super().__init__("EW")


@EOPFProductRecognitionFactory.register_recognition_function("rec_S01SWVOCN_IPF4")
class EOS01SWVOCNIPF4Recognition(EOS01IPF4ProductRecognition):
    """
    Recognize S01SWVOCN from IPF4 (from October 2025)
    """

    def __init__(self) -> None:
        super().__init__("WV")


@EOPFProductRecognitionFactory.register_recognition_function("rec_S01SWVOCN_IPF3")
class EOS01SWVOCNIPF3Recognition(EOS01IPF3ProductRecognition):
    """
    Recognize S01SWVOCN from IPF < 4 (before October 2025)
    """

    def __init__(self) -> None:
        super().__init__("WV")
