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
import json
import os

import pytest
from pytest_lazyfixture import lazy_fixture


##########################################################################################
# run specific test using keyword search feature of pytest, with logical expressions, ex:
# python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping -k "S2 and zarr"
##########################################################################################


@pytest.fixture
def safe_mapping(EMBEDED_TEST_DATA_FOLDER):
    return os.path.join(EMBEDED_TEST_DATA_FOLDER, "test_safe_mapping.json")


@pytest.mark.unit
@pytest.mark.parametrize(
    "mapping_filename",
    [
        lazy_fixture("S01SIWGRD_MAPPING"),
        lazy_fixture("S01SIWOCN_MAPPING"),
        lazy_fixture("S01SSMOCN_MAPPING"),
        lazy_fixture("S02MSIL1C_MAPPING"),
        lazy_fixture("S02MSIL2A_PSD14_MAPPING"),
        lazy_fixture("S02MSIL2A_PSD15_MAPPING"),
        lazy_fixture("S03OLCEFR_MAPPING"),
        lazy_fixture("S03OLCEFR_MAPPING"),
        lazy_fixture("S03OLCLFR_MAPPING"),
        lazy_fixture("S03SLSRBT_MAPPING"),
        lazy_fixture("S3SLSFRP_MAPPING"),
        lazy_fixture("S03SLSLST_MAPPING"),
        lazy_fixture("S03SYNSDR_MAPPING"),
        lazy_fixture("S03ALTL1A_MAPPING"),
        lazy_fixture("S03ALTL2H_MAPPING"),
    ],
)
def test_short_name_conflict(mapping_filename):
    short_names_dict = dict()
    with open(mapping_filename) as f:
        mapping_json = json.load(f)
        for mapping in mapping_json["data_mapping"]:
            if "short_name" not in mapping:
                continue
            assert "target_path" in mapping
            short_name = mapping["short_name"]
            if mapping["short_name"] in short_names_dict:
                assert mapping["target_path"] == short_names_dict[short_name]
            else:
                short_names_dict[short_name] = mapping["target_path"]
