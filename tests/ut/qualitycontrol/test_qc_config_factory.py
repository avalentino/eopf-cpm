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
import os.path

import pytest

from eopf.qualitycontrol import EOQCConfig, EOQCConfigBuilder
from eopf.qualitycontrol.impl.eo_qc_impl import EOQCFormula


@pytest.mark.unit
def test_eoqc_config_init():
    qc_config = EOQCConfig(version="1", identifier="truc", inspection_dict={}, product_type="S2MSI")
    assert qc_config


@pytest.fixture
def eoqcConfigFactory():
    qc_configFactory = EOQCConfigBuilder()
    return qc_configFactory


@pytest.mark.unit
@pytest.mark.parametrize("product_type", ["FAKEONE"])
def test_eoqcConfigFactory_get_qc_configs(product_type, EMBEDED_TEST_DATA_FOLDER_UNIT):
    qc_configFactory = EOQCConfigBuilder(config_folders=[os.path.join(EMBEDED_TEST_DATA_FOLDER_UNIT, "qualitycontrol")])
    qc_configFactory.get_qc_config(product_type)


@pytest.mark.unit
def test_eoqcConfigFactory_get_qc_configs_not_available(eoqcConfigFactory):
    with pytest.raises(Exception):
        eoqcConfigFactory.get_qc_config("DOESNTEXISTS")


@pytest.mark.unit
def test_eoqcConfigFactory_add_config_folder(eoqcConfigFactory, EMBEDED_TEST_DATA_FOLDER_UNIT):
    eoqcConfigFactory.add_config_folder(os.path.join(EMBEDED_TEST_DATA_FOLDER_UNIT, "qualitycontrol"))
    config = eoqcConfigFactory.get_qc_config("FAKEONE")
    assert config.identifier == "FAKEY"
    assert len(config.inspection_dict) == 3


@pytest.mark.unit
def test_eoqcConfigFactory_direct_config_load(eoqcConfigFactory, EMBEDED_TEST_DATA_FOLDER_UNIT):
    eoqcConfigFactory.add_config_folder(os.path.join(EMBEDED_TEST_DATA_FOLDER_UNIT, "qualitycontrol"))
    config = eoqcConfigFactory.load_config(
        os.path.join(EMBEDED_TEST_DATA_FOLDER_UNIT, "qualitycontrol", "FAKEONE_checklist.json"),
    )
    assert config.identifier == "FAKEY"
    assert len(config.inspection_dict) == 3


@pytest.mark.unit
def test_eoqcConfigFactory_direct_config_load_with_replaced(eoqcConfigFactory, EMBEDED_TEST_DATA_FOLDER_UNIT):
    eoqcConfigFactory.add_config_folder(os.path.join(EMBEDED_TEST_DATA_FOLDER_UNIT, "qualitycontrol"))
    config = eoqcConfigFactory.load_config(
        os.path.join(EMBEDED_TEST_DATA_FOLDER_UNIT, "qualitycontrol", "FAKEONEREPL_checklist.json"),
        parameters={"V_MIN": 0},
    )
    assert config.identifier == "FAKEYREPL"
    assert len(config.inspection_dict) == 1
    assert (
        config.inspection_dict["fake_inspection_repl"].evaluator.parameters[0]["value"] == 0
    )  # V_MIN orbit should be 0
    assert isinstance(config.inspection_dict["fake_inspection_repl"], EOQCFormula)


@pytest.mark.unit
def test_eoqcConfigFactory_direct_config_load_with_replaced_error(eoqcConfigFactory, EMBEDED_TEST_DATA_FOLDER_UNIT):
    eoqcConfigFactory.add_config_folder(os.path.join(EMBEDED_TEST_DATA_FOLDER_UNIT, "qualitycontrol"))
    with pytest.raises(KeyError):
        eoqcConfigFactory.load_config(
            os.path.join(EMBEDED_TEST_DATA_FOLDER_UNIT, "qualitycontrol", "FAKEONEREPL_checklist.json"),
            parameters={},
        )
    eoqcConfigFactory.load_config(
        os.path.join(EMBEDED_TEST_DATA_FOLDER_UNIT, "qualitycontrol", "FAKEONEREPL_checklist.json"),
        parameters={"V_MIN": 0},
    )
