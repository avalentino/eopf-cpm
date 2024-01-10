import os

import pytest

from eopf.common import file_utils
from tests.data_retrieval import (
    S3_CONFIG_REAL,
    S3_TEST_DATA_PATH,
    S3_TEST_DATA_PROTOCOL,
)


@pytest.mark.unit
def test_load_json_file(EMBEDED_TEST_DATA_FOLDER):
    trigger_filename = "trigger.json"
    filepath = os.path.join(EMBEDED_TEST_DATA_FOLDER, "triggering", trigger_filename)
    file_utils.load_json_file(filepath)
    with pytest.raises(FileNotFoundError):
        file_utils.load_json_file(os.path.join(EMBEDED_TEST_DATA_FOLDER, "trigger_not.json"))
    with pytest.raises(Exception):
        file_utils.load_json_file(os.path.join(EMBEDED_TEST_DATA_FOLDER, "malformed.json"))


@pytest.mark.unit
def test_file_exists(EMBEDED_TEST_DATA_FOLDER):
    trigger_filename = "trigger.json"
    filepath = os.path.join(EMBEDED_TEST_DATA_FOLDER, "triggering", trigger_filename)
    assert file_utils.exists(filepath)
    assert not file_utils.exists(os.path.join(EMBEDED_TEST_DATA_FOLDER, "trigger_not.json"))


@pytest.mark.unit
@pytest.mark.real_s3
def test_file_exists_s3():
    assert file_utils.exists(
        url=f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test.zip", **dict(S3_CONFIG_REAL)
    )
    assert not file_utils.exists(
        url=f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test_not_found.zip",
        **dict(S3_CONFIG_REAL),
    )
    assert file_utils.exists(
        url=f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test.zarr", **dict(S3_CONFIG_REAL)
    )


@pytest.mark.unit
def test_file_exists_local(EMBEDED_TEST_DATA_FOLDER):
    trigger_filename = "trigger.json"
    filepath = os.path.join(EMBEDED_TEST_DATA_FOLDER, "triggering", trigger_filename)
    assert file_utils.exists(filepath)
    assert not file_utils.exists(os.path.join(EMBEDED_TEST_DATA_FOLDER, "trigger_false.json"))


@pytest.mark.unit
@pytest.mark.parametrize(
    "path, exists, isfile, isdir, size",
    [
        ("triggering/trigger.json", True, True, False, 0),
        ("trigger_not.json", False, False, False, 0),
        ("triggering", True, False, True, 1),
        ("triggggggggering", False, False, False, 0),
        ("OLCI_COG_light", True, False, True, 3),
    ],
    ids=["real_file", "fake_file", "real_dir", "fake_dir", "olci_dir"],
)
def test_any_path_local(EMBEDED_TEST_DATA_FOLDER, path, exists, isfile, isdir, size):
    """
    Unit test for AnyPath wrapper functions
    """

    full_path = os.path.join(EMBEDED_TEST_DATA_FOLDER, path)
    path_obj = file_utils.AnyPath(full_path)
    assert path_obj.exists() == exists
    assert path_obj.isfile() == isfile
    assert path_obj.isdir() == isdir
    assert len(path_obj) == size

    ls_out = path_obj.ls()
    assert len(ls_out) == size
    for item in ls_out:
        assert isinstance(item, file_utils.AnyPath)
