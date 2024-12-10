import os.path

import pytest

from eopf.qualitycontrol import EOQCConfig, EOQCConfigBuilder
from eopf.qualitycontrol.impl.eo_qc_impl import EOQCFormula


@pytest.mark.unit
def test_eoqc_config_init():
    qc_config = EOQCConfig(version="1", id="truc", inspection_dict=[], product_type="S2MSI")
    assert qc_config


@pytest.fixture
def eoqcConfigFactory():
    qc_configFactory = EOQCConfigBuilder()
    return qc_configFactory


@pytest.mark.unit
@pytest.mark.parametrize("product_type", [("FAKEONE")])
def test_eoqcConfigFactory_get_qc_configs(eoqcConfigFactory, product_type):
    eoqcConfigFactory.get_qc_config(product_type)


@pytest.mark.unit
def test_eoqcConfigFactory_get_qc_configs_not_available(eoqcConfigFactory):
    with pytest.raises(Exception):
        eoqcConfigFactory.get_qc_config("DOESNTEXISTS")


@pytest.mark.unit
def test_eoqcConfigFactory_add_config_folder(eoqcConfigFactory, EMBEDED_TEST_DATA_FOLDER):
    eoqcConfigFactory.add_config_folder(os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol"))
    config = eoqcConfigFactory.get_qc_config("FAKEONE")
    assert config.id == "FAKEY"
    assert len(config.inspection_dict) == 3


@pytest.mark.unit
def test_eoqcConfigFactory_direct_config_load(eoqcConfigFactory, EMBEDED_TEST_DATA_FOLDER):
    eoqcConfigFactory.add_config_folder(os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol"))
    config = eoqcConfigFactory.load_config(
        os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol", "FAKEONE_checklist.json"),
    )
    assert config.id == "FAKEY"
    assert len(config.inspection_dict) == 3


@pytest.mark.unit
def test_eoqcConfigFactory_direct_config_load_with_replaced(eoqcConfigFactory, EMBEDED_TEST_DATA_FOLDER):
    eoqcConfigFactory.add_config_folder(os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol"))
    config = eoqcConfigFactory.load_config(
        os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol", "FAKEONEREPL_checklist.json"),
        parameters={"V_MIN": 0},
    )
    assert config.id == "FAKEYREPL"
    assert len(config.inspection_dict) == 1
    assert (
        config.inspection_dict["fake_inspection_repl"].evaluator.parameters[0]["value"] == 0
    )  # V_MIN orbit should be 0
    assert isinstance(config.inspection_dict["fake_inspection_repl"], EOQCFormula)


@pytest.mark.unit
def test_eoqcConfigFactory_direct_config_load_with_replaced_error(eoqcConfigFactory, EMBEDED_TEST_DATA_FOLDER):
    eoqcConfigFactory.add_config_folder(os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol"))
    with pytest.raises(KeyError):
        eoqcConfigFactory.load_config(
            os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol", "FAKEONEREPL_checklist.json"),
            parameters={},
        )
    eoqcConfigFactory.load_config(
        os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol", "FAKEONEREPL_checklist.json"),
        parameters={"V_MIN": 0},
    )
