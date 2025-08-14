.. _eoqc-implement-new-check:

How to implement a new check
===========================================

.. spelling:word-list::


Any check must implement the EOQC interface :

.. autoclass:: eopf.qualitycontrol.eo_qc.EOQC


Then it can be registered to the EOQCFactory with a meaningfully type name in the register_eoqc decorator call :

.. jupyter-execute::

    from eopf.qualitycontrol.eo_qc import EOQC
    from eopf.qualitycontrol.eo_qc_factory import EOQCFactory
    from dataclasses import dataclass
    from eopf import EOProduct
    import numpy as np
    from eopf.qualitycontrol.eo_qc import EOQC, EOQCPartialCheckResult

    @dataclass
    @EOQCFactory.register_eoqc("new_check")
    class EOQCNewCheck(EOQC):
        """Quality formula check class.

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
                Precondition evaluator, inherited from main class
            some_threshold : np.float64
                Threshold to use ...

        """
        some_threshold: np.float64

        # docstr-coverage: inherited
        def _check(self, eoproduct: EOProduct) -> EOQCPartialCheckResult:

            # Do some stuff
            result = True
            message = "PASSED: successfully checked stuff"
            return EOQCPartialCheckResult(status=result, message=message)


It can then be used in an inspection file:

.. code-block:: json

    {
            "identifier": "check_stuff",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "Check that ...",
            "type": "new_check",
            "precondition": {},
            "some_threshold": "1.255894",
    }
