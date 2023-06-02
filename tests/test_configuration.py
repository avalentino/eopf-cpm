import os
from unittest import mock

import pytest

from eopf.conf import EOPFConfiguration, conf_loader


@pytest.fixture
def FOLDER_WITH_CONFIGS(EMBEDED_TEST_DATA_FOLDER):
    return os.path.join(EMBEDED_TEST_DATA_FOLDER, "config")


@pytest.fixture
def INI_CONF_FILE(FOLDER_WITH_CONFIGS):
    return os.path.join(FOLDER_WITH_CONFIGS, "conf.ini")


@pytest.fixture
def TOML_CONF_FILE(FOLDER_WITH_CONFIGS):
    return os.path.join(FOLDER_WITH_CONFIGS, "conf.toml")


@pytest.fixture
def CONFIGURATION_FOLDER(OUTPUT_DIR):
    return os.path.join(OUTPUT_DIR, "config")


@pytest.mark.unit
def test_load(INI_CONF_FILE):
    with (
        mock.patch.dict(
            os.environ,
            {
                "EOPF_CONFIGURATION_FOLDER": "environ_parsed_value",
                "EOPF_INVALID_KEY": "environ_false_value",
                "OTHERS": "not_parsed",
            },
        ),
    ):
        config = conf_loader(INI_CONF_FILE)
        print(config.param_list_available)
        assert config.eopf_configuration_folder == "ini_parsed_value"
        EOPFConfiguration.clear()


@pytest.mark.unit
def test_load_ini(INI_CONF_FILE):
    config = EOPFConfiguration()
    config._load_ini(INI_CONF_FILE)
    assert config.eopf_configuration_folder == "ini_parsed_value"
    EOPFConfiguration.clear()


@pytest.mark.unit
def test_load_toml(TOML_CONF_FILE):
    config = EOPFConfiguration()
    config._load_toml(TOML_CONF_FILE)
    assert config.tool_eopf_configuration_folder == "toml_parsed_value"
    EOPFConfiguration.clear()


@pytest.mark.unit
def test_load_environ():
    with (
        mock.patch.dict(
            os.environ,
            {
                "EOPF_CONFIGURATION_FOLDER": "environ_parsed_value",
                "EOPF_INVALID_KEY": "environ_false_value",
                "OTHERS": "not_parsed",
            },
        )
    ):
        config = EOPFConfiguration()
        config._load_environ()
        assert config.configuration_folder == "environ_parsed_value"
        EOPFConfiguration.clear()


@pytest.mark.unit
def test_export_list_of_requetsed(CONFIGURATION_FOLDER):
    with mock.patch.dict(
        os.environ,
        {
            "EOPF_CONFIGURATION_FOLDER": CONFIGURATION_FOLDER,
        },
    ):
        os.makedirs(CONFIGURATION_FOLDER)
        config = EOPFConfiguration()
        config.export_list_of_requested(os.path.join(CONFIGURATION_FOLDER, "eopf.toml"))
        assert config.configuration_folder == CONFIGURATION_FOLDER
        assert os.path.isfile(os.path.join(CONFIGURATION_FOLDER, "eopf.toml"))
        EOPFConfiguration.clear()
