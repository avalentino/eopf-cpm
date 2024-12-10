from abc import abstractmethod
from dataclasses import dataclass
from typing import Any

import numpy as np

from eopf import EOGroup, EOProduct, EOVariable
from eopf.qualitycontrol.eo_qc import EOQC, EOQCPartialCheckResult
from eopf.qualitycontrol.eo_qc_factory import EOQCFactory


@dataclass
class EOQCVarBase(EOQC):
    """
    This EOQC is the base of all variables checks.

    Parameters
    ----------



    Attributes
    ----------


    """

    variables: list[str]

    # docstr-coverage: inherited
    def _check(self, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        res = EOQCPartialCheckResult()
        if len(self.variables) == 0:
            return EOQCPartialCheckResult(status=True, message="SKIPPED: No variable/group to check")
        for var_path in self.variables:
            try:
                attr_value = eoproduct[var_path]
            except KeyError:
                res = res + EOQCPartialCheckResult(
                    status=False,
                    message=f"FAILED : Variable/Group {var_path} is not available "
                    f"in product for check {type(self).__name__}",
                )
                continue
            res = res + self._var_check(var_path, attr_value, eoproduct)
        if res is None:
            return EOQCPartialCheckResult(status=False, message="ERROR: This should not happen")
        return res

    @abstractmethod
    def _var_check(self, var_path: str, value: Any, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        pass


@dataclass
@EOQCFactory.register_eoqc("var_exists")
class EOQCVarAvailable(EOQCVarBase):

    def _var_check(self, var_path: str, value: Any, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        if value is not None:
            return EOQCPartialCheckResult(
                status=True,
                message=f"PASSED : Variable/Group {var_path} is available in " f"product",
            )
        return EOQCPartialCheckResult(
            status=False,
            message=f"FAILED : Variable/Group {var_path} is available in product but has None value",
        )


@dataclass
@EOQCFactory.register_eoqc("var_in_range")
class EOQCVarInRange(EOQCVarBase):
    min: np.float64
    max: np.float64
    strict: bool = False

    def _var_check(self, var_path: str, value: Any, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        if not isinstance(value, EOVariable):
            raise Exception("Target is not an EOVariable")
        if self.strict:
            if self.min < np.float64(value.data.max().compute().item()) < self.max:
                return EOQCPartialCheckResult(
                    status=True,
                    message=f"PASSED: Variable {var_path} is strictly within {self.min} and {self.max}",
                )
            else:
                return EOQCPartialCheckResult(
                    status=False,
                    message=f"FAILED: Variable {var_path} is not strictly within {self.min} and {self.max}",
                )
        else:
            if self.min <= np.float64(value.data.max().compute().item()) <= self.max:
                return EOQCPartialCheckResult(
                    status=True,
                    message=f"PASSED: Variable {var_path} is within {self.min} and {self.max}",
                )
            else:
                return EOQCPartialCheckResult(
                    status=False,
                    message=f"FAILED: Variable {var_path} is not within {self.min} and {self.max}",
                )


@dataclass
@EOQCFactory.register_eoqc("var_count")
class EOQCCountVar(EOQCVarBase):
    expected: int

    def _var_check(self, var_path: str, value: Any, eoproduct: EOProduct) -> EOQCPartialCheckResult:

        if not isinstance(value, EOGroup):
            raise Exception("Target is not a group, can't count element")

        if len(value) != self.expected:
            return EOQCPartialCheckResult(
                status=False,
                message=f"FAILED: Expected {self.expected} elements under {var_path}, found {len(value)}",
            )
        return EOQCPartialCheckResult(
            status=True,
            message=f"PASSED: {self.expected} elements found under {var_path}",
        )


@dataclass
@EOQCFactory.register_eoqc("var_notzerosize")
class EOQCNotZeroSizeVar(EOQCVarBase):

    def _var_check(self, var_path: str, value: Any, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        if not isinstance(value, EOVariable):
            raise Exception("Target is not an EOVariable")

        if value.data.size == 0:
            return EOQCPartialCheckResult(
                status=False,
                message=f"FAILED: {var_path} variable has no data attached",
            )
        return EOQCPartialCheckResult(
            status=True,
            message=f"PASSED: {var_path} variable has data",
        )
