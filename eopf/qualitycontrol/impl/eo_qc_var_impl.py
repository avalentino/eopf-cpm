#
# Copyright (C) 2025 ESA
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
eo_qc_var_impl.py

EOVariable/EOGroup specific checks implementation

"""

from abc import abstractmethod
from dataclasses import dataclass
from typing import Any

import numpy as np
from xarray import DataArray, DataTree

from eopf.qualitycontrol.eo_qc import EOQC, EOQCPartialCheckResult
from eopf.qualitycontrol.eo_qc_factory import EOQCFactory


@dataclass
class EOQCVarBase(EOQC):
    """
    This EOQC is the base of all variables checks.

    Parameters
    ----------
    identifier: str
        The identifier of the quality check.
    version: str
        The version of the quality check in format XX.YY.ZZ .
    thematic: str
        Thematic of the check RADIOMETRIC_QUALITY/GEOMETRIC_QUALITY/GENERAL_QUALITY...
    description: str
        Simple description of the check (less than 100 chars)
    precondition: EOQCFormulaEvaluator
        Precondition evaluator
    variables: list[str]
        List of the variables to check

    """

    variables: list[str]

    # docstr-coverage: inherited
    def _check(self, eo_object: DataTree) -> EOQCPartialCheckResult:
        """
        Check each variabless

        Parameters
        ----------
        eo_object : EOObject to analyse

        Returns
        -------
        Result of the check
        """
        if not isinstance(eo_object, DataTree):
            raise TypeError("Target is not an DataTree, only DataTree accepted")
        res = EOQCPartialCheckResult()
        if len(self.variables) == 0:
            return EOQCPartialCheckResult(status=True, message="SKIPPED: No variable/group to check")
        for var_path in self.variables:
            try:
                var_value = eo_object.cpm.get_item(var_path)
                print("var_value")
                print(var_value)
            except KeyError:
                res = res + EOQCPartialCheckResult(
                    status=False,
                    message=f"FAILED : Variable/Group {var_path} is not available "
                    f"in product for check {type(self).__name__}",
                )
                continue
            res = res + self._var_check(var_path, var_value, eo_object)
        if res is None:
            return EOQCPartialCheckResult(status=False, message="ERROR: This should not happen")
        return res

    @abstractmethod
    def _var_check(self, var_path: str, value: Any, eo_object: DataTree) -> EOQCPartialCheckResult:
        """
        Placeholder to be overriden in sub class

        Parameters
        ----------
        var_path: path in the product of the var
        value : Any value to pass to the check (expected values etc)
        eo_object : : EOObject to analyse

        Returns
        -------
            Result of the check
        """


@dataclass
@EOQCFactory.register_eoqc("path_exists")
class EOQCPathAvailable(EOQCVarBase):
    """
    This EOQC checks that the variables/groups are available in the product.

    Parameters
    ----------
    identifier: str
        The identifier of the quality check.
    version: str
        The version of the quality check in format XX.YY.ZZ .
    thematic: str
        Thematic of the check RADIOMETRIC_QUALITY/GEOMETRIC_QUALITY/GENERAL_QUALITY...
    description: str
        Simple description of the check (less than 100 chars)
    precondition: EOQCFormulaEvaluator
        Precondition evaluator
    variables: list[str]
        List of the variables to check

    """

    def _var_check(self, var_path: str, value: Any, eo_object: DataTree) -> EOQCPartialCheckResult:
        """
        Path is available in the product check

        Parameters
        ----------
        var_path: path in the product of the var
        value : Any value to pass to the check (expected values etc)
        eo_object : : EOObject to analyse

        Returns
        -------
            Result of the check
        """
        if value is not None:
            return EOQCPartialCheckResult(
                status=True,
                message=f"PASSED : Variable/Group {var_path} is available in product",
            )
        return EOQCPartialCheckResult(
            status=False,
            message=f"FAILED : Variable/Group {var_path} is available in product but has None value",
        )


@dataclass
@EOQCFactory.register_eoqc("var_in_range")
class EOQCVarInRange(EOQCVarBase):
    """
    This EOQC checks that the variables values are within range.

    Parameters
    ----------
    identifier: str
        The identifier of the quality check.
    version: str
        The version of the quality check in format XX.YY.ZZ .
    thematic: str
        Thematic of the check RADIOMETRIC_QUALITY/GEOMETRIC_QUALITY/GENERAL_QUALITY...
    description: str
        Simple description of the check (less than 100 chars)
    precondition: EOQCFormulaEvaluator
        Precondition evaluator
    variables: list[str]
        List of the variables to check
    min: np.float64
        Min of the range
    max: np.float64
        Maximum of the range
    strict: bool
        Perform a strict compare < of an equal one <=

    """

    min: np.float64
    max: np.float64
    strict: bool = False

    def _var_check(self, var_path: str, value: Any, eo_object: DataTree) -> EOQCPartialCheckResult:
        """
        Check that the variable value are in the specified range

        Parameters
        ----------
        var_path: path in the product of the var
        value : Any value to pass to the check (expected values etc)
        eo_object : : EOObject to analyse

        Returns
        -------
            Result of the check
        """
        if not isinstance(value, DataArray):
            raise TypeError(f"Target is not a DataArray : {eo_object}")

        # Compute max once (works for numpy or dask-backed DataArray)
        try:
            vmax = float(value.max().compute().item())
        except Exception as e:
            return EOQCPartialCheckResult(
                status=False,
                message=f"FAILED: Could not compute max for variable {var_path}: {e}",
            )

        # Strict mode
        if self.strict:
            ok = self.min < vmax < self.max
            if ok:
                return EOQCPartialCheckResult(
                    status=True,
                    message=f"PASSED: Variable {var_path} is strictly within {self.min} and {self.max}",
                )
            return EOQCPartialCheckResult(
                status=False,
                message=f"FAILED: Variable {var_path} is not strictly within {self.min} and {self.max}",
            )

        # Non-strict mode
        ok = self.min <= vmax <= self.max
        if ok:
            return EOQCPartialCheckResult(
                status=True,
                message=f"PASSED: Variable {var_path} is within {self.min} and {self.max}",
            )

        return EOQCPartialCheckResult(
            status=False,
            message=f"FAILED: Variable {var_path} is not within {self.min} and {self.max}",
        )


@dataclass
@EOQCFactory.register_eoqc("var_count")
class EOQCCountVar(EOQCVarBase):
    """
    This EOQC check that the DataTree node has the number of expected data arrays in its DataSet.

    Parameters
    ----------
    identifier: str
        The identifier of the quality check.
    version: str
        The version of the quality check in format XX.YY.ZZ .
    thematic: str
        Thematic of the check RADIOMETRIC_QUALITY/GEOMETRIC_QUALITY/GENERAL_QUALITY...
    description: str
        Simple description of the check (less than 100 chars)
    precondition: EOQCFormulaEvaluator
        Precondition evaluator
    variables: list[str]
        List of the variables to check
    expected: int
        Expected data variables elements

    """

    expected: int

    def _var_check(self, var_path: str, value: Any, eo_object: DataTree) -> EOQCPartialCheckResult:
        """
        Check var has the expected number of data variables

        Parameters
        ----------
        var_path: path in the product of the var
        value : Any value to pass to the check (expected values etc)
        eo_object : : EOObject to analyse

        Returns
        -------
            Result of the check
        """


        if not isinstance(value, DataTree):
            return EOQCPartialCheckResult(
                status=False,
                message=f"FAILED: {var_path} is not a DataTree node",
            )
        print("count")
        print(value)
        if value.ds is None:
            count = 0
        else:
            count = len(value.ds.data_vars)

        if count != self.expected:
            return EOQCPartialCheckResult(
                status=False,
                message=f"FAILED: Expected {self.expected} elements under '{var_path}', found {count}",
            )

        return EOQCPartialCheckResult(
            status=True,
            message=f"PASSED: {self.expected} elements found under {var_path}",
        )


@dataclass
@EOQCFactory.register_eoqc("var_notzerosize")
class EOQCNotZeroSizeVar(EOQCVarBase):
    """
    This EOQC check that the variables has data.

    Parameters
    ----------
    identifier: str
        The identifier of the quality check.
    version: str
        The version of the quality check in format XX.YY.ZZ .
    thematic: str
        Thematic of the check RADIOMETRIC_QUALITY/GEOMETRIC_QUALITY/GENERAL_QUALITY...
    description: str
        Simple description of the check (less than 100 chars)
    precondition: EOQCFormulaEvaluator
        Precondition evaluator
    variables: list[str]
     List of the variables to check


    """

    def _var_check(self, var_path: str, value: Any, eo_object: DataTree) -> EOQCPartialCheckResult:
        """
        Check that the variable is not zero sized

        Parameters
        ----------
        var_path: path in the product of the var
        value : Any value to pass to the check (expected values etc)
        eo_object : : EOObject to analyse

        Returns
        -------
            Result of the check
        """
        if not isinstance(value, DataArray):
            raise TypeError("Target is not a DataArray")

        if value.size == 0:
            return EOQCPartialCheckResult(
                status=False,
                message=f"FAILED: {var_path} variable has no data attached",
            )
        return EOQCPartialCheckResult(
            status=True,
            message=f"PASSED: {var_path} variable has data",
        )
