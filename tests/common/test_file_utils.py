import os

import pytest

from eopf.common import file_utils


@pytest.mark.unit
def test_load_json_file(EMBEDED_TEST_DATA_FOLDER):
    file_utils.load_json_file(os.path.join(EMBEDED_TEST_DATA_FOLDER, "trigger.json"))
    with pytest.raises(FileNotFoundError):
        file_utils.load_json_file(os.path.join(EMBEDED_TEST_DATA_FOLDER, "trigger_not.json"))
    with pytest.raises(Exception):
        file_utils.load_json_file(os.path.join(EMBEDED_TEST_DATA_FOLDER, "malformed.json"))
