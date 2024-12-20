import pytest

from eopf.qualitycontrol.eo_qc import EOQC
from eopf.qualitycontrol.eo_qc_factory import EOQCFactory


@pytest.mark.unit
def test_eoqc_factory_list_available():
    assert len(EOQCFactory.get_eoqc_available()) != 0


@pytest.mark.unit
def test_eoqc_factory_get_eoqcs():
    for eoqc in EOQCFactory.get_eoqc_available():
        eoqc_type = EOQCFactory.get_eoqc_type(eoqc)
        assert issubclass(eoqc_type, EOQC)


@pytest.mark.unit
def test_eoqc_factory_get_wrong_eoqc():
    with pytest.raises(KeyError):
        EOQCFactory.get_eoqc_type("trucbidule")
