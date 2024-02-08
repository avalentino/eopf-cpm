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

SAMPLE_OL_1_EFR = "S3A_OL_1_EFR____20200101T101517_20200101T101817_20200102T141102_0179_053_179_2520_LN1_O_NT_002.zip"


@pytest.mark.unit
def test_load_yaml_file(EMBEDED_TEST_DATA_FOLDER):
    trigger_filename = "trigger.yaml"
    filepath = os.path.join(EMBEDED_TEST_DATA_FOLDER, "triggering", trigger_filename)
    file_utils.load_yaml_file(filepath)
    with pytest.raises(FileNotFoundError):
        file_utils.load_yaml_file(os.path.join(EMBEDED_TEST_DATA_FOLDER, "trigger_not.yaml"))
    with pytest.raises(Exception):
        file_utils.load_yaml_file(os.path.join(EMBEDED_TEST_DATA_FOLDER, "malformed.yaml"))


@pytest.mark.unit
def test_load_json_file(EMBEDED_TEST_DATA_FOLDER):
    trigger_filename = "trigger.json"
    filepath = os.path.join(EMBEDED_TEST_DATA_FOLDER, trigger_filename)
    file_utils.load_json_file(filepath)
    with pytest.raises(FileNotFoundError):
        file_utils.load_json_file(os.path.join(EMBEDED_TEST_DATA_FOLDER, "trigger_not.json"))
    with pytest.raises(Exception):
        file_utils.load_json_file(os.path.join(EMBEDED_TEST_DATA_FOLDER, "malformed.json"))


@pytest.mark.unit
def test_file_exists(EMBEDED_TEST_DATA_FOLDER):
    trigger_filename = "trigger.yaml"
    filepath = os.path.join(EMBEDED_TEST_DATA_FOLDER, "triggering", trigger_filename)
    assert file_utils.exists(filepath)
    assert not file_utils.exists(os.path.join(EMBEDED_TEST_DATA_FOLDER, "trigger_not.json"))


@pytest.mark.unit
@pytest.mark.real_s3
def test_file_exists_s3():
    assert file_utils.exists(
        url=f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test.zip",
        **dict(S3_CONFIG_REAL),
    )
    assert not file_utils.exists(
        url=f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test_not_found.zip",
        **dict(S3_CONFIG_REAL),
    )
    assert file_utils.exists(
        url=f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test.zarr",
        **dict(S3_CONFIG_REAL),
    )


@pytest.mark.unit
def test_file_exists_local(EMBEDED_TEST_DATA_FOLDER):
    trigger_filename = "trigger.yaml"
    filepath = os.path.join(EMBEDED_TEST_DATA_FOLDER, "triggering", trigger_filename)
    assert file_utils.exists(filepath)
    assert not file_utils.exists(os.path.join(EMBEDED_TEST_DATA_FOLDER, "trigger_false.json"))


@pytest.mark.unit
@pytest.mark.parametrize(
    "path, exists, isfile, isdir, size, iscompressed",
    [
        ("triggering/trigger.yaml", True, True, False, 0, False),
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
        ("test_product.SAFE.zip", False, True, True, False, 0, False),
        ("dead_product.zip", True, False, False, False, 0, False),
        ("test_product.SAFE", True, True, False, True, 6, False),
        ("dead_product.SAFE", True, False, False, False, 0, False),
        (SAMPLE_OL_1_EFR, True, True, False, True, 30, True),
    ],
    ids=["real_file", "fake_file", "real_dir", "fake_dir", "olci_zip"],
)
def test_any_path_remote(path, auto_zip, exists, isfile, isdir, size, iscompressed):
    """
    Unit test for AnyPath wrapper functions
    """
    protocol = "s3://"

    full_path = os.path.join(protocol, "cpm-input", "cpm", "unit_test_data", path)
    path_obj = file_utils.AnyPath(full_path, auto_open_archives=auto_zip, **S3_CONFIG_REAL)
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

    full_path = os.path.join(protocol, "cpm-input", "cpm", "unit_test_data", SAMPLE_OL_1_EFR)
    path_obj = file_utils.AnyPath(full_path, **S3_CONFIG_REAL)

    results = path_obj.glob("Oa12_*.nc")
    assert len(results) == 1
    assert isinstance(results[0], file_utils.AnyPath)
    assert results[0].path == (
        "S3A_OL_1_EFR____20200101T101517_20200101T101817_20200102T141102_0179_053_179_2520_LN1_O_NT_002.SEN3/"
        "Oa12_radiance.nc"
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    "path, basename",
    [
        ("foo/bar", "bar"),
        ("foo/bar/", "bar"),
        ("foo/some_archive.zip", "some_archive.zip"),
        ("/", "/"),
        (".", "."),
        ("s3://foo/bar", "bar"),
    ],
    ids=["dir", "trailing_slash", "zip", "root", "dot", "s3_dir"],
)
def test_any_path_basename(path, basename):
    """
    Unit test for AnyPath.basename()
    """
    path_obj = file_utils.AnyPath(path)
    assert path_obj.basename() == basename


@pytest.mark.unit
@pytest.mark.parametrize(
    "base, path, relpath",
    [
        ("foo/bar", "foo/bar/file.txt", "file.txt"),
        ("foo", "foo/bar/file.txt", "bar/file.txt"),
        ("/foo/bar", "/foo/bar/file.txt", "file.txt"),
        ("/foo", "/foo/bar/file.txt", "bar/file.txt"),
        ("foo/bar", "foo/other/file.txt", "../other/file.txt"),
    ],
    ids=["ex1", "ex2", "ex3", "ex4", "parent"],
)
def test_any_path_relpath(base, path, relpath):
    """
    Unit test for AnyPath.relpath()
    """
    root = file_utils.AnyPath(base)
    current = file_utils.AnyPath(path)

    assert current.relpath(root) == relpath
