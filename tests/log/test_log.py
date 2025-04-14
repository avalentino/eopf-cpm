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
import logging
from logging import CRITICAL, DEBUG, ERROR, INFO, NOTSET, WARNING, Logger
from pathlib import Path

import pytest

from eopf.config.config import EOConfiguration
from eopf.exceptions import LoggingConfigurationDirDoesNotExist
from eopf.exceptions.warnings import (
    LoggingLevelIsNoneStandard,
    NoLoggingConfigurationFile,
)
from eopf.logging import EOLogging
from eopf.logging.log import obfuscate_passwords


@pytest.mark.unit
def test_correct_init():
    """Test that the EOLogFactory is correctly instiated"""
    test_factory = EOLogging()
    assert isinstance(test_factory, EOLogging)


@pytest.mark.unit
def test_correct_return_conf():
    """Test that the EOLogFactory returns a Logger object configured through a json file"""
    test_factory = EOLogging()
    test_log = test_factory.get_logger()
    assert isinstance(test_log, Logger)


@pytest.mark.unit
def test_non_existent_cfg_dir():
    """Test that when setting the cfg dir with a non-existent dir it raises LoggingConfigurationDirDoesNotExist"""
    initial_conf_path = EOLogging().get_default_cfg_dir()
    test_factory = EOLogging()
    with pytest.raises(LoggingConfigurationDirDoesNotExist):
        test_factory.set_default_cfg_dir("/tmp/does_not_exist")
    # reset the path to avoid impacting other tests
    test_factory.set_default_cfg_dir(initial_conf_path)


@pytest.mark.unit
def test_singletone():
    """Test that the EOLogFactory is a singletone"""
    test_factory_1 = EOLogging()
    test_factory_2 = EOLogging()
    assert test_factory_1 == test_factory_2


@pytest.mark.unit
def test_register_cfg_with_incorrect_file_path():
    """Test that when setting the cfg dir with a non-existent file it raises LoggingConfigurationDirDoesNotExist"""
    test_factory = EOLogging()
    with pytest.raises(FileNotFoundError):
        test_factory.register_cfg("default2", "")


@pytest.mark.unit
def test_register_cfg_with_incorrect_file_extension():
    """Test that when setting the cfg dir with a non-existent dir it raises LoggingConfigurationDirDoesNotExist"""

    test_factory = EOLogging()
    test_file_path = Path(__file__).parent / "data" / "logging" / "log_conf.jso"
    with pytest.raises(FileNotFoundError):
        test_factory.register_cfg("invalid", cfg_path=test_file_path)


@pytest.mark.unit
def test_register_cfg_dir_with_no_log_configurations():
    """Test that when setting the cfg dir with a non-existent dir it raises NoLoggingConfigurationFile"""

    initial_conf_path = EOLogging().get_default_cfg_dir()
    test_factory = EOLogging()
    test_dir_path = Path(__file__).parent
    with pytest.raises(NoLoggingConfigurationFile):
        test_factory.set_default_cfg_dir(test_dir_path)

    # reset the path to avoid impacting other tests
    test_factory.set_default_cfg_dir(initial_conf_path)


@pytest.mark.parametrize(
    "expected_log_level",
    [
        DEBUG,
        INFO,
        WARNING,
        ERROR,
        CRITICAL,
    ],
)
@pytest.mark.unit
def test_override_log_cfg_level_with_standard_level_value(expected_log_level: int):
    """Test the override log level functionaly of the get_logger"""

    logger = EOLogging().get_logger(level=expected_log_level)
    assert logger.getEffectiveLevel() == expected_log_level


@pytest.mark.parametrize(
    "expected_log_level",
    [
        5,
        100,
    ],
)
@pytest.mark.unit
def test_override_log_cfg_level_with_non_standard_level_value(expected_log_level: int):
    """Test the override log level functionaly of the get_logger"""

    with pytest.raises(LoggingLevelIsNoneStandard):
        logger = EOLogging().get_logger(level=expected_log_level)
        assert logger.level == expected_log_level


@pytest.mark.parametrize(
    "given_log_level",
    [
        None,
        NOTSET,
    ],
)
@pytest.mark.unit
def test_override_log_cfg_level_with_none_and_notset(given_log_level: int):
    """Test the override log level functionaly of the get_logger"""

    # test_override_log_cfg_level_with_standard_level_value modies the log level to CRITICAL
    # hence, we expect that the log value will remain CRITICAL
    if EOConfiguration().has_value("logging__level"):
        expected_log_level: int = logging.getLevelName(EOConfiguration().logging__level.upper())
    else:
        expected_log_level = CRITICAL

    logger = EOLogging().get_logger(level=given_log_level)
    assert logger.level == expected_log_level


@pytest.mark.unit
@pytest.mark.parametrize(
    "instr,outstr",
    [
        (
            "'address': 'http://localhost:8702', 'reuse_cluster': '${CLUSTER_NAME}','auth': {'type': 'basic', "
            "'username': 'jgaucher','password': 'F_41_bugNEkAQ7A...'",
            "'address': 'http://localhost:8702', 'reuse_cluster': '${CLUSTER_NAME}',"
            "'auth': {'type': 'basic', 'username': '****',"
            "'password': '****'",
        ),
    ],
)
def test_password_filter(instr: str, outstr: str):
    assert outstr == obfuscate_passwords(instr)
