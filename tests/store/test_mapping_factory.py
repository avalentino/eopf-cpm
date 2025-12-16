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
from tempfile import TemporaryDirectory

import pytest
from pytest_lazyfixture import lazy_fixture

from eopf.common.constants import EOPF_CPM_PATH, EOPF_CPM_TESTS_PATH
from eopf.common.file_utils import AnyPath, load_json_file
from eopf.config import EOConfiguration
from eopf.exceptions.errors import (
    MappingMissingError,
    MappingRegistrationError,
)
from eopf.store.mapping_factory import MAPPING_FILE_PATTERN, EOPFMappingFactory

TEST_DATA_FOLDER = AnyPath(EOPF_CPM_TESTS_PATH) / "data/store/mapping_factory"


@pytest.mark.unit
def test_init_default_mappings():
    """Test the registry of the default mappings"""
    mf = EOPFMappingFactory()
    default_mapping_path = EOConfiguration().get("mapping__folder")
    dir_path = AnyPath(EOPF_CPM_PATH) / default_mapping_path
    expected_maps = set(dir_path.glob(MAPPING_FILE_PATTERN))
    mf_maps = {item.path for item in mf.mapping_set}
    assert expected_maps == mf_maps


@pytest.mark.unit
def test_init_dir_mappings():
    """Test init with user given directory containing maps"""
    maps_dir = TEST_DATA_FOLDER / "test_custom_mappings"
    expected_maps = set(maps_dir.glob(MAPPING_FILE_PATTERN))
    mf = EOPFMappingFactory(mapping_path=maps_dir)
    mf_maps = {item.path for item in mf.mapping_set}
    assert expected_maps == mf_maps


@pytest.mark.unit
def test_init_none_mappings():
    """Test init with no mappings registered"""
    expected_maps = set()
    mf = EOPFMappingFactory(mapping_path=None)
    mf_maps = mf.mapping_set
    assert expected_maps == mf_maps


@pytest.mark.unit
def test_init_one_mapping():
    """Test init with only one mapping registered"""
    map_path = TEST_DATA_FOLDER / "test_custom_mappings/map1.json"
    expected_maps = set([map_path])
    mf = EOPFMappingFactory(mapping_path=map_path)
    mf_maps = {item.path for item in mf.mapping_set}
    assert expected_maps == mf_maps


@pytest.mark.unit
def test_register_non_existing_dir():
    """Test error is raised when trying to register an non existing dir"""
    dir_path = TEST_DATA_FOLDER / "DOES_NOT_EXIST"
    mf = EOPFMappingFactory(mapping_path=None)
    with pytest.raises(FileNotFoundError):
        mf._register_dir(dir_path)


@pytest.mark.unit
def test_register_non_existing_file():
    """Test error is raised when trying to register an non existing file"""
    file_path = TEST_DATA_FOLDER / "DOES_NOT_EXIST.json"
    mf = EOPFMappingFactory(mapping_path=None)
    with pytest.raises(FileNotFoundError):
        mf._register_file(file_path)


@pytest.mark.unit
def test_register_empty_dir():
    """Test error is raised when trying to register an non existing dir"""
    with TemporaryDirectory() as empty_dir:
        empty_dir_path = AnyPath.cast(empty_dir)
        mf = EOPFMappingFactory(mapping_path=None)
        with pytest.raises(MappingRegistrationError):
            mf._register_dir(empty_dir_path)


@pytest.mark.unit
def test_register_map_with_no_recognition_section():
    """Test error is raised when trying to register a map without recognition section"""
    map_path = TEST_DATA_FOLDER / "map_without_recognition.json"
    mf = EOPFMappingFactory(mapping_path=None)
    with pytest.raises(MappingRegistrationError):
        mf._register_file(map_path)


@pytest.mark.unit
def test_register_map_with_no_recognition_methods():
    """Test error is raised when trying to register a map that does not have any recognition methods"""
    map_path = TEST_DATA_FOLDER / "map_without_recognition_methods.json"
    mf = EOPFMappingFactory(mapping_path=None)
    with pytest.raises(MappingRegistrationError):
        mf._register_file(map_path)


@pytest.mark.unit
@pytest.mark.parametrize(
    "product_path, mapping_path",
    [
        (
            lazy_fixture("S3_OL_1_ZIP"),
            lazy_fixture("S03OLCEFR_MAPPING"),
        ),
    ],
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
