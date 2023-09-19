import os

import pytest

from eopf.accessor.filename_to_variable import FilenameToVariableAccessor
from eopf.product import EOGroup


@pytest.mark.unit
def test_filename_to_variable(EMBEDED_TEST_DATA_FOLDER: str):
    accessor = FilenameToVariableAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "FixedMemMap_s1a-ew-raw-s-hh-20230103t225516-20230103t225554-046625-059698-annot.dat",
        ),
    )
    accessor.open()
    # TODO : assert accessor[""]
    assert accessor.is_variable("")
    assert not accessor.is_group("")
    assert len(accessor) == 0
    with pytest.raises(NotImplementedError):
        accessor[""] = EOGroup()

    accessor.close()
