import importlib
import numbers
from dataclasses import dataclass
from typing import Any

from eopf.product import EOProduct
from eopf.product.eo_object import EOObject
from eopf.product.eo_variable import EOVariable
from eopf.qualitycontrol.eo_qc import EOQC, EOQCPartialCheckResult
from eopf.qualitycontrol.eo_qc_factory import EOQCFactory
from eopf.qualitycontrol.eo_qc_utils import EOQCFormulaEvaluator


@dataclass
@EOQCFactory.register_eoqc("valid_range")
class EOQCVariableValidRange(EOQC):
    """Quality valid range check class.

    Parameters
    ----------
    id: str
        The id of the quality check.
    version: str
        The version of the quality check.

    description: str
        Simple description of the check
    variable_path: str
        Short name or path of the variable in the product.
    valid_min: numbers.Number
        The minimum value of the range.
    valid_max: numbers.Number
        The maximum value of the range.
    strict: bool
        Apply strict comparison

    Attributes
    ----------
    id: str
        The id of the quality check.
    version: str
        The version of the quality check.

    variable_path: str
        Short name or path of the variable in the product.
    valid_min: numbers.Number
        The minimum value of the range.
    valid_max: numbers.Number
        The maximum value of the range.
    strict: bool
        Apply strict comparison
    """

    variable_path: str
    valid_min: numbers.Number
    valid_max: numbers.Number
    strict: bool

    # docstr-coverage: inherited
    def _check(self, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        eoobj: EOObject = eoproduct[self.variable_path]
        if not isinstance(eoobj, EOVariable):
            raise Exception("Target is not an EOVariable")
        eovariable = eoobj
        if self.strict:
            result = (
                eovariable.data.max().compute().item() < self.valid_max
                if self.valid_min < eovariable.data.min().compute().item()
                else False
            )
        else:
            result = (
                eovariable.data.max().compute().item() <= self.valid_max
                if self.valid_min <= eovariable.data.min().compute().item()
                else False
            )

        strictly_str = "strictly" if self.strict else ""
        result_str = "PASSED" if result else "FAILED"
        result_not_str = "" if result else "not"
        message = (
            f"{result_str}: Variable {self.variable_path} is {result_not_str} {strictly_str} "
            f"within {self.valid_min} and {self.valid_max}"
        )

        return EOQCPartialCheckResult(status=result, message=message)


@dataclass
@EOQCFactory.register_eoqc("formulas")
class EOQCFormula(EOQC):
    """Quality formula check class.

    Parameters
    ----------
    formula: str
        Formula to execute.
    parameters: dict[str, Any]
        The different parameters use in the formula.
    variables: dict[str, Any]
        The different variables use in the formula.
    attributes: dict[str, Any]
       The different attributes use in the formula.

    Attributes
    ----------
    formula: str
        Formula to execute.
    parameters: dict[str, Any]
        The different thresholds use in the formula.
    variables: dict[str, Any]
        The different variables use in the formula.
    attributes: dict[str, Any]
       The different attributes use in the formula.
    """

    evaluator: EOQCFormulaEvaluator

    # docstr-coverage: inherited
    def _check(self, eoproduct: EOProduct) -> EOQCPartialCheckResult:

        # Applying the formula
        result = bool(self.evaluator.evaluate(eoproduct))
        if result:
            message = f"PASSED: Formula {self.evaluator.formula} evaluate True on the product {eoproduct.name}"
        else:
            message = f"FAILED: Formula {self.evaluator.formula} evaluate False on the product {eoproduct.name}"
        return EOQCPartialCheckResult(status=result, message=message)


@dataclass
@EOQCFactory.register_eoqc("validate")
class EOQCValid(EOQC):
    """
    Validate a product

    """

    def _check(self, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        result = eoproduct.is_valid()
        if result:
            message = f"PASSED: The product {eoproduct.name} is valid"
        else:
            message = f"FAILED: The product {eoproduct.name} is not valid"
        return EOQCPartialCheckResult(status=result, message=message)


@dataclass
@EOQCFactory.register_eoqc("eoqc_runner")
class EOQCRunner(EOQC):
    """
    This EOQC allows to dynamiccaly load an  EOQC and run it.

    Parameters
    ----------

    module: str
        Path to the module to execute.
    eoqc_class: str
        eoqc class to be executed int the module.
    parameters: dict[str, Any]
        Parameters use by the processing unit.

    Attributes
    ----------
    module: str
        Path to the module to execute.
    eoqc_class: str
        EOQC class to be executed int the module.
    parameters: dict[str, Any]
        Parameters use by the processing unit.

    """

    module: str
    eoqc_class: str
    parameters: dict[str, Any]

    # docstr-coverage: inherited
    def _check(self, eoproduct: EOProduct) -> EOQCPartialCheckResult:
        module = importlib.import_module(self.module)
        eoqc_class = getattr(module, self.eoqc_class)

        if not issubclass(eoqc_class, EOQC):
            raise TypeError(f"{self.module}/{self.eoqc_class} is not a valid EOQC")
        params = {
            "id": self.id,
            "version": self.version,
            "thematic": self.thematic,
            "description": self.description,
            "precondition": self.precondition,
        }
        params.update(self.parameters)

        eoqc = eoqc_class(**params)

        return eoqc._check(eoproduct)
