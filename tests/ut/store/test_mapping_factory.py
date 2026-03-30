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
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from eopf.common.constants import EOPF_CPM_PATH
from eopf.common.file_utils import load_json_file
from eopf.config import EOConfiguration
from eopf.exceptions.errors import (
    MappingMissingError,
    MappingRegistrationError,
)
from eopf.store.mapping_factory import MAPPING_FILE_PATTERN, EOPFMappingFactory


@pytest.mark.unit
def test_init_default_mappings():
    """Test the registry of the default mappings"""
    mf = EOPFMappingFactory()
    default_mapping_path = EOConfiguration().get("mapping__folder")
    dir_path = Path(EOPF_CPM_PATH) / default_mapping_path
    expected_maps = set(dir_path.glob(MAPPING_FILE_PATTERN))
    mf_maps = {item.path for item in mf.mapping_set}
    assert expected_maps == mf_maps


@pytest.mark.unit
def test_init_dir_mappings(EMBEDED_TEST_DATA_FOLDER_UNIT):
    """Test init with user given directory containing maps"""
    maps_dir = Path(EMBEDED_TEST_DATA_FOLDER_UNIT) / "store" / "mapping_factory" / "test_custom_mappings"
    expected_maps = set(maps_dir.glob(MAPPING_FILE_PATTERN))
    mf = EOPFMappingFactory(mapping_path=maps_dir)
    mf_maps = {item.path for item in mf.mapping_set}
    assert expected_maps == mf_maps


@pytest.mark.unit
def test_init_none_mappings():
    """Test init with no mappings registered"""
    with pytest.raises(FileNotFoundError):
        _ = EOPFMappingFactory(mapping_path=None)


@pytest.mark.unit
def test_init_one_mapping(EMBEDED_TEST_DATA_FOLDER_UNIT):
    """Test init with only one mapping registered"""
    map_path = EMBEDED_TEST_DATA_FOLDER_UNIT / "store" / "mapping_factory" / "test_custom_mappings/map1.json"
    expected_maps = {map_path}
    mf = EOPFMappingFactory(mapping_path=map_path)
    mf_maps = {item.path for item in mf.mapping_set}
    assert expected_maps == mf_maps


@pytest.mark.unit
def test_register_non_existing_dir(EMBEDED_TEST_DATA_FOLDER_UNIT):
    """Test error is raised when trying to register an non existing dir"""
    dir_path = EMBEDED_TEST_DATA_FOLDER_UNIT / "DOES_NOT_EXIST"
    mf = EOPFMappingFactory()
    with pytest.raises(FileNotFoundError):
        mf._register_dir(dir_path)


@pytest.mark.unit
def test_register_non_existing_file(EMBEDED_TEST_DATA_FOLDER_UNIT):
    """Test error is raised when trying to register an non existing file"""
    file_path = EMBEDED_TEST_DATA_FOLDER_UNIT / "DOES_NOT_EXIST.json"
    mf = EOPFMappingFactory()
    with pytest.raises(FileNotFoundError):
        mf._register_file(file_path)


@pytest.mark.unit
def test_register_empty_dir():
    """Test error is raised when trying to register an non existing dir"""
    with TemporaryDirectory() as empty_dir:
        empty_dir_path = Path(empty_dir)
        mf = EOPFMappingFactory()
        with pytest.raises(MappingRegistrationError):
            mf._register_dir(empty_dir_path)


@pytest.mark.unit
def test_register_map_with_no_recognition_section(EMBEDED_TEST_DATA_FOLDER_UNIT):
    """Test error is raised when trying to register a map without recognition section"""
    map_path = EMBEDED_TEST_DATA_FOLDER_UNIT / "store" / "mapping_factory" / "map_without_recognition.json"
    mf = EOPFMappingFactory()
    with pytest.raises(MappingRegistrationError):
        mf._register_file(map_path)


@pytest.mark.unit
def test_register_map_with_no_recognition_methods(EMBEDED_TEST_DATA_FOLDER_UNIT):
    """Test error is raised when trying to register a map that does not have any recognition methods"""
    map_path = EMBEDED_TEST_DATA_FOLDER_UNIT / "store" / "mapping_factory" / "map_without_recognition_methods.json"
    mf = EOPFMappingFactory()
    with pytest.raises(MappingRegistrationError):
        mf._register_file(map_path)


@pytest.mark.unit
@pytest.mark.parametrize(
    "product_path, mapping_path",
    [
        (
                "S3_OL_1_ZIP_unit",
                "S03OLCEFR_MAPPING",
        ),
    ],
    indirect=["product_path", "mapping_path"],
)
def test_get_mapping(product_path: str, mapping_path: str):
    """Test get valid mapping"""

    mf = EOPFMappingFactory()
    expected_mapping = load_json_file(mapping_path)
    mf_mapping = mf.get_mapping(product_path)
    assert expected_mapping == mf_mapping


@pytest.mark.unit
def test_get_missing_mapping():
    """Test mapping missing"""

    mf = EOPFMappingFactory()
    with pytest.raises(MappingMissingError):
        _ = mf.get_mapping("DOES_NOT_EXIST")
