import os

import pytest

from eopf.accessor.filename_to_variable import (
    FilenameToVariableAccessor,
    PathToAttrAccessor,
)
from eopf.exceptions import AccessorNotOpenError
from eopf.exceptions.errors import AccessorInvalidRequestError
from eopf.product import EOGroup


@pytest.mark.unit
def test_filename_to_variable(EMBEDED_TEST_DATA_FOLDER: str):
    accessor = FilenameToVariableAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
        ),
    )
    try:
        accessor.open()
        # TODO : assert accessor[""]
        assert accessor.is_variable("")
        assert not accessor.is_group("")
        assert len(accessor) == 0
        with pytest.raises(NotImplementedError):
            accessor[""] = EOGroup()

    finally:
        accessor.close()


@pytest.mark.unit
def test_path_to_attr(EMBEDED_TEST_DATA_FOLDER: str):
    accessor = PathToAttrAccessor(
        os.path.join(EMBEDED_TEST_DATA_FOLDER, "filename_to_variable", "path_to_attr", "DATASTRIP", "filename.xml"),
    )
    accessor.open()
    try:
        print(str(accessor[""].attrs))
        assert accessor[""].attrs["datastrip"] == "filename.xml"
        assert accessor.is_variable("")
        assert not accessor.is_group("")
        assert len(accessor) == 0
        for g in accessor.iter(""):
            print(g)
        accessor.write_attrs("", {})
        with pytest.raises(NotImplementedError):
            accessor[""] = EOGroup()
        with pytest.raises(NotImplementedError):
            del accessor[""]
    finally:
        accessor.close()


@pytest.mark.unit
def test_path_to_attr_errors():
    accessor = PathToAttrAccessor(
        os.path.join("DATASTRIP", "filename.xml"),
    )

    with pytest.raises(AccessorNotOpenError):
        accessor[""]
    accessor.open()
    with pytest.raises(FileNotFoundError):
        accessor[""]
    with pytest.raises(AccessorInvalidRequestError):
        accessor["truc"]
