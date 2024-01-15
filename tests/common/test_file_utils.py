import json
import os
import os.path as osp
import shutil

import pytest

from eopf.common import file_utils
from tests.data_retrieval import (
    S3_CONFIG_REAL,
    S3_TEST_DATA_PATH,
    S3_TEST_DATA_PROTOCOL,
)

EOPF_COMMON_CONFIG = {
    "endpoint_url": "https://s3.sbg.perf.cloud.ovh.net",
    "client_kwargs": {
        "region_name": "sbg",
    },
    "config_kwargs": {"signature_version": "s3v4"},
    "key": os.environ.get("S3_EOPF_COMMON_KEY"),
    "secret": os.environ.get("S3_EOPF_COMMON_SECRET"),
}
EOPF_COMMON_BUCKET = "common"

SAMPLE_FRO = (
    "S3AOLCIdataset/"
    "S3A_AX___FRO_AX_20220510T000000_20220520T000000_20220513T065145___________________EUM_O_AL_001.SEN3.zip"
)
SAMPLE_OL_0_EFR = (
    "S3AOLCIdataset/"
    "S3A_OL_0_EFR____20220513T003504_20220513T003704_20220513T021703_0119_085_159______PS1_O_NR_002.SEN3.zip"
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
    "path, exists, isfile, isdir, size, iscompressed",
    [
        ("triggering/trigger.json", True, True, False, 0, False),
        ("trigger_not.json", False, False, False, 0, False),
        ("triggering", True, False, True, 1, False),
        ("triggggggggering", False, False, False, 0, False),
        ("OLCI_COG_light", True, False, True, 3, False),
        ("OLCI_COG_light.zip", True, False, True, 3, True),
    ],
    ids=["real_file", "fake_file", "real_dir", "fake_dir", "olci_dir", "olci_zip"],
)
def test_any_path_local(EMBEDED_TEST_DATA_FOLDER, path, exists, isfile, isdir, size, iscompressed):
    """
    Unit test for AnyPath wrapper functions
    """

    full_path = os.path.join(EMBEDED_TEST_DATA_FOLDER, path)
    path_obj = file_utils.AnyPath(full_path)
    assert path_obj.exists() == exists
    assert path_obj.isfile() == isfile
    assert path_obj.isdir() == isdir
    assert len(path_obj) == size
    assert path_obj.sep == "/"
    assert path_obj.iscompressed() == iscompressed

    ls_out = path_obj.ls()
    assert len(ls_out) == size
    for item in ls_out:
        assert isinstance(item, file_utils.AnyPath)


@pytest.mark.unit
def test_any_path_explore(EMBEDED_TEST_DATA_FOLDER):
    """
    Unit test for directory and archive exploration with AnyPath
    """

    # Directory
    full_path = os.path.join(EMBEDED_TEST_DATA_FOLDER, "OLCI_COG_light")
    path_obj = file_utils.AnyPath(full_path)

    child_obj = path_obj.ls()
    assert len(child_obj) == 3

    root_path = osp.join(osp.abspath(EMBEDED_TEST_DATA_FOLDER), "OLCI_COG_light")
    content = []
    for item in child_obj:
        assert osp.dirname(str(item)) == root_path
        content.append(osp.basename(osp.realpath(str(item))))

    # Zip archive
    full_path = os.path.join(EMBEDED_TEST_DATA_FOLDER, "OLCI_COG_light.zip")
    path_obj = file_utils.AnyPath(full_path)

    child_obj = path_obj.ls()
    assert len(child_obj) == 3

    content_zip = []
    for item in child_obj:
        content_zip.append(osp.basename(osp.realpath(str(item))))

    assert sorted(content) == sorted(content_zip)


@pytest.mark.unit
def test_any_path_mkdir(OUTPUT_DIR):
    """
    Unit test for AnyPath.mkdir()
    """

    # Directory
    full_path = os.path.join(OUTPUT_DIR, "test_any_path_mkdir")
    if os.path.isdir(full_path):
        shutil.rmtree(full_path)

    # instanciate AnyPath object
    path_obj = file_utils.AnyPath(full_path)
    assert not path_obj.exists()

    # Create folder, verify it exists
    path_obj.mkdir()
    assert path_obj.isdir()

    # Add 2 sub-folders to current path, and make directories
    child_obj = path_obj / "some" / "subfolder"

    # mkdir should create all folders
    child_obj.mkdir()
    assert child_obj.isdir()

    # mkdir(exist_ok=False) should raise an exception
    with pytest.raises(FileExistsError):
        child_obj.mkdir()

    # mkdir(exist_ok=True) should not raise an exception
    child_obj.mkdir(exist_ok=True)


@pytest.mark.unit
def test_any_path_find(EMBEDED_TEST_DATA_FOLDER):
    """
    Unit test for AnyPath.find()
    """

    # Directory
    full_path = osp.realpath(osp.join(EMBEDED_TEST_DATA_FOLDER, "OLCI_COG_light"))
    path_obj = file_utils.AnyPath(full_path) / "coordinates"

    results = path_obj.find()
    assert len(results) == 5
    assert isinstance(results[0], file_utils.AnyPath)
    results_str = sorted([str(item) for item in results])
    ref_str = [
        osp.join("coordinates", "orphans", "detector_index.nc"),
        osp.join("coordinates", "orphans", "latitude.nc"),
        osp.join("coordinates", "orphans", "longitude.nc"),
        osp.join("coordinates", "tiepoint_grid", "latitude.nc"),
        osp.join("coordinates", "tiepoint_grid", "longitude.nc"),
    ]
    for item, ref in zip(results_str, ref_str):
        assert item == full_path + "/" + ref

    # Dir with regex
    results = path_obj.find(regex="[a-z]+/.*tude\\.nc")
    assert len(results) == 2
    results_str = sorted([str(item) for item in results])
    ref_regex_str = [
        osp.join("coordinates", "orphans", "latitude.nc"),
        osp.join("coordinates", "orphans", "longitude.nc"),
    ]
    for item, ref in zip(results_str, ref_regex_str):
        assert item == full_path + "/" + ref

    # Zip archive
    full_path = osp.join(EMBEDED_TEST_DATA_FOLDER, "OLCI_COG_light.zip")
    path_obj = file_utils.AnyPath(full_path) / "coordinates"

    results = path_obj.find()
    assert len(results) == 5
    assert isinstance(results[0], file_utils.AnyPath)
    results_str = sorted([str(item) for item in results])

    for item, ref in zip(results_str, ref_str):
        assert item == "OLCI_COG_light/" + ref

    # Zip with regex
    results = path_obj.find(regex="[a-z]+/.*tude\\.nc")
    assert len(results) == 2
    results_str = sorted([str(item) for item in results])
    for item, ref in zip(results_str, ref_regex_str):
        assert item == "OLCI_COG_light/" + ref


@pytest.mark.unit
def test_any_path_glob(EMBEDED_TEST_DATA_FOLDER):
    """
    Unit test for AnyPath.glob()
    """

    # Directory
    full_path = osp.realpath(osp.join(EMBEDED_TEST_DATA_FOLDER, "OLCI_COG_light"))
    path_obj = file_utils.AnyPath(full_path)

    results = path_obj.glob("**/longitude.nc")
    assert len(results) == 2
    assert isinstance(results[0], file_utils.AnyPath)
    results_str = sorted([str(item) for item in results])
    ref_str = [
        osp.join("coordinates", "orphans", "longitude.nc"),
        osp.join("coordinates", "tiepoint_grid", "longitude.nc"),
    ]
    for item, ref in zip(results_str, ref_str):
        assert item == full_path + "/" + ref

    # Zip archive
    full_path = osp.join(EMBEDED_TEST_DATA_FOLDER, "OLCI_COG_light.zip")
    path_obj = file_utils.AnyPath(full_path)
    results = path_obj.glob("**/longitude.nc")
    assert len(results) == 2
    assert isinstance(results[0], file_utils.AnyPath)
    results_str = sorted([str(item) for item in results])
    for item, ref in zip(results_str, ref_str):
        assert item == "OLCI_COG_light/" + ref


@pytest.mark.unit
def test_any_path_open(EMBEDED_TEST_DATA_FOLDER):
    """
    Unit test for AnyPath.open()
    """

    # Directory
    full_path = osp.realpath(osp.join(EMBEDED_TEST_DATA_FOLDER, "OLCI_COG_light", "attrs.json"))
    path_obj = file_utils.AnyPath(full_path)

    with path_obj.open() as file_obj:
        data = json.load(file_obj)

    with open(full_path, "r", encoding="utf-8") as file_obj:
        ref_data = json.load(file_obj)

    assert data == ref_data

    # Zip archive
    full_path = osp.join(EMBEDED_TEST_DATA_FOLDER, "OLCI_COG_light.zip")
    path_obj = file_utils.AnyPath(full_path) / "attrs.json"
    with path_obj.open() as file_obj:
        data = json.load(file_obj)

    assert data == ref_data


@pytest.mark.unit
def test_any_path_cat(EMBEDED_TEST_DATA_FOLDER):
    """
    Unit test for AnyPath.cat()
    """

    # Directory
    full_path = osp.realpath(osp.join(EMBEDED_TEST_DATA_FOLDER, "OLCI_COG_light", "attrs.json"))
    path_obj = file_utils.AnyPath(full_path)

    data = path_obj.cat()

    with open(full_path, "rb") as file_obj:
        ref_data = file_obj.read()

    assert data == ref_data

    # Zip archive
    full_path = osp.join(EMBEDED_TEST_DATA_FOLDER, "OLCI_COG_light.zip")
    path_obj = file_utils.AnyPath(full_path) / "attrs.json"
    data = path_obj.cat()

    ref_data = ref_data.rstrip(b"\n")

    assert data == ref_data


@pytest.mark.unit
@pytest.mark.real_s3
@pytest.mark.parametrize(
    "path, auto_zip, exists, isfile, isdir, size, iscompressed",
    [
        (SAMPLE_FRO, False, True, True, False, 0, False),
        ("S3AOLCIdataset/foo.txt", True, False, False, False, 0, False),
        ("S3AOLCIdataset", True, True, False, True, 40, False),
        ("S3000Bdataset", True, False, False, False, 0, False),
        (SAMPLE_OL_0_EFR, True, True, False, True, 5, True),
    ],
    ids=["real_file", "fake_file", "real_dir", "fake_dir", "olci_zip"],
)
def test_any_path_remote(path, auto_zip, exists, isfile, isdir, size, iscompressed):
    """
    Unit test for AnyPath wrapper functions
    """
    protocol = "s3://"

    full_path = os.path.join(protocol, EOPF_COMMON_BUCKET, path)
    path_obj = file_utils.AnyPath(full_path, auto_open_archives=auto_zip, **EOPF_COMMON_CONFIG)
    assert path_obj.exists() == exists
    assert path_obj.isfile() == isfile
    assert path_obj.isdir() == isdir
    assert len(path_obj) == size
    assert path_obj.sep == "/"
    assert path_obj.iscompressed() == iscompressed

    ls_out = path_obj.ls()
    assert len(ls_out) == size
    for item in ls_out:
        assert isinstance(item, file_utils.AnyPath)


@pytest.mark.unit
@pytest.mark.real_s3
def test_any_path_glob_remote():
    """
    Unit test for AnyPath.glob() on remote filesystem
    """

    protocol = "s3://"

    full_path = os.path.join(protocol, EOPF_COMMON_BUCKET, SAMPLE_FRO)
    path_obj = file_utils.AnyPath(full_path, **EOPF_COMMON_CONFIG)

    results = path_obj.glob("*ORBRES*.EOF")
    assert len(results) == 1
    assert isinstance(results[0], file_utils.AnyPath)
    assert results[0].path == (
        "S3A_AX___FRO_AX_20220510T000000_20220520T000000_20220513T065145___________________EUM_O_AL_001.SEN3/"
        "S3A_OPER_MPL_ORBRES_20220510T000000_20220520T000000_0001.EOF"
    )
