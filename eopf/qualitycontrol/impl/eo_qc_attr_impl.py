import re
from abc import abstractmethod
from dataclasses import dataclass
from typing import Any

import numpy as np

from eopf import EOProduct
from eopf.common.functions_utils import resolve_path_in_dict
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
        res = EOQCPartialCheckResult()
        if len(self.attributes) == 0:
            return EOQCPartialCheckResult(status=True, message="SKIPPED: No attribute to check")
        for attrib_path in self.attributes:
            try:
                attr_value = resolve_path_in_dict(eoproduct.attrs, attrib_path)
            except KeyError:
                res = res + EOQCPartialCheckResult(
                    status=False,
                    message=f"FAILED : Attribute {attrib_path} is not "
                    f"available in product for check {type(self).__name__}",
                )
                continue
            res = res + self._attr_check(attrib_path, attr_value, eoproduct)
        if res is None:
            return EOQCPartialCheckResult(status=False, message="ERROR: This should not happen")
        return res

    @abstractmethod
    def _attr_check(self, attrib_path: str, value: Any, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        pass


@dataclass
@EOQCFactory.register_eoqc("attr_exists")
class EOQCAttrAvailable(EOQCAttrBase):

    def _attr_check(self, attrib_path: str, value: Any, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        if value is not None:
            return EOQCPartialCheckResult(
                status=True,
                message=f"PASSED : Attribute {attrib_path} is available in product",
            )
        return EOQCPartialCheckResult(
            status=False,
            message=f"FAILED : Attribute {attrib_path} is available in product but has None value",
        )


@dataclass
@EOQCFactory.register_eoqc("attr_in_range")
class EOQCAttrInRange(EOQCAttrBase):
    min: np.float64
    max: np.float64
    strict: bool = False

    def _attr_check(self, attrib_path: str, value: Any, eoproduct: EOProduct) -> EOQCPartialCheckResult:

        if self.strict:
            if self.min < np.float64(value) < self.max:
                return EOQCPartialCheckResult(
                    status=True,
                    message=f"PASSED: {attrib_path} is strictly within {self.min} and {self.max}",
                )
            else:
                return EOQCPartialCheckResult(
                    status=False,
                    message=f"FAILED: {attrib_path} is not strictly within {self.min} and {self.max}",
                )
        else:
            if self.min <= np.float64(value) <= self.max:
                return EOQCPartialCheckResult(
                    status=True,
                    message=f"PASSED: {attrib_path} is within {self.min} and {self.max}",
                )
            else:
                return EOQCPartialCheckResult(
                    status=False,
                    message=f"FAILED: {attrib_path} is not within {self.min} and {self.max}",
                )


@dataclass
@EOQCFactory.register_eoqc("attr_in_list")
class EOQCAttrInPossibleValues(EOQCAttrBase):
    possible_values: list[str]

    def _attr_check(self, attrib_path: str, value: Any, eoproduct: EOProduct) -> EOQCPartialCheckResult:

        if value not in self.possible_values:
            return EOQCPartialCheckResult(
                status=False,
                message=f"FAILED: {attrib_path}:{value} is not in the possible list {self.possible_values}",
            )
        return EOQCPartialCheckResult(
            status=True,
            message=f"PASSED: {attrib_path}:{value} is in the possible list {self.possible_values}",
        )


@dataclass
@EOQCFactory.register_eoqc("attr_matches")
class EOQCAttrRegexMatch(EOQCAttrBase):
    pattern: str

    def _attr_check(self, attrib_path: str, value: Any, eoproduct: EOProduct) -> EOQCPartialCheckResult:

        if re.fullmatch(self.pattern, value) is None:
            return EOQCPartialCheckResult(
                status=False,
                message=f"FAILED: {attrib_path} value {value} is not matching the pattern {self.pattern}",
            )
        else:
            return EOQCPartialCheckResult(
                status=True,
                message=f"PASSED: {attrib_path} value {value} is matching the pattern {self.pattern}",
            )


@dataclass
@EOQCFactory.register_eoqc("attr_count")
class EOQCCountAttr(EOQCAttrBase):
    expected: int

    def _attr_check(self, attrib_path: str, value: Any, eoproduct: EOProduct) -> EOQCPartialCheckResult:

        if not isinstance(value, (dict, list, set, tuple)):
            return EOQCPartialCheckResult(
                status=False,
                message=f"FAILED: {attrib_path} doesn't point to a dict/list/set/tuple, can't count elements",
            )

        if len(value) != self.expected:
            return EOQCPartialCheckResult(
                status=False,
                message=f"FAILED: Expected {self.expected} attributes under {attrib_path}, found {len(value)}",
            )
        return EOQCPartialCheckResult(
            status=True,
            message=f"PASSED: {self.expected} attributes found under {attrib_path}",
        )
