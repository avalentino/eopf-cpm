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
import pytest
import warnings

from eopf.common import history_utils
from eopf.exceptions.errors import ProcessingHistoryError
from eopf.product import EOProduct, EOContainer

TEST_ATTRS = {
    "stac_discovery": {},
    "other_metadata": {},
    "processing_history": {
        "Level-1 Product": [
            {
                "processor": "L1.2 processor",
                "version": "2.2",
                "facility": "ESA-ESRIN",
                "time": "2022-06-14T13:15:43.459284Z",
                "inputs": ["SXX_L1-1.SAFE"],
                "outputs": ["SXX_L1-2.SAFE"],
                "adfs": ["ADF_L1.SAFE"]
            },
            {
                "processor": "L1.1 processor",
                "version": "2.2",
                "facility": "ESA-ESRIN",
                "time": "2022-06-14T13:10:43.459284Z",
                "inputs": ["SXX_L0.SAFE"],
                "outputs": ["SXX_L1-1.SAFE"],
                "adfs": ["ADF_L1.SAFE"]
            }

        ],
        "Level-0 Product": [
            {
                "processor": "L0 processor",
                "version": "2.1",
                "facility": "ESA-ESRIN",
                "time": "2022-06-14T13:03:43.459284Z",
                "inputs": ["sat_data.SAFE"],
                "outputs": ["SXX_L0.SAFE"],
                "adfs": ["ADF_L0.SAFE"]
            }
        ],
    }
}

@pytest.mark.filterwarnings("ignore:")
@pytest.mark.unit
def test_get_history():
    prod_name = "test"
    eop = EOProduct(name=prod_name, attrs=TEST_ATTRS)

    # EOProduct tests
    # test retrieve entire history
    assert history_utils.get_history(eop)[prod_name] == TEST_ATTRS["processing_history"]

    # test retrieve a level
    assert history_utils.get_history(eop, level_id=-1)[prod_name] == TEST_ATTRS["processing_history"]["Level-1 Product"]
    assert history_utils.get_history(eop, level_id="Level-1 Product")[prod_name] ==  \
           TEST_ATTRS["processing_history"]["Level-1 Product"]
    assert history_utils.get_history(eop, level_id="Level-4 Product") is None
    assert history_utils.get_history(eop, level_id=8) is None

    # test retrieve an entry
    assert history_utils.get_history(eop, level_id=-1, entry_id=-1)[prod_name] == \
           TEST_ATTRS["processing_history"]["Level-1 Product"][-1]
    assert history_utils.get_history(eop, level_id=-1, entry_id="L1.2 processor")[prod_name] == \
           TEST_ATTRS["processing_history"]["Level-1 Product"][-1]
    assert history_utils.get_history(eop, level_id=-1, entry_id=-3) is None
    assert history_utils.get_history(eop, level_id=-1, entry_id="L1.7 processor") is None

    # EOContainer tests
    eoc = EOContainer("root")
    eoc["left1"] = EOContainer("left1")
    eoc["left1"]["left2"] = EOContainer("left2")
    eoc["left1"]["left2"]["test"] = eop
    eoc["right1"] = EOContainer("right1")
    eoc["right1"]["test"] = eop
    expected_result = {
        "root/left1/left2/test": TEST_ATTRS["processing_history"],
        "root/right1/test": TEST_ATTRS["processing_history"],
    }
    assert history_utils.get_history(eoc) == expected_result
    expected_result = {
        "root/right1/test": TEST_ATTRS["processing_history"],
    }
    assert history_utils.get_history(eoc, eop_id="right") == expected_result


@pytest.mark.unit
def test_extend_history():

    prod_name = "test"
    eop = EOProduct(name=prod_name, attrs=TEST_ATTRS)

    # test EOProduct
    # test add entry to latest level
    new_l13_entry = {
        "processor": "L1.3 processor",
        "version": "2.2",
        "facility": "ESA-ESRIN",
        "time": "2022-06-14T13:20:43.459284Z",
        "inputs": ["SXX_L1-2.SAFE"],
        "outputs": ["SXX_L1-3.SAFE"],
        "adfs": ["ADF_L1.SAFE"]
    }
    history_utils.extend_history(eop, new_l13_entry)
    assert history_utils.get_history(eop, -1, -1)[prod_name] == new_l13_entry

    # test add entry to a new level
    new_level_name = "Level-2 Product"
    new_l2_entry = {
        "processor": "L2 processor",
        "version": "11.0",
        "facility": "ESA-ESRIN",
        "time": "2022-06-14T13:25:43.459284Z",
        "inputs": ["SXX_L1-3.SAFE"],
        "outputs": ["SXX_L2.SAFE"],
        "adfs": ["ADF_L2A.SAFE", "ADF_L2B.SAFE"]
    }
    history_utils.extend_history(eop, new_l2_entry, new_level_name)
    assert history_utils.get_history(eop, level_id=-1)[prod_name] == [new_l2_entry]

    # test adding an entry to a level that already exists
    with pytest.raises(ProcessingHistoryError):
        # test add entry to a new level
        new_level_name = "Level-2 Product"
        new_l2_entry = {
            "processor": "L2 processor",
            "version": "11.0",
            "facility": "ESA-ESRIN",
            "time": "2022-06-14T13:25:43.459284Z",
            "inputs": ["SXX_L1-3.SAFE"],
            "outputs": ["SXX_L2.SAFE"],
            "adfs": ["ADF_L2A.SAFE", "ADF_L2B.SAFE"]
        }
        history_utils.extend_history(eop, new_l2_entry, new_level_name)
        assert history_utils.get_history(eop, level_id=-1)[prod_name] == [new_l2_entry]

    # test adding an invalid entry, invalid data type
    with pytest.raises(ProcessingHistoryError):
        # test add entry to a new level
        new_level_name = "Level-3 Product"
        new_l2_entry = {
            "processor": "L2 processor",
            "version": 11.0, # must be a str not a float
            "facility": "ESA-ESRIN",
            "time": "2022-06-14T13:25:43.459284Z",
            "inputs": ["SXX_L1-3.SAFE"],
            "outputs": ["SXX_L2.SAFE"],
            "adfs": ["ADF_L2A.SAFE", "ADF_L2B.SAFE"]
        }
        history_utils.extend_history(eop, new_l2_entry, new_level_name)
        assert history_utils.get_history(eop, level_id=-1)[prod_name] == [new_l2_entry]

    # test adding an invalid level name
    with pytest.raises(ProcessingHistoryError):
        # test add entry to a new level
        new_level_name = "Leve-4 Product" # wrong level
        new_l2_entry = {
            "processor": "L2 processor",
            "version": "11.0",
            "facility": "ESA-ESRIN",
            "time": "2022-06-14T13:25:43.459284Z",
            "inputs": ["SXX_L1-3.SAFE"],
            "outputs": ["SXX_L2.SAFE"],
            "adfs": ["ADF_L2A.SAFE", "ADF_L2B.SAFE"]
        }
        history_utils.extend_history(eop, new_l2_entry, new_level_name)
        assert history_utils.get_history(eop, level_id=-1)[prod_name] == [new_l2_entry]

    # test adding an invalid entry, missing mandatory field (time)
    with pytest.raises(ProcessingHistoryError):
        # test add entry to a new level
        new_level_name = "Leve-4 Product" # wrong level
        new_l2_entry = {
            "processor": "L2 processor",
            "version": "11.0",
            "facility": "ESA-ESRIN",
            "inputs": ["SXX_L1-3.SAFE"],
            "outputs": ["SXX_L2.SAFE"],
            "adfs": ["ADF_L2A.SAFE", "ADF_L2B.SAFE"]
        }
        history_utils.extend_history(eop, new_l2_entry, new_level_name)
        assert history_utils.get_history(eop, level_id=-1)[prod_name] == [new_l2_entry]

