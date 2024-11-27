import re
from abc import abstractmethod
from dataclasses import dataclass

import numpy as np

from eopf import EOProduct
from eopf.common.functions_utils import get_key_value_posix_like
from eopf.qualitycontrol.eo_qc import EOQC, EOQCPartialCheckResult
from eopf.qualitycontrol.eo_qc_factory import EOQCFactory


@dataclass
class EOQCAttrBase(EOQC):
    """
    This EOQC is the base of all attributes checks.

    Parameters
    ----------



    Attributes
    ----------


    """

    attributes: list[str]

    # docstr-coverage: inherited
    def _check(self, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        res = None
        if len(self.attributes) == 0:
            return EOQCPartialCheckResult(status=True, message="SKIPPED: No attribute to check")
        for attrib in self.attributes:
            if res is None:
                res = self._attr_check(attrib, eoproduct)
            else:
                res = res + self._attr_check(attrib, eoproduct)
        if res is None:
            return EOQCPartialCheckResult(status=False, message="ERROR: This should not happen")
        return res

    @abstractmethod
    def _attr_check(self, attrib: str, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        pass


@dataclass
class EOQCAttrAvailable(EOQCAttrBase):

    def _attr_check(self, attrib: str, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        attr_dict = get_key_value_posix_like(eoproduct.attrs, attrib)
        if len(attr_dict) != 0:
            return EOQCPartialCheckResult(status=True, message=f"PASSED : Attribute {attrib} is available in product")
        return EOQCPartialCheckResult(
            status=False,
            message=f"FAILED : Attribute {attrib} is not " f"available in product",
        )


@dataclass
class EOQCAttrInRange(EOQCAttrBase):
    min: np.float64
    max: np.float64
    strict: bool = False

    def _attr_check(self, attrib: str, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        attr_dict = get_key_value_posix_like(eoproduct.attrs, attrib)
        if len(attr_dict) == 0:
            return EOQCPartialCheckResult(status=False, message=f"FAILED: Attribute {attrib} is not available")

        res = EOQCPartialCheckResult(status=True, message="")
        for sub_attr, sub_val in attr_dict.items():
            if self.strict:
                if self.min < np.float64(sub_val) < self.max:
                    res = res + EOQCPartialCheckResult(
                        status=True,
                        message=f"PASSED: {sub_attr} is strictly within {self.min} and {self.max}",
                    )
                else:
                    res = res + EOQCPartialCheckResult(
                        status=False,
                        message=f"FAILED: {sub_attr} is not strictly within {self.min} and {self.max}",
                    )
            else:
                if self.min <= np.float64(sub_val) <= self.max:
                    res = res + EOQCPartialCheckResult(
                        status=True,
                        message=f"PASSED: {sub_attr} is within {self.min} and {self.max}",
                    )
                else:
                    res = res + EOQCPartialCheckResult(
                        status=False,
                        message=f"FAILED: {sub_attr} is not within {self.min} and {self.max}",
                    )
        return res


@dataclass
@EOQCFactory.register_eoqc("attr_in_list")
class EOQCAttrInPossibleValues(EOQCAttrBase):
    possible_values: list[str]

    def _attr_check(self, attrib: str, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        attr_dict = get_key_value_posix_like(eoproduct.attrs, attrib)
        if len(attr_dict) == 0:
            return EOQCPartialCheckResult(status=False, message=f"FAILED: Attribute {attrib} is not available")

        res = EOQCPartialCheckResult(status=True, message="")
        for sub_attr, sub_val in attr_dict.items():
            if sub_val not in self.possible_values:
                res = res + EOQCPartialCheckResult(
                    status=False,
                    message=f"FAILED: {sub_attr} is not in the possible list {self.possible_values}",
                )
            else:
                res = res + EOQCPartialCheckResult(
                    status=True,
                    message=f"PASSED: {sub_attr} is in the possible list {self.possible_values}",
                )

        return res


@dataclass
class EOQCAttrRegexMatch(EOQCAttrBase):
    pattern: str

    def _attr_check(self, attrib: str, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        attr_dict = get_key_value_posix_like(eoproduct.attrs, attrib)
        if len(attr_dict) == 0:
            return EOQCPartialCheckResult(status=False, message=f"FAILED: Attribute {attrib} is not available")

        res = EOQCPartialCheckResult(status=True, message="")
        for sub_attr, sub_val in attr_dict.items():
            if re.fullmatch(self.pattern, sub_val) is None:
                res = res + EOQCPartialCheckResult(
                    status=False,
                    message=f"FAILED: {sub_attr} value {sub_val} is not matching the pattern {self.pattern}",
                )
            else:
                res = res + EOQCPartialCheckResult(
                    status=True,
                    message=f"PASSED: {sub_attr} value {sub_val} is matching the pattern {self.pattern}",
                )

        return res


@dataclass
class EOQCCountAttr(EOQCAttrBase):
    expected_count: int

    def _attr_check(self, attrib: str, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        attr_dict = get_key_value_posix_like(eoproduct.attrs, attrib)
        if len(attr_dict) == 0:
            return EOQCPartialCheckResult(status=False, message=f"FAILED: Attribute {attrib} is not available")

        if len(attr_dict) == self.expected_count:
            return EOQCPartialCheckResult(
                status=False,
                message=f"FAILED: No {self.expected_count} attributes found for {attrib}",
            )
        return EOQCPartialCheckResult(
            status=True,
            message=f"PASSED: {self.expected_count} attributes found for {attrib}",
        )
