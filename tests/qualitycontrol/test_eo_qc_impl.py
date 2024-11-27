import dacite
import pytest

from eopf.exceptions.errors import EOQCError
from eopf.qualitycontrol.eo_qc import EOQC
from eopf.qualitycontrol.eo_qc_factory import EOQCFactory
from tests.qualitycontrol import check_data


@pytest.mark.unit
@pytest.mark.parametrize(
    "name, qc_dict",
    [
        ("formulas", check_data("passed_formula")),
        ("valid_range", check_data("passed_valid_range")),
        ("attr_in_list", check_data("passed_attr_in_list")),
        ("eoqc_runner", check_data("eoqc_runner")),
    ],
)
def test_eoqc_impl_init(name, qc_dict):
    eoqc_type = EOQCFactory.get_eoqc_type(name)
    assert issubclass(eoqc_type, EOQC)
    eoqc = dacite.from_dict(eoqc_type, qc_dict)
    assert eoqc is not None


@pytest.mark.unit
@pytest.mark.parametrize(
    "name, qc_dict, result, message",
    [
        (
            "formulas",
            check_data("passed_formula"),
            True,
            "PASSED: Formula (var1._data.max() * coeff + var2._data.max() ) < K evaluate True on the product test",
        ),
        (
            "formulas",
            check_data("passed_formula_precond_ok"),
            True,
            "PASSED: Formula (var1._data.max() * coeff + var2._data.max() ) < K evaluate True on the product test",
        ),
        (
            "formulas",
            check_data("passed_formula_precond_nok"),
            True,
            "SKIPPED: Precondition evaluate False with formula : DTYPE == ACCTYPE",
        ),
        (
            "valid_range",
            check_data("passed_valid_range"),
            True,
            "PASSED: Variable measurements/oa01_radiance is   within 0 and 65534",
        ),
        ("eoqc_runner", check_data("eoqc_runner"), True, "OK"),
        (
            "formulas",
            check_data("failed_formula"),
            False,
            "FAILED: Formula (var1._data.max() * coeff + var2._data.max() ) < K evaluate False on the product test",
        ),
        (
            "valid_range",
            check_data("failed_valid_range"),
            False,
            "FAILED: Variable measurements/oa01_radiance is not  within 0 and 0",
        ),
        ("validate", check_data("validate"), True, "PASSED: The product test is valid"),
        (
            "attr_in_list",
            check_data("passed_attr_in_list"),
            True,
            "PASSED: stac_discovery/datatake_type is in the possible list ['INS-NOBS']",
        ),
    ],
)
def test_eoqc_impl_check(name, qc_dict, result, message, fake_product):
    eoqc_type = EOQCFactory.get_eoqc_type(name)
    assert issubclass(eoqc_type, EOQC)
    eoqc = dacite.from_dict(eoqc_type, qc_dict)
    assert eoqc is not None
    res = eoqc.check(fake_product)
    assert res.status == result
    assert res.id == eoqc.id
    assert res.version == eoqc.version
    assert res.description == eoqc.description
    assert res.message == message


@pytest.mark.unit
def test_security_issue(fake_product):
    eoqc = EOQCFactory.get_eoqc_instance("formulas", check_data("security_issue_formula"))
    print(eoqc)
    assert eoqc is not None
    with pytest.raises(ValueError):
        eoqc.check(fake_product)


@pytest.mark.unit
def test_malformed():
    data = check_data("malformed")
    with pytest.raises(EOQCError):
        EOQCFactory.get_eoqc_instance("validate", data)
