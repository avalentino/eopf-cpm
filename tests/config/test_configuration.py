import os
from unittest import mock

import pytest

from eopf.config.conf import ConfigFileType, EOConfiguration
from eopf.exceptions import MissingConfigurationParameter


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
    return os.path.join(OUTPUT_DIR, "")


@pytest.mark.unit
def test_load(FOLDER_WITH_CONFIGS, INI_CONF_FILE):
    with (
        mock.patch.dict(
            os.environ,
            {
                "EOPF__CONFIGURATION_FOLDER": "environ_parsed_value",
                "EOPF_INVALID_KEY": "environ_false_value",
                "OTHERS": "not_parsed",
            },
        ),
    ):
        config = EOConfiguration()
        print(config.param_list_available)
        config.load_file(INI_CONF_FILE)
        print(config.param_list_available)
        assert config.eopf__configuration_folder == "ini_parsed_value"
        EOConfiguration.reset()


@pytest.mark.unit
def test_load_ini(FOLDER_WITH_CONFIGS, INI_CONF_FILE):
    config = EOConfiguration()
    config.load_file(INI_CONF_FILE)
    assert config.eopf__configuration_folder == "ini_parsed_value"
    EOConfiguration.reset()


@pytest.mark.unit
def test_load_toml(FOLDER_WITH_CONFIGS, TOML_CONF_FILE):
    config = EOConfiguration()
    config.load_file(TOML_CONF_FILE, config_type=ConfigFileType.TOML)
    assert config.tool__eopf__configuration_folder == "toml_parsed_value"
    EOConfiguration.reset()


@pytest.mark.unit
def test_load_environ(FOLDER_WITH_CONFIGS):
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
        config = EOConfiguration()
        config._load_environ()
        assert config.configuration_folder == "environ_parsed_value"
        with pytest.raises(MissingConfigurationParameter):
            config.get("machin", throws=True)
        assert config.get("machin") is None
        EOConfiguration.reset()


@pytest.mark.unit
def test_export_list_of_requetsed(CONFIGURATION_FOLDER):
    with mock.patch.dict(
        os.environ,
        {
            "EOPF_CONFIGURATION_FOLDER": CONFIGURATION_FOLDER,
        },
    ):
        os.makedirs(CONFIGURATION_FOLDER, exist_ok=True)
        config = EOConfiguration()
        config.set("foo", "bar")
        config.set(
            "foo",
            param_is_optional=True,
        )  # in case the user wants to handle the missing case
        config.set("foo1")
        config.export_list_of_requested(os.path.join(CONFIGURATION_FOLDER, "eopf.toml"))
        assert config.configuration_folder == CONFIGURATION_FOLDER
        assert os.path.isfile(os.path.join(CONFIGURATION_FOLDER, "eopf.toml"))
        EOConfiguration.reset()


@pytest.mark.unit
def test_register_parameter_with_default():
    config = EOConfiguration()
    config.set("foo", "bar")
    config.set("foo2", param_is_optional=False)
    config.set("foo3", param_is_optional=True)
    assert config.foo == "bar"
    assert "foo2" in config.mandatory_list()
    assert "foo3" in config.optional_list()
    EOConfiguration.reset()


@pytest.mark.unit
def test_register_parameter_no_default():
    from eopf.exceptions.errors import MissingConfigurationParameter

    config = EOConfiguration()
    config.set("foo", param_is_optional=False)
    with pytest.raises(MissingConfigurationParameter):
        print(config.foo)
    with pytest.raises(MissingConfigurationParameter):
        config.validate_mandatory_params()
    config.set("foo", "machin")
    config.validate_mandatory_params()
    EOConfiguration.reset()
