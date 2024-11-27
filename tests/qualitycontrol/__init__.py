import os
from dataclasses import dataclass
from typing import Any

import dask.array.random
import pytest

from eopf import EOProduct
from eopf.computing import AuxiliaryDataFile
from eopf.product.conveniences import init_product
from eopf.qualitycontrol.eo_qc import EOQC, EOQCPartialCheckResult


@dataclass
class QC01(EOQC):

    threshold: int
    param_2: int
    adf_probas: AuxiliaryDataFile

    def _check(
        self,
        eoproduct: EOProduct,
    ) -> EOQCPartialCheckResult:

        return EOQCPartialCheckResult(message="OK", status=True)


@pytest.fixture
def fake_product():
    product = init_product("test")
    product.product_type = "FAKEONE"
    product["measurements/radiance/oa01_radiance"] = dask.array.random.random((1000, 1000), (250, 250)) * 2048
    product["measurements/radiance/oa02_radiance"] = dask.array.random.random((1000, 1000), (250, 250)) * 2048
    product.short_names = {
        "measurements/oa01_radiance": "measurements/radiance/oa01_radiance",
        "measurements/oa02_radiance": "measurements/radiance/oa02_radiance",
    }
    product.attrs["other_metadata"] = {"radiance_coeff": 2.03, "absolute_orbit_number": 12}
    product.attrs["stac_discovery"] = {"datatake_type": "INS-NOBS"}

    return product


@pytest.fixture
def config_folder(EMBEDED_TEST_DATA_FOLDER):
    return os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol")


@pytest.fixture
def sample_config_path(config_folder, EMBEDED_TEST_DATA_FOLDER):
    return os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol", "test_qc.json")


def check_data(id):
    switcher = {
        "passed_formula": {
            "id": "check_1",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "passed formula check",
            "precondition": {},
            "evaluator": {
                "parameters": [
                    {"name": "K", "value": 13368936},
                ],  # computest 2.03 * valid max of oa01_radiance + valid_max of oa02_radiance
                "variables": [
                    {"name": "var1", "path": "measurements/oa01_radiance"},
                    {"name": "var2", "path": "measurements/oa02_radiance"},
                ],
                "attributes": [{"name": "coeff", "path": "other_metadata/radiance_coeff"}],
                "formula": "(var1._data.max() * coeff + var2._data.max() ) < K",
            },
        },
        "failed_formula": {
            "id": "check_1",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "failed formula check",
            "precondition": {},
            "evaluator": {
                "parameters": [{"name": "K", "value": 0}],
                "variables": [
                    {"name": "var1", "path": "measurements/oa01_radiance"},
                    {"name": "var2", "path": "measurements/oa02_radiance"},
                ],
                "attributes": [{"name": "coeff", "path": "other_metadata/radiance_coeff"}],
                "formula": "(var1._data.max() * coeff + var2._data.max() ) < K",
            },
        },
        "passed_formula_precond_ok": {
            "id": "check_1",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "valid formula check",
            "precondition": {
                "parameters": [
                    {"name": "ACCTYPE", "value": "INS-NOBS"},
                ],  # computest 2.03 * valid max of oa01_radiance + valid_max of oa02_radiance
                "variables": [],
                "attributes": [{"name": "DTYPE", "path": "stac_discovery/datatake_type"}],
                "formula": "DTYPE == ACCTYPE",
            },
            "evaluator": {
                "parameters": [
                    {"name": "K", "value": 13368936},
                ],  # computest 2.03 * valid max of oa01_radiance + valid_max of oa02_radiance
                "variables": [
                    {"name": "var1", "path": "measurements/oa01_radiance"},
                    {"name": "var2", "path": "measurements/oa02_radiance"},
                ],
                "attributes": [{"name": "coeff", "path": "other_metadata/radiance_coeff"}],
                "formula": "(var1._data.max() * coeff + var2._data.max() ) < K",
            },
        },
        "passed_formula_precond_nok": {
            "id": "check_1",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "valid formula check",
            "precondition": {
                "parameters": [
                    {"name": "ACCTYPE", "value": "INS-DASC"},
                ],  # computest 2.03 * valid max of oa01_radiance + valid_max of oa02_radiance
                "variables": [],
                "attributes": [{"name": "DTYPE", "path": "stac_discovery/datatake_type"}],
                "formula": "DTYPE == ACCTYPE",
            },
            "evaluator": {
                "parameters": [
                    {"name": "K", "value": 13368936},
                ],  # computest 2.03 * valid max of oa01_radiance + valid_max of oa02_radiance
                "variables": [
                    {"name": "var1", "path": "measurements/oa01_radiance"},
                    {"name": "var2", "path": "measurements/oa02_radiance"},
                ],
                "attributes": [{"name": "coeff", "path": "other_metadata/radiance_coeff"}],
                "formula": "(var1._data.max() * coeff + var2._data.max() ) < K",
            },
        },
        "security_issue_formula": {
            "id": "check_1",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "security issue check",
            "precondition": {},
            "evaluator": {
                "parameters": [{"name": "K", "value": 0}],
                "variables": [
                    {"name": "var1", "path": "measurements/oa01_radiance"},
                    {"name": "var2", "path": "measurements/oa02_radiance"},
                ],
                "attributes": [{"name": "coeff", "path": "other_metadata/radiance_coeff"}],
                "formula": "__import__(os)",
            },
        },
        "passed_valid_range": {
            "id": "valid_range",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "passed_valid_range check",
            "precondition": {},
            "variable_path": "measurements/oa01_radiance",
            "valid_min": 0,
            "valid_max": 65534,
            "strict": False,
        },
        "failed_valid_range": {
            "id": "valid_range",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "failed_valid_range check",
            "precondition": {},
            "variable_path": "measurements/oa01_radiance",
            "valid_min": 0,
            "valid_max": 0,
            "strict": False,
        },
        "eoqc_runner": {
            "id": "check_3",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "eoqc_runner check",
            "precondition": {},
            "module": "tests.qualitycontrol",
            "eoqc_class": "QC01",
            "parameters": {
                "threshold": 23,
                "param_2": 65,
                "adf_probas": {"path": "path_to_the_needed_aux_data", "name": "proba"},
            },
        },
        "validate": {
            "id": "check_1",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "valid product check",
            "precondition": {},
        },
        "malformed": {
            "id": "check_1",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "precondition": {},
        },
        "passed_attr_in_list": {
            "id": "attr_in_list",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "failed_valid_range check",
            "precondition": {},
            "attributes": ["stac_discovery/datatake_type"],
            "possible_values": ["INS-NOBS"],
        },
    }
    return switcher.get(id, None)
