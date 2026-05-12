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
import os.path as osp
import platform
import shutil
from pathlib import Path

import pytest
import zarr
from aiohttp import BasicAuth
from kerchunk import hdf

from eopf.common.file_utils import (
    AnyPath,
    any_matching_file_contains_pattern,
    file_md5,
    format_s3_cloud_config,
    load_json_file,
    load_yaml_file,
    replace_text_in_json,
)
from eopf.common.functions_utils import change_working_dir, is_serializable
from eopf.common.temp_utils import EOLocalTemporaryFolder
from eopf.common.yaml_codecs import register_yaml_codecs
from eopf.exceptions import MissingConfigurationParameterError

SAMPLE_OL_1_EFR = (
    "S3A_OL_1_EFR____20231011T123858_20231011T124158_20231011T143747_0179_104_209_2160_PS1_O_NR_003.SEN3.zip"
)
SAMPLE_LEGACY_NOISE = """
<noise>
  <noiseVectorList count="1">
    <noiseVector>
      <noiseLut count="2">2.654077e+02 2.630001e+02
      </noiseLut>
    </noiseVector>
  </noiseVectorList>
</noise>
"""
SAMPLE_NOISE = """
<noise>
  <noiseRangeVectorList count="1">
    <noiseRangeVector>
      <noiseRangeLut count="2">2.654077e+02 2.630001e+02
      </noiseRangeLut>
    </noiseRangeVector>
  </noiseRangeVectorList>
</noise>
"""


@pytest.fixture
def embedbed_test_data_folder_str(EMBEDED_TEST_DATA_FOLDER_UNIT):
    return str(EMBEDED_TEST_DATA_FOLDER_UNIT)


@pytest.mark.unit
def test_load_yaml_file(embedbed_test_data_folder_str):
    trigger_filename = "trigger.yaml"
    filepath = os.path.join(embedbed_test_data_folder_str, "triggering", trigger_filename)
    load_yaml_file(filepath)
    with pytest.raises(FileNotFoundError):
        load_yaml_file(os.path.join(embedbed_test_data_folder_str, "trigger_not.yaml"))
    with pytest.raises(Exception):
        load_yaml_file(os.path.join(embedbed_test_data_folder_str, "fileutils", "malformed.yaml"))


@pytest.mark.unit
def test_load_yaml_file_supports_aiohttp_basic_auth_codec(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    register_yaml_codecs()
    monkeypatch.setenv("BASIC_AUTH_TOKEN", "test-token")
    payload_file = tmp_path / "payload.yaml"
    payload_file.write_text(
        "\n".join(
            [
                "storage_options:",
                "  client_kwargs:",
                "    trust_env: true",
                "    auth: !BasicAuth",
                "      login: ignored",
                "      token: $BASIC_AUTH_TOKEN",
            ],
        ),
        encoding="utf-8",
    )

    payload = load_yaml_file(payload_file)

    auth = payload["storage_options"]["client_kwargs"]["auth"]
    assert isinstance(auth, BasicAuth)
    assert auth.login == "ignored"
    assert auth.password == "test-token"


@pytest.mark.unit
def test_load_json_file(embedbed_test_data_folder_str):
    trigger_filename = "trigger.json"
    filepath = os.path.join(embedbed_test_data_folder_str, "triggering", trigger_filename)
    load_json_file(filepath)
    with pytest.raises(FileNotFoundError):
        load_json_file(os.path.join(embedbed_test_data_folder_str, "trigger_not.json"))
    with pytest.raises(Exception):
        load_json_file(os.path.join(embedbed_test_data_folder_str, "fileutils", "malformed.json"))


@pytest.mark.unit
def test_file_exists(embedbed_test_data_folder_str):
    trigger_filename = "trigger.yaml"
    path_obj = AnyPath(os.path.join(embedbed_test_data_folder_str, "triggering", trigger_filename))
    assert path_obj.exists()
    path_obj = AnyPath(os.path.join(embedbed_test_data_folder_str, "trigger_not.json"))
    assert not path_obj.exists()


@pytest.mark.parametrize(
    "suffix, result",
    [
        ("olci_zarr_test.zip", True),
        ("olci_zarr_test_not_found.zip", False),
        ("olci_zarr_test.zarr", True),
    ],
    ids=["real_file", "fake_file", "real_dir"],
)
def test_file_exists_s3(
    suffix: str,
    result: bool,
    s3_test_data: tuple[str | None, str],
    s3_config_real: dict,
):
    protocol, base_path = s3_test_data

    if suffix.endswith(".zip"):
        url = f"zip::{protocol}://{base_path}/{suffix}"
    else:
        url = f"{protocol}://{base_path}/{suffix}"

    path_obj = AnyPath(url, **s3_config_real)
    assert path_obj.exists() == result


@pytest.mark.unit
@pytest.mark.real_s3
@pytest.mark.parametrize(
    "suffix, is_zip, result",
    [
        ("olci_zarr_test.zip", True, True),
        ("olci_zarr_test.zarr", False, True),
    ],
    ids=["real_file", "real_dir"],
)
def test_any_path_get_s3(
    suffix: str,
    is_zip: bool,
    result: bool,
    s3_test_data: tuple[str | None, str],
    s3_config_real: dict,
) -> None:
    protocol, base_path = s3_test_data

    if protocol is None:
        raise RuntimeError("S3_TEST_DATA_FOLDER must include a protocol")

    url = f"zip::{protocol}://{base_path}/{suffix}" if is_zip else f"{protocol}://{base_path}/{suffix}"

    EOLocalTemporaryFolder.clear(gc_collect=True)
    path_obj = AnyPath(url, **s3_config_real)
    local_path = path_obj.get(recursive=True)

    assert local_path.exists() is result

    local_tmp: AnyPath = EOLocalTemporaryFolder().get()
    local_tmp.rm(recursive=True)

    with pytest.raises(RuntimeError):
        path_obj.get(recursive=True)

    EOLocalTemporaryFolder.clear(gc_collect=True)


@pytest.mark.unit
@pytest.mark.parametrize(
    "prefix, path, exists, isfile, isdir, size, iscompressed, protocol",
    [
        ("", "triggering/trigger.yaml", True, True, False, 0, False, "local"),
        ("", "trigger_not.json", False, False, False, 0, False, "local"),
        ("", "fileutils", True, False, True, 4, False, "local"),
        ("", "triggggggggering", False, False, False, 0, False, "local"),
        ("", "OLCI_COG_light", True, False, True, 3, False, "local"),
        ("", "fileutils/OLCI_COG_light.zip", True, False, True, 3, True, "zip"),
        ("zip::", "fileutils/OLCI_COG_light.zip", True, False, True, 3, True, "zip"),
    ],
    ids=["real_file", "fake_file", "real_dir", "fake_dir", "olci_dir", "olci_zip", "olci_zip_alt"],
)
def test_any_path_local(
    embedbed_test_data_folder_str,
    prefix,
    path,
    exists,
    isfile,
    isdir,
    size,
    iscompressed,
    protocol,
):
    """
    Unit test for AnyPath wrapper functions
    """

    full_path = prefix + os.path.join(embedbed_test_data_folder_str, path)
    path_obj = AnyPath(full_path)
    assert path_obj.exists() == exists
    assert path_obj.isfile() == isfile
    assert path_obj.isdir() == isdir
    assert len(path_obj) == size
    assert path_obj.sep == "/"
    assert path_obj.is_archive_candidate() == iscompressed
    assert path_obj.protocol == protocol

    ls_out = path_obj.ls()
    assert len(ls_out) == size
    for item in ls_out:
        assert isinstance(item, AnyPath)


@pytest.mark.unit
def test_any_path_explore(embedbed_test_data_folder_str):
    """
    Unit test for directory and archive exploration with AnyPath
    """

    # Directory
    full_path = os.path.join(embedbed_test_data_folder_str, "OLCI_COG_light")
    path_obj = AnyPath(full_path)

    child_obj = path_obj.ls()
    assert len(child_obj) == 3

    root_path = osp.join(osp.abspath(embedbed_test_data_folder_str), "OLCI_COG_light")
    content = []
    for item in child_obj:
        assert os.path.normpath(osp.dirname(str(item))) == os.path.normpath(root_path)
        content.append(osp.basename(osp.realpath(str(item))))

    # Zip archive
    full_path = os.path.join(embedbed_test_data_folder_str, "fileutils", "OLCI_COG_light.zip")
    path_obj = AnyPath(full_path)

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
    path_obj = AnyPath(full_path)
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
def test_any_path_find(embedbed_test_data_folder_str):
    """
    Unit test for AnyPath.find()
    """

    # Directory
    full_path = osp.realpath(osp.join(embedbed_test_data_folder_str, "OLCI_COG_light"))
    path_obj = AnyPath(full_path) / "coordinates"

    results = path_obj.find()
    assert len(results) == 5
    assert isinstance(results[0], AnyPath)
    results_str = sorted([str(item) for item in results])
    ref_str = [
        osp.join("coordinates", "orphans", "detector_index.nc"),
        osp.join("coordinates", "orphans", "latitude.nc"),
        osp.join("coordinates", "orphans", "longitude.nc"),
        osp.join("coordinates", "tiepoint_grid", "latitude.nc"),
        osp.join("coordinates", "tiepoint_grid", "longitude.nc"),
    ]
    for item, ref in zip(results_str, ref_str):
        assert os.path.normpath(item) == os.path.normpath(full_path + "/" + ref)

    # Dir with regex
    results = path_obj.find(regex="[a-z]+/.*tude.nc")
    assert len(results) == 2
    results_str = sorted([str(item) for item in results])
    ref_regex_str = [
        osp.join("coordinates", "orphans", "latitude.nc"),
        osp.join("coordinates", "orphans", "longitude.nc"),
    ]
    for item, ref in zip(results_str, ref_regex_str):
        assert os.path.normpath(item) == os.path.normpath(full_path + "/" + ref)

    # Zip archive
    full_path = osp.join(embedbed_test_data_folder_str, "fileutils", "OLCI_COG_light.zip")
    path_obj = AnyPath(full_path) / "coordinates"

    results = path_obj.find()
    assert len(results) == 5
    assert isinstance(results[0], AnyPath)
    results_str = sorted([str(item) for item in results])

    for item, ref in zip(results_str, ref_str):
        assert os.path.normpath(item) == os.path.normpath("OLCI_COG_light/" + ref)

    # Zip with regex
    results = path_obj.find(regex="[a-z]+/.*tude\\.nc")
    assert len(results) == 2
    results_str = sorted([str(item) for item in results])
    for item, ref in zip(results_str, ref_regex_str):
        assert os.path.normpath(item) == os.path.normpath("OLCI_COG_light/" + ref)


@pytest.mark.unit
def test_any_path_find_dot_in_path(embedbed_test_data_folder_str):
    # Directory
    full_path = embedbed_test_data_folder_str + "/./" + "OLCI_COG_light"
    path_obj = AnyPath.cast(full_path)

    assert len(path_obj.find(".*.nc")) != 0


@pytest.mark.unit
def test_any_path_find_relative(embedbed_test_data_folder_str):
    with change_working_dir(embedbed_test_data_folder_str):
        # Directory
        full_path = "./" + "OLCI_COG_light"
        path_obj = AnyPath(full_path)
        assert len(path_obj.find(".*.nc")) != 0


@pytest.mark.unit
def test_any_path_glob(embedbed_test_data_folder_str):
    """
    Unit test for AnyPath.glob()
    """

    # Directory
    full_path = osp.realpath(osp.join(embedbed_test_data_folder_str, "OLCI_COG_light"))
    path_obj = AnyPath(full_path)

    results = path_obj.glob("**/longitude.nc")
    assert len(results) == 2
    assert isinstance(results[0], AnyPath)
    results_str = sorted([str(item) for item in results])
    ref_str = [
        osp.join("coordinates", "orphans", "longitude.nc"),
        osp.join("coordinates", "tiepoint_grid", "longitude.nc"),
    ]
    for item, ref in zip(results_str, ref_str):
        assert os.path.normpath(item) == os.path.normpath(full_path + "/" + ref)

    # Zip archive
    full_path = osp.join(embedbed_test_data_folder_str, "fileutils", "OLCI_COG_light.zip")
    path_obj = AnyPath(full_path)
    results = path_obj.glob("**/longitude.nc")
    assert len(results) == 2
    assert isinstance(results[0], AnyPath)
    results_str = sorted([str(item) for item in results])
    for item, ref in zip(results_str, ref_str):
        assert os.path.normpath(item) == os.path.normpath("OLCI_COG_light/" + ref)


@pytest.mark.unit
def test_any_path_glob_zips(embedbed_test_data_folder_str):
    """
    Unit test for AnyPath.glob()
    """

    # zips in folder
    full_path = osp.realpath(osp.join(embedbed_test_data_folder_str, "zips"))
    path_obj = AnyPath(full_path)

    results = path_obj.glob("*")
    assert len(results) == 2
    assert isinstance(results[0], AnyPath)
    assert isinstance(results[0].parent, AnyPath)
    assert results[0].protocol == "zip"

    results_str = sorted([str(item) for item in results])
    ref_str = [
        osp.join("test2.txt"),
        osp.join("try.txt"),
    ]
    for item, ref in zip(results_str, ref_str):
        assert os.path.normpath(item) == os.path.normpath(ref)


@pytest.mark.unit
@pytest.mark.parametrize(
    "base, rhs, expected",
    [
        ("a", "b", "a/b"),
        ("a/", "b", "a/b"),
        ("a", "b/", "a/b/"),
        ("a/", "b/", "a/b/"),
        ("/a", "b", "/a/b"),
        ("/a/", "b", "/a/b"),
        ("/a", "b/c", "/a/b/c"),
        ("a/b", "c", "a/b/c"),
        ("/a/b", "/a/c", "/a/c"),
    ],
)
def test_anypath_truediv_basic_joins(base: str, rhs: str, expected: str):
    out = AnyPath(base) / rhs
    assert str(out) == expected


@pytest.mark.unit
def test_anypath_truediv_chain_joins():
    out = AnyPath("root") / "a" / "b" / "file.nc"
    assert str(out) == "root/a/b/file.nc"


@pytest.mark.unit
def test_anypath_truediv_with_absolute_rhs_overrides_base_if_supported():
    """
    Many path implementations treat an absolute RHS as overriding the base:
      AnyPath("a/b") / "/c" -> "/c"
    If your AnyPath intentionally behaves differently, change the expectation.
    """
    out = AnyPath("a/b") / "/c"
    assert str(out) == "/c"


@pytest.mark.unit
@pytest.mark.parametrize(
    "rhs",
    [""],
)
def test_anypath_truediv_ignores_empty_rhs(rhs):
    """
    If your AnyPath ignores empty RHS, this should hold.
    If you prefer it to raise, change this test accordingly.
    """
    base = AnyPath("a/b")
    out = base / rhs  # type: ignore[operator]
    assert str(out) == "a/b"


@pytest.mark.unit
@pytest.mark.parametrize(
    "rhs, expected_exc",
    [
        (None, TypeError),
        (123, TypeError),
        (object(), TypeError),
    ],
)
def test_anypath_truediv_error_cases(rhs, expected_exc):
    with pytest.raises(expected_exc):
        _ = AnyPath("a/b") / rhs  # type: ignore[operator]


@pytest.mark.unit
def test_anypath_truediv_preserves_trailing_slash_from_base_when_joining():
    """
    Decide your contract here. Most joiners normalize "a/" + "b" -> "a/b".
    This test asserts normalization (no double slashes).
    """
    out = AnyPath("a///") / "b"
    assert str(out) == "a/b"


@pytest.mark.unit
def test_any_path_open(embedbed_test_data_folder_str):
    """
    Unit test for AnyPath.open()
    """

    # Directory
    full_path = osp.realpath(osp.join(embedbed_test_data_folder_str, "OLCI_COG_light", "attrs.json"))
    path_obj = AnyPath(full_path)

    with path_obj.open() as file_obj:
        data = json.load(file_obj)

    with open(full_path, "r", encoding="utf-8") as file_obj:
        ref_data = json.load(file_obj)

    assert data == ref_data

    # Zip archive
    full_path = osp.join(embedbed_test_data_folder_str, "fileutils", "OLCI_COG_light.zip")
    path_obj = AnyPath(full_path) / "attrs.json"
    with path_obj.open() as file_obj:
        data = json.load(file_obj)

    assert data == ref_data


def test_any_path_touch(OUTPUT_DIR):
    """
    unit test for AnyPath.touch
    Parameters
    ----------
    OUTPUT_DIR

    Returns
    -------

    """
    # file
    full_path = os.path.join(OUTPUT_DIR, "test_any_path_touch.zip")
    if os.path.exists(full_path):
        shutil.rmtree(full_path)

    # instanciate AnyPath object
    path_obj = AnyPath(full_path)
    assert not path_obj.exists()

    # touch it
    path_obj.touch()
    assert path_obj.exists()


@pytest.mark.unit
def test_any_path_cat(embedbed_test_data_folder_str):
    """
    Unit test for AnyPath.cat()
    """

    # Directory
    full_path = osp.realpath(osp.join(embedbed_test_data_folder_str, "OLCI_COG_light", "attrs.json"))
    path_obj = AnyPath(full_path)

    data = path_obj.cat()

    with open(full_path, "rb") as file_obj:
        ref_data = file_obj.read()

    assert data == ref_data

    # Zip archive
    full_path = osp.join(embedbed_test_data_folder_str, "fileutils", "OLCI_COG_light.zip")
    path_obj = AnyPath(full_path) / "attrs.json"
    data = path_obj.cat()

    if platform.system() == "Windows":
        ref_data = ref_data.rstrip(b"\r\n")
    else:
        ref_data = ref_data.rstrip(b"\n")

    assert data == ref_data


@pytest.mark.unit
@pytest.mark.real_s3
@pytest.mark.parametrize(
    "path, auto_zip, exists, isfile, isdir, size, iscompressed, protocol",
    [
        ("test_product.SAFE.zip", False, True, True, False, 0, False, "s3"),
        ("dead_product.zip", True, False, False, False, 0, False, "s3"),
        ("test_product.SAFE", True, True, False, True, 6, False, "s3"),
        ("dead_product.SAFE", True, False, False, False, 0, False, "s3"),
        (SAMPLE_OL_1_EFR, True, True, False, True, 52, True, "zip"),
    ],
    ids=["real_file", "fake_file", "real_dir", "fake_dir", "olci_zip"],
)
def test_any_path_remote(
    path,
    auto_zip,
    exists,
    isfile,
    isdir,
    size,
    iscompressed,
    protocol,
    s3_test_data,
    s3_config_real,
):
    """
    Unit test for AnyPath wrapper functions
    """

    full_path = os.path.join(f"{s3_test_data[0]}://{s3_test_data[1]}", path)
    path_obj = AnyPath(full_path, auto_open_archives=auto_zip, **s3_config_real)
    assert path_obj.exists() == exists
    assert path_obj.isfile() == isfile
    assert path_obj.isdir() == isdir
    assert len(path_obj) == size
    assert path_obj.sep == "/"
    assert path_obj.is_archive_candidate() == iscompressed
    assert path_obj.protocol == protocol

    ls_out = path_obj.ls()
    assert len(ls_out) == size
    for item in ls_out:
        assert isinstance(item, AnyPath)


@pytest.mark.unit
@pytest.mark.real_s3
def test_any_path_glob_remote(s3_test_data, s3_config_real):
    """
    Unit test for AnyPath.glob() on remote filesystem
    """

    full_path = os.path.join(f"{s3_test_data[0]}://{s3_test_data[1]}", SAMPLE_OL_1_EFR)
    path_obj = AnyPath(full_path, **s3_config_real)

    results = path_obj.glob("Oa12_*.nc")
    assert len(results) == 2
    assert isinstance(results[0], AnyPath)


@pytest.mark.unit
@pytest.mark.real_s3
def test_any_path_glob_remote_url_has_no_duplicate_prefix(s3_test_data, s3_config_real):
    """
    Regression test for fsspec/s3fs glob results already being bucket-qualified.
    """

    full_path = os.path.join(f"{s3_test_data[0]}://{s3_test_data[1]}", SAMPLE_OL_1_EFR)
    path_obj = AnyPath(full_path, **s3_config_real)

    results = path_obj.glob("Oa12_*.nc")

    assert len(results) == 2
    for result in results:
        print(repr(result))
        assert result.url.startswith(f"{s3_test_data[0]}://{s3_test_data[1]}/{SAMPLE_OL_1_EFR}/")
        assert result.url.endswith(result.basename)
        assert f"{SAMPLE_OL_1_EFR}/{s3_test_data[1]}/" not in result.url



@pytest.mark.unit
@pytest.mark.parametrize(
    "returned_fs_path",
    [
        "dpr-cpm-input/cpm/unit_test_data/"
        "S3A_OL_1_EFR____20231011T123858_20231011T124158_20231011T143747_0179_104_209_2160_PS1_O_NR_003.SEN3/"
        "Oa12_radiance.nc",
        "S3A_OL_1_EFR____20231011T123858_20231011T124158_20231011T143747_0179_104_209_2160_PS1_O_NR_003.SEN3/"
        "Oa12_radiance.nc",
    ],
)
def test_any_path_s3_fs_path_to_url_handles_bucket_qualified_and_relative_paths(returned_fs_path):
    product = "S3A_OL_1_EFR____20231011T123858_20231011T124158_20231011T143747_0179_104_209_2160_PS1_O_NR_003.SEN3"
    path_obj = AnyPath(f"s3://dpr-cpm-input/cpm/unit_test_data/{product}", anon=True)

    assert (
        path_obj._fs_path_to_url(returned_fs_path)
        == f"s3://dpr-cpm-input/cpm/unit_test_data/{product}/Oa12_radiance.nc"
    )
    assert (
        path_obj._url_to_fs_path(path_obj._fs_path_to_url(returned_fs_path))
        == f"dpr-cpm-input/cpm/unit_test_data/{product}/Oa12_radiance.nc"
    )


@pytest.mark.unit
def test_any_path_s3_fs_path_to_url_handles_relative_paths_from_wildcard_base():
    path_obj = AnyPath("s3://dpr-cpm-input/cpm/unit_test_data/embedbed/rasterio/*.jp2", anon=True)

    assert (
        path_obj._normalize_s3_fs_path("small_raster.jp2")
        == "dpr-cpm-input/cpm/unit_test_data/embedbed/rasterio/small_raster.jp2"
    )
    assert (
        path_obj._fs_path_to_url("small_raster.jp2")
        == "s3://dpr-cpm-input/cpm/unit_test_data/embedbed/rasterio/small_raster.jp2"
    )


@pytest.mark.unit
def test_any_path_s3_dirname_keeps_url_and_fs_path_aligned():
    path_obj = AnyPath("s3://dpr-cpm-input/cpm/unit_test_data/embedbed/rasterio/*.jp2", anon=True)

    dirname = path_obj.dirname()

    assert dirname.fs_path == "dpr-cpm-input/cpm/unit_test_data/embedbed/rasterio"
    assert dirname.url == "s3://dpr-cpm-input/cpm/unit_test_data/embedbed/rasterio"


@pytest.mark.unit
@pytest.mark.parametrize(
    "path, basename",
    [
        ("foo/bar", "bar"),
        ("foo/bar/", "bar"),
        ("foo/some_archive.zip", "some_archive.zip"),
        ("/", ""),
        (".", ""),
        ("s3://foo/bar", "bar"),
    ],
    ids=["dir", "trailing_slash", "zip", "root", "dot", "s3_dir"],
)
def test_any_path_basename(path, basename):
    """
    Unit test for AnyPath.basename
    """
    path_obj = AnyPath(path)
    assert path_obj.basename == basename


@pytest.mark.unit
@pytest.mark.parametrize(
    "path, suffix",
    [
        ("foo/bar", ""),
        ("foo/bar/", ""),
        ("foo/some_archive.zip", ".zip"),
        ("foo/some_archive.tar.gz", ".gz"),
        ("/", ""),
        (".", ""),
        ("s3://foo/bar.json", ".json"),
        ("foo/bar/.git", ""),
        ("foo/bar.", ""),
    ],
    ids=["dir", "trailing_slash", "zip", "tar.gz", "root", "dot", "s3_dir", "hidden", "trailing_dot"],
)
def test_any_path_suffix(path, suffix):
    """
    Unit test for AnyPath.suffix
    """
    path_obj = AnyPath(path)
    assert path_obj.suffix == suffix


@pytest.mark.unit
@pytest.mark.parametrize(
    "path, suffixes",
    [
        ("foo/bar", []),
        ("foo/bar/", []),
        ("foo/some_archive.zip", [".zip"]),
        ("foo/some_archive.tar.gz", [".tar", ".gz"]),
        ("/", []),
        (".", []),
        ("s3://foo/bar.json", [".json"]),
        ("foo/bar/.git", []),
        ("foo/bar.", []),
    ],
    ids=["dir", "trailing_slash", "zip", "tar.gz", "root", "dot", "s3_dir", "hidden", "trailing_dot"],
)
def test_any_path_suffixes(path, suffixes):
    """
    Unit test for AnyPath.suffixes
    """
    path_obj = AnyPath(path)
    assert path_obj.suffixes == suffixes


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
    root = AnyPath(base)
    current = AnyPath(path)

    assert os.path.normpath(current.relpath(root)) == os.path.normpath(relpath)


@pytest.mark.unit
@pytest.mark.parametrize(
    "ref, path, abspath",
    [
        ("foo/bar", "./file.txt", "foo/bar/file.txt"),
        ("foo", "/foo/bar/file.txt", "/foo/bar/file.txt"),
        ("/foo/bar/", "../file.txt", "/foo/file.txt"),
        (None, "../file.txt", str(Path(os.path.join(os.getcwd(), "../file.txt")).resolve())),
    ],
)
def test_any_path_make_absolute(ref, path, abspath):
    """
    Unit test for AnyPath.make_absolute()
    """
    ref_any = AnyPath(ref) if ref is not None else None
    current = AnyPath(path)

    assert current.make_absolute(ref_any).fs_path == abspath


@pytest.mark.unit
def test_any_path_get(embedbed_test_data_folder_str):
    """
    Unit test for AnyPath.get()
    """

    # Local file will not call get()
    full_path = osp.realpath(osp.join(embedbed_test_data_folder_str, "OLCI_COG_light", "attrs.json"))
    path_obj = AnyPath(full_path)

    local_path = path_obj.get()
    assert local_path == path_obj.fs_path

    with open(full_path, "rb") as file_obj:
        ref_data = file_obj.read()

    # Zip archive a file
    full_path = osp.join(embedbed_test_data_folder_str, "fileutils", "OLCI_COG_light.zip")
    path_obj = AnyPath(full_path) / "attrs.json"
    local_path_dir = path_obj.get()
    local_path_file = local_path_dir / "attrs.json"
    with local_path_file.open("rb") as file_obj:
        data = file_obj.read()

    if platform.system() == "Windows":
        ref_data = ref_data.rstrip(b"\r\n")
    else:
        ref_data = ref_data.rstrip(b"\n")
    assert data == ref_data

    # Zip archive full
    full_path = osp.join(embedbed_test_data_folder_str, "fileutils", "OLCI_COG_light.zip")
    path_obj = AnyPath(full_path)
    local_path = path_obj.get(recursive=True)
    print(local_path)
    print(local_path.glob("*"))

    # Missing file in Zip archive
    path_obj = AnyPath(full_path) / "this_file_doesnt_exist.txt"
    with pytest.raises(FileNotFoundError):
        local_path = path_obj.get()


@pytest.mark.unit
def test_any_path_reference(embedbed_test_data_folder_str):
    """
    Unit test for a NetCDF file opened with kerchunk ("reference" filesystem)
    """

    full_path = osp.join(embedbed_test_data_folder_str, "accessor", "netcdf", "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc")
    first_obj = AnyPath(full_path)
    with first_obj.open() as nc_file:
        zarr_compatible_data = hdf.SingleHdf5ToZarr(nc_file, first_obj.fs_path).translate()

    path_obj = AnyPath("reference://", parent=first_obj, fo=zarr_compatible_data)
    assert path_obj.protocol == "reference"
    ds = zarr.open(path_obj.to_zarr_store())
    assert isinstance(ds["x_an"], zarr.Array)


@pytest.mark.unit
def test_any_path_equals():
    """
    Unit test for __eq__ operator
    """

    path_a = AnyPath("eopf")
    path_b = AnyPath("eopf") / "common"
    path_c = path_a / "common"
    path_d = path_c.copy()

    assert path_a != path_b
    assert path_b == path_c
    assert path_d == path_c
    assert path_b == path_b


@pytest.mark.unit
def test_any_path_dirname(embedbed_test_data_folder_str):
    """
    Unit test for AnyPath.dirname
    """
    cwd = os.getcwd()

    # Local filesystem
    path_a = AnyPath("eopf")
    path_b = AnyPath("eopf/common")
    path_c = AnyPath("/")
    path_d = AnyPath("./eopf")

    dir_b = path_b.dirname()
    assert isinstance(dir_b, AnyPath)
    assert dir_b.fs_path == path_a.fs_path

    dir_c = path_c.dirname()
    if platform.system() == "Windows" and dir_c.fs_path == "/" and path_c.fs_path == "C:":
        path_c._fs_path = "/"
    assert dir_c.fs_path == path_c.fs_path

    dir_d = path_d.dirname().absolute
    dir_dir_d = dir_d.dirname()
    assert dir_d.absolute.fs_path == os.path.normpath(cwd)
    assert dir_dir_d.absolute.fs_path == os.path.normpath(osp.dirname(cwd))

    # Zip filesystem
    full_path = osp.join(embedbed_test_data_folder_str, "fileutils", "OLCI_COG_light.zip")
    path_obj = AnyPath(full_path) / "attrs.json"

    dir_obj = path_obj.dirname()
    dir_dir_obj = dir_obj.dirname()

    assert path_obj.fs_path == "OLCI_COG_light/attrs.json"
    assert dir_obj.fs_path == "OLCI_COG_light"
    assert dir_dir_obj.fs_path == ""


@pytest.mark.unit
def test_any_path_in_dict():
    """
    Unit test to check we can put AnyPath in a dict
    """

    mapping = {
        AnyPath("eopf"): 1,
        AnyPath("eopf/common"): 2,
    }

    assert len(mapping) == 2


@pytest.mark.unit
def test_any_path_sort(embedbed_test_data_folder_str):
    """
    Unit test to check we can sort AnyPath
    """

    path_a = AnyPath("eopf")
    path_b = AnyPath("eopf/common")
    path_c = AnyPath("eopf/store")
    path_d = AnyPath("tests")
    path_e = AnyPath(osp.join(embedbed_test_data_folder_str, "fileutils", "OLCI_COG_light.zip"))

    sorted_list = sorted([path_d, path_e, path_b, path_c, path_a])

    assert sorted_list[0] == path_a
    assert sorted_list[1] == path_b
    assert sorted_list[2] == path_c
    assert sorted_list[3] == path_d
    assert sorted_list[4] == path_e

    sorted_list = sorted([path_a, path_c, path_e, path_d, path_b])

    assert sorted_list[0] == path_a
    assert sorted_list[1] == path_b
    assert sorted_list[2] == path_c
    assert sorted_list[3] == path_d
    assert sorted_list[4] == path_e


@pytest.mark.unit
def test_any_path_info(embedbed_test_data_folder_str):
    """
    Unit test for AnyPath.info()
    """

    full_path = osp.join(embedbed_test_data_folder_str, "accessor", "netcdf", "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc")
    path_obj = AnyPath(full_path)

    info = path_obj.info()

    assert "name" in info
    assert "size" in info


@pytest.mark.unit
@pytest.mark.real_s3
@pytest.mark.parametrize(
    "raw_path, use_real_s3_options, protocols",
    [
        ("foo/bar/file.txt", False, ["local"]),
        ("s3://bucket/data", False, ["s3"]),
        ("s3:bucket/data", False, ["s3"]),
        ("embedbed_test_data_folder_str/fileutils/OLCI_COG_light.zip", False, ["zip", "local"]),
        ("S3_TEST_DATA_FOLDER/" + SAMPLE_OL_1_EFR, True, ["zip", "s3"]),
        ("zip::S3_TEST_DATA_FOLDER/" + SAMPLE_OL_1_EFR, True, ["zip", "s3"]),
    ],
    ids=["file", "s3", "s3_short", "zip", "zip_s3", "zip::s3"],
)
def test_any_path_protocol_list(
    raw_path: str,
    use_real_s3_options: bool,
    protocols: list[str],
    embedbed_test_data_folder_str: str,
    s3_test_data: tuple[str | None, str],
    s3_config_real: dict,
) -> None:
    """
    Unit test for AnyPath.protocol_list()
    """
    protocol, base_path = s3_test_data

    clean_path = raw_path.replace("embedbed_test_data_folder_str", embedbed_test_data_folder_str)

    if "S3_TEST_DATA_FOLDER" in clean_path:
        if protocol is None:
            raise RuntimeError("S3_TEST_DATA_FOLDER must include a protocol")
        clean_path = clean_path.replace(
            "S3_TEST_DATA_FOLDER",
            f"{protocol}://{base_path}",
        )

    path_obj = AnyPath(clean_path, **(s3_config_real if use_real_s3_options else {}))

    assert path_obj.protocol_list() == protocols


@pytest.mark.unit
def test_any_path_add():
    """
    Unit test for path composition with "+" operator
    """
    path_obj = AnyPath("folder") / "file"

    result = path_obj + ".txt"

    assert isinstance(result, AnyPath)
    assert result.fs_path.endswith("file.txt")


@pytest.mark.unit
@pytest.mark.real_s3
@pytest.mark.parametrize(
    "path, options, protocols",
    [
        ("foo/bar/file.txt", {}, ["local"]),
        ("s3://bucket/data", {}, ["s3"]),
        ("s3:bucket/data", {}, ["s3"]),
    ],
    ids=["file", "s3", "s3_short"],
)
def test_any_path_is_serializable(path, options, protocols, embedbed_test_data_folder_str):
    """
    Unit test for AnyPath.protocol_list()
    """

    clean_path = path.replace("embedbed_test_data_folder_str", embedbed_test_data_folder_str)

    path_obj = AnyPath(clean_path, **options)

    assert is_serializable(path_obj)


@pytest.mark.unit
def test_check_for_substring(tmp_path):
    pattern = "annotation/calibration/noise*.xml"
    text = "noiseRange"
    d = tmp_path / osp.dirname(pattern)
    d.mkdir(parents=True)
    noise = d / "noise-s1a-wv2-slc-vv-20250331t193928-20250331t193931-058553-073efb-001.xml"
    noise.write_text(SAMPLE_LEGACY_NOISE, encoding="utf-8")
    assert not any_matching_file_contains_pattern(tmp_path, pattern, text)
    noise.write_text(SAMPLE_NOISE, encoding="utf-8")
    assert any_matching_file_contains_pattern(tmp_path, pattern, text)


@pytest.mark.unit
def test_replace_text_in_json():
    text = "Old"
    replacement = "NEW"
    json_obj = {"key": f"contain{text}"}
    res = replace_text_in_json(json_obj, text, replacement)
    assert replacement in res["key"]


@pytest.mark.unit
def test_file_md5(embedbed_test_data_folder_str):
    expected_output = "351f7f1e0dd24a485e8642cb1f476ced"
    file_path = AnyPath.cast(embedbed_test_data_folder_str) / "accessor" / "netcdf" / "S3B_SL_1_RBT____20230824T091058_cartesian_an.nc"
    assert file_md5(file_path) == expected_output


@pytest.mark.unit
def test_valid_config_with_client_kwargs():
    cfg = {
        "key": "my-key",
        "secret": "my-secret",
        "client_kwargs": {
            "endpoint_url": "https://s3.example.com",
            "region_name": "eu-west-1",
        },
    }

    result = format_s3_cloud_config(cfg)

    assert result == cfg
    assert result is not cfg  # defensive copy


@pytest.mark.unit
def test_valid_flat_config_is_normalized():
    cfg = {
        "key": "my-key",
        "secret": "my-secret",
        "endpoint_url": "https://s3.example.com",
        "region_name": "eu-west-1",
    }

    result = format_s3_cloud_config(cfg)

    assert result["key"] == "my-key"
    assert result["secret"] == "my-secret"
    assert result["client_kwargs"] == {
        "endpoint_url": "https://s3.example.com",
        "region_name": "eu-west-1",
    }


@pytest.mark.unit
@pytest.mark.parametrize(
    "cfg, missing",
    [
        (
            {"secret": "s"},
            ["s3_cloud.key", "s3_cloud.endpoint_url", "s3_cloud.region_name"],
        ),
        (
            {"key": "k"},
            ["s3_cloud.secret", "s3_cloud.endpoint_url", "s3_cloud.region_name"],
        ),
        (
            {"key": "k", "secret": "s"},
            ["s3_cloud.endpoint_url", "s3_cloud.region_name"],
        ),
    ],
)
def test_missing_top_level_parameters(cfg, missing):
    with pytest.raises(MissingConfigurationParameterError) as exc:
        format_s3_cloud_config(cfg)

    msg = str(exc.value)
    for m in missing:
        assert m in msg


@pytest.mark.unit
@pytest.mark.parametrize(
    "cfg, missing",
    [
        (
            {
                "key": "k",
                "secret": "s",
                "client_kwargs": {"endpoint_url": "url"},
            },
            ["s3_cloud.client_kwargs.region_name"],
        ),
        (
            {
                "key": "k",
                "secret": "s",
                "client_kwargs": {"region_name": "r"},
            },
            ["s3_cloud.client_kwargs.endpoint_url"],
        ),
        (
            {
                "key": "k",
                "secret": "s",
                "client_kwargs": {},
            },
            [
                "s3_cloud.client_kwargs.endpoint_url",
                "s3_cloud.client_kwargs.region_name",
            ],
        ),
    ],
)
def test_missing_client_kwargs_parameters(cfg, missing):
    with pytest.raises(MissingConfigurationParameterError) as exc:
        format_s3_cloud_config(cfg)

    msg = str(exc.value)
    for m in missing:
        assert m in msg


@pytest.mark.unit
def test_original_input_is_not_modified():
    cfg = {
        "key": "k",
        "secret": "s",
        "endpoint_url": "url",
        "region_name": "r",
    }

    original = cfg.copy()
    format_s3_cloud_config(cfg)

    assert cfg == original
