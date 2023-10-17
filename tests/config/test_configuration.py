import os
from unittest import mock

import pytest

from eopf.config.conf import EOPFConfiguration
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
                "EOPF_CONFIGURATION_FOLDER": "environ_parsed_value",
                "EOPF_INVALID_KEY": "environ_false_value",
                "OTHERS": "not_parsed",
            },
        ),
    ):
        config = EOPFConfiguration()
        config.set_default_configuration_folder(FOLDER_WITH_CONFIGS)
        print(config.param_list_available)
        config.load(INI_CONF_FILE)
        print(config.param_list_available)
        assert config.eopf_configuration_folder == "ini_parsed_value"
        EOPFConfiguration.reset()


@pytest.mark.unit
def test_load_ini(FOLDER_WITH_CONFIGS, INI_CONF_FILE):
    config = EOPFConfiguration()
    config = EOPFConfiguration()
    config.set_default_configuration_folder(FOLDER_WITH_CONFIGS)
    config.load(INI_CONF_FILE)
    assert config.eopf_configuration_folder == "ini_parsed_value"
    EOPFConfiguration.reset()


@pytest.mark.unit
def test_load_toml(FOLDER_WITH_CONFIGS, TOML_CONF_FILE):
    config = EOPFConfiguration()
    config.set_default_configuration_folder(FOLDER_WITH_CONFIGS)
    config._load_toml(TOML_CONF_FILE)
    assert config.tool_eopf_configuration_folder == "toml_parsed_value"
    EOPFConfiguration.reset()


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
        config = EOPFConfiguration()
        config.set_default_configuration_folder(FOLDER_WITH_CONFIGS)
        config._load_environ()
        assert config.configuration_folder == "environ_parsed_value"
        with pytest.raises(MissingConfigurationParameter):
            config.get_or_throw("machin")
        assert config.get_or_none("machin") is None
        EOPFConfiguration.reset()


@pytest.mark.unit
def test_export_list_of_requetsed(CONFIGURATION_FOLDER):
    with mock.patch.dict(
        os.environ,
        {
            "EOPF_CONFIGURATION_FOLDER": CONFIGURATION_FOLDER,
        },
    ):
        os.makedirs(CONFIGURATION_FOLDER, exist_ok=True)
        config = EOPFConfiguration()
        config.register_requested_param("foo", "bar")
        config.register_requested_param(
            "foo",
            param_is_optional=True,
        )  # in case the user wants to handle the missing case
        config.register_requested_param("foo1")
        config.export_list_of_requested(os.path.join(CONFIGURATION_FOLDER, "eopf.toml"))
        assert config.configuration_folder == CONFIGURATION_FOLDER
        assert os.path.isfile(os.path.join(CONFIGURATION_FOLDER, "eopf.toml"))
        EOPFConfiguration.reset()


@pytest.mark.unit
def test_register_parameter_with_default():
    config = EOPFConfiguration()
    config.register_requested_param("foo", "bar")
    config.register_requested_param("foo2", param_is_optional=False)
    config.register_requested_param("foo3", param_is_optional=True)
    assert config.foo == "bar"
    assert "foo2" in config.param_list_requested_mandatory
    assert "foo3" in config.param_list_requested_optional
    EOPFConfiguration.reset()


@pytest.mark.unit
def test_register_parameter_no_default():
    from eopf.exceptions.errors import MissingConfigurationParameter

    config = EOPFConfiguration()
    config.register_requested_param("foo")
    with pytest.raises(MissingConfigurationParameter):
        print(config.foo)
    with pytest.raises(MissingConfigurationParameter):
        config.validate_mandatory_params()
    config.register_requested_param("foo", "machin")
    config.validate_mandatory_params()
    EOPFConfiguration.reset()


@pytest.mark.unit
def test_secrets(FOLDER_WITH_CONFIGS):
    config = EOPFConfiguration()
    config.set_default_configuration_folder(FOLDER_WITH_CONFIGS)
    secrets = config.secrets
    assert secrets is not None
