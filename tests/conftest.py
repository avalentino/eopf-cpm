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
import shutil
import uuid
from datetime import timedelta
from typing import Any

import dask.array as da
import dask.config
import fsspec
import pytest
import xarray as xr
import yaml
from hypothesis import HealthCheck, settings
from xarray import DataTree

from eopf.common.constants import EOCONTAINER_CATEGORY, EOPF_CPM_PATH, EOPRODUCT_CATEGORY
from eopf.common.file_utils import AnyPath
from eopf.common.xml_utils import parse_xml
from eopf.common.yaml_codecs import register_yaml_codecs
from eopf.config.config import EOConfiguration
from eopf.dask_utils import (
    ClusterType,
    DaskContext,
    init_from_eo_configuration,
)
from eopf.dask_utils.dask_logging import print_dask_client_cluster_info
from eopf.logging.log import EOLogging
from eopf.product.conveniences import init_datatree

from .utils import glob_fixture

# ----------------------------------#
# --- pytest command line options --#
# ----------------------------------#
PARENT_DATA_PATH = os.path.abspath(
    os.path.join(os.path.abspath(os.path.dirname(__file__)), ".."),
)
TRIGGER_TEMPLATE_PATH = os.path.join(
    PARENT_DATA_PATH,
    "eopf",
    "triggering",
    "example",
    "trigger.yaml",
)
EOPF_CPM_TESTS_PATH = os.path.join(os.path.dirname(EOPF_CPM_PATH), "tests")
PARENT_DATA_PATH = os.path.abspath(os.path.join(os.path.abspath(os.path.dirname(__file__)), ".."))
TEST_DATA_PATH = os.path.join(PARENT_DATA_PATH, os.path.abspath(os.environ.get("TEST_DATA_FOLDER", "data")))
EMBEDED_TEST_DATA_PATH = os.path.join(PARENT_DATA_PATH, "tests", "data")
MAPPING_PATH = os.path.join(PARENT_DATA_PATH, "eopf", "store", "mapping")

TEST_ONLY_ONE_PRODUCT = os.environ.get("TEST_ONLY_ONE_PRODUCT") in [True, "True", "true", 1, "1"]


register_yaml_codecs()
# yaml.SafeLoader.add_constructor("!ZarrCompressor", compressor_cstr)
# yaml.SafeDumper.add_representer(numcodecs.blosc.Blosc, compressor_repr)


def pytest_addoption(parser):
    parser.addoption(
        "--s3",
        action="store_true",
        default=False,
        help="run real s3 tests",
    )


def pytest_configure(config):
    config.addinivalue_line("markers", "real_s3: mark test as requiring real s3")
    config.addinivalue_line("markers", "no_autouse_fixture: no autouse on this test")
    config.addinivalue_line("markers", "only_ci: only possible on CI")


def pytest_collection_modifyitems(config, items):
    s3_opt = config.getoption("--s3")
    skip_s3 = pytest.mark.skip(reason="need --s3 option to run")
    for item in items:
        if "real_s3" in item.keywords and not s3_opt:
            item.add_marker(skip_s3)


# ----------------------------------#
# ---------- DATA FOLDER -----------#
# ----------------------------------#


def _get_env_or_fail(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


@pytest.fixture
def s3_test_data() -> tuple[str | None, str]:
    return fsspec.core.split_protocol(os.environ.get("S3_TEST_DATA_FOLDER", ""))


@pytest.fixture
def s3_output_test_data() -> tuple[str | None, str]:
    return fsspec.core.split_protocol(os.environ.get("S3_OUTPUT_TEST_DATA_FOLDER", ""))


@pytest.fixture
def s3_config_fake() -> dict[str, Any]:
    return {
        "check": False,
        "create": False,
        "key": "aaaa",
        "secret": "bbbbb",
        "client_kwargs": {
            "endpoint_url": "https://localhost",
            "region_name": "local",
        },
    }


@pytest.fixture
def s3_config_real() -> dict[str, Any]:
    return {
        "key": _get_env_or_fail("S3_KEY"),
        "secret": _get_env_or_fail("S3_SECRET"),
        "client_kwargs": {
            "endpoint_url": _get_env_or_fail("S3_URL"),
            "region_name": _get_env_or_fail("S3_REGION"),
        },
    }


@pytest.fixture
def s3_output_config_real() -> dict[str, Any]:
    return {
        "key": _get_env_or_fail("S3_OUTPUT_KEY"),
        "secret": _get_env_or_fail("S3_OUTPUT_SECRET"),
        "client_kwargs": {
            "endpoint_url": _get_env_or_fail("S3_OUTPUT_URL"),
            "region_name": _get_env_or_fail("S3_OUTPUT_REGION"),
        },
    }


@pytest.fixture(scope="session")
def INPUT_DIR():
    """Path to the folder from where the input data should be read"""
    folder = TEST_DATA_PATH
    if os.path.isdir(folder):
        return folder
    raise FileNotFoundError(
        f"{folder=} does not exist or is not accessible, "
        "please refer to the online documentation to setup test data: "
        "https://cpm.pages.csc-eopf.csgroup.space/eopf-cpm/main/contributing.html#testing",
    )


@pytest.fixture
def OUTPUT_DIR(tmp_path):
    """Path to the folder where the output data should be written"""
    if output_folder := os.environ.get("TEST_OUTPUT_FOLDER"):
        if not os.path.exists(output_folder):
            os.makedirs(output_folder)
        yield output_folder
        # shutil.rmtree(output_folder)
    else:
        yield str(tmp_path.absolute())


@pytest.fixture(scope="session")
def MAPPING_FOLDER():
    """Path to the folder that contains all the mappings"""
    return MAPPING_PATH


@pytest.fixture(scope="session")
def EMBEDED_TEST_DATA_FOLDER():
    """Path to test data folder"""
    return EMBEDED_TEST_DATA_PATH


# ----------------------------------#
# ------------ MAPPING -------------#
# ----------------------------------#


@pytest.fixture(scope="session")
def S01SIWGRD_MAPPING(MAPPING_FOLDER: str):
    """Path to a S1 LEVEL 1 mapping"""
    return os.path.join(MAPPING_FOLDER, "S01SIWGRD.json")


@pytest.fixture(scope="session")
def S01SIWSLC_MAPPING(MAPPING_FOLDER: str):
    """Path to a S1 LEVEL 1 mapping"""
    return os.path.join(MAPPING_FOLDER, "S01SIWSLC.json")


@pytest.fixture(scope="session")
def S01SIWRAW_MAPPING(MAPPING_FOLDER: str):
    """Path to a S1 RAW IW Level 0 mapping"""
    return os.path.join(MAPPING_FOLDER, "S01SIWRAW.json")


@pytest.fixture(scope="session")
def S01SSMRAW_MAPPING(MAPPING_FOLDER: str):
    """Path to a S1 RAW SM Level 0 mapping"""
    return os.path.join(MAPPING_FOLDER, "S01SSMRAW.json")


@pytest.fixture(scope="session")
def S01SEWRAW_MAPPING(MAPPING_FOLDER: str):
    """Path to a S1 RAW EW Level 0 mapping"""
    return os.path.join(MAPPING_FOLDER, "S01SEWRAW.json")


@pytest.fixture(scope="session")
def S01SWVRAW_MAPPING(MAPPING_FOLDER: str):
    """Path to a S1 RAW WV Level 0 mapping"""
    return os.path.join(MAPPING_FOLDER, "S01SWVRAW.json")


@pytest.fixture(scope="session")
def S01SIWOCN_MAPPING(MAPPING_FOLDER: str):
    """Path to a S1 OCN IW 1 mapping"""
    return os.path.join(MAPPING_FOLDER, "S01SIWOCN.json")


@pytest.fixture(scope="session")
def S01SSMOCN_MAPPING(MAPPING_FOLDER: str):
    """Path to a S1 OCN SM 1 mapping"""
    return os.path.join(MAPPING_FOLDER, "S01SSMOCN.json")


@pytest.fixture(scope="session")
def S02MSIL0__MAPPING(MAPPING_FOLDER: str):
    """Path to a S2 Level 0 mapping"""
    return os.path.join(MAPPING_FOLDER, "S02MSIL0_.json")


@pytest.fixture(scope="session")
def S02MSIL1C_MAPPING(MAPPING_FOLDER: str):
    """Path to a S2 MSIL1C mapping"""
    return os.path.join(MAPPING_FOLDER, "S02MSIL1C_PSD14.json")


@pytest.fixture(scope="session")
def S02MSIL2A_PSD14_MAPPING(MAPPING_FOLDER: str):
    """Path to a S2 MSIL2A mapping"""
    return os.path.join(MAPPING_FOLDER, "S02MSIL2A_PSD14.json")


@pytest.fixture(scope="session")
def S02MSIL2A_PSD15_MAPPING(MAPPING_FOLDER: str):
    """Path to a S2 MSIL2A mapping"""
    return os.path.join(MAPPING_FOLDER, "S02MSIL2A_PSD15.json")


@pytest.fixture(scope="session")
def S03OLCL0__MAPPING(MAPPING_FOLDER: str):
    """Path to a S3 LEVEL 0 mapping"""
    print("\nS3_L0_OLC__MAPPING = ")

    return os.path.join(MAPPING_FOLDER, "S03OLCL0_.json")


@pytest.fixture(scope="session")
def S03SLSL0__MAPPING(MAPPING_FOLDER: str):
    """Path to a S3 LEVEL 0 mapping"""
    print("\nS3_L0_SLS_MAPPING = ")

    return os.path.join(MAPPING_FOLDER, "S03SLSL0_.json")


@pytest.fixture(scope="session")
def S03MWRL0__MAPPING(MAPPING_FOLDER: str):
    """Path to a S3 LEVEL 0 mapping"""
    print("\nS3_L0_MW__MAPPING = ")

    return os.path.join(MAPPING_FOLDER, "S03MWRL0_.json")


@pytest.fixture(scope="session")
def S03SRAL0__MAPPING(MAPPING_FOLDER: str):
    """Path to a S3 SR  0 mapping"""
    print("\nS3_L0_RAL_MAPPING = ")

    return os.path.join(MAPPING_FOLDER, "S03SRAL0_.json")


@pytest.fixture(scope="session")
def S03OLCERR_MAPPING(MAPPING_FOLDER: str):
    """Path to a S3 OL LEVEL 1 ERR mapping"""
    return os.path.join(MAPPING_FOLDER, "S03OLCERR.json")


@pytest.fixture(scope="session")
def S03OLCEFR_MAPPING(MAPPING_FOLDER: str):
    """Path to a S3 OL LEVEL 1 mapping"""
    return os.path.join(MAPPING_FOLDER, "S03OLCEFR.json")


@pytest.fixture(scope="session")
def S03OLCLFR_MAPPING(MAPPING_FOLDER: str):
    """Path to a S3 OL LEVEL 1 mapping"""
    return os.path.join(MAPPING_FOLDER, "S03OLCLFR.json")


@pytest.fixture(scope="session")
def S03SLSRBT_MAPPING(MAPPING_FOLDER: str):
    """Path to a S3 SL 1 RBT mapping"""
    return os.path.join(MAPPING_FOLDER, "S03SLSRBT.json")


@pytest.fixture(scope="session")
def S3SLSFRP_MAPPING(MAPPING_FOLDER: str):
    """Path to a S3 SL 2 FRP mapping"""
    return os.path.join(MAPPING_FOLDER, "S03SLSFRP.json")


@pytest.fixture(scope="session")
def S03SLSLST_MAPPING(MAPPING_FOLDER: str):
    """Path to a S3 SL 2 LST mapping"""
    return os.path.join(MAPPING_FOLDER, "S03SLSLST.json")


@pytest.fixture(scope="session")
def S03SYNSDR_MAPPING(MAPPING_FOLDER: str):
    """Path to a S3 SY 2 SYN mapping"""
    return os.path.join(MAPPING_FOLDER, "S03SYNSDR.json")


@pytest.fixture(scope="session")
def S03ALTL1A_MAPPING(MAPPING_FOLDER: str):
    """Path to a S3 SR 1 SRA mapping"""
    return os.path.join(MAPPING_FOLDER, "S03ALTL1A.json")


@pytest.fixture(scope="session")
def S03ALTL2H_MAPPING(MAPPING_FOLDER: str):
    """Path to a S3 SR 2 LAN mapping"""
    return os.path.join(MAPPING_FOLDER, "S03ALTL2H.json")


@pytest.fixture
def TEST_MAPPING(MAPPING_FOLDER: str):
    """Path to the S3 OL LEVEL 1 mapping"""
    return os.path.join(MAPPING_FOLDER, "S03OLCEFR.json")


# ----------------------------------#
# ------------ PRODUCT -------------#
# ----------------------------------#


@glob_fixture("S3A_OL_1*.SEN3")
def TEST_PRODUCT(request):
    """Path to a legacy S3 OL 1 product"""
    return request.param


@glob_fixture("S3A_OL_1*.zip", protocols=["zip"])
def TEST_PRODUCT_ZIP(request):
    """Path to a legacy zipped S3 OL 1 product"""
    return request.param


# ############# Level 0 - S1, S2, S3 ##############
@glob_fixture("S1*_IW_RAW_*.SAFE")
def S1_L0_IW(request):
    """Path to a SAFE IW S1 LEVEL 0 product"""
    return request.param


@glob_fixture("S1*_IW_RAW_*.zarr")
def S1_L0_IW_ZARR(request):
    """Path to a zarr S1 IW LEVEL 0 product"""
    return request.param


@glob_fixture("S1*_IW_RAW_*.zip", protocols=["zip"])
def S1_L0_IW_ZIP(request):
    """Path to a zipped SAFE S1 IW LEVEL 0 product"""
    return request.param


@glob_fixture("S1*_WV_RAW_*.SAFE")
def S1_L0_WV(request):
    """Path to a SAFE WV S1 LEVEL 0 product"""
    return request.param


@glob_fixture("S1*_WV_RAW_*.zarr")
def S1_L0_WV_ZARR(request):
    """Path to a zarr S1 WV LEVEL 0 product"""
    return request.param


@glob_fixture("S1*_WV_RAW_*.zip", protocols=["zip"])
def S1_L0_WV_ZIP(request):
    """Path to a zipped SAFE S1 WV LEVEL 0 product"""
    return request.param


@glob_fixture("S1*_S[1-6]_RAW_*.SAFE")
def S1_L0_SM(request):
    """Path to a SAFE S1 SM LEVEL 0 product"""
    return request.param


@glob_fixture("S1*_S[1-6]_RAW_*.zarr")
def S1_L0_SM_ZARR(request):
    """Path to a zarr S1 SM LEVEL 0 product"""
    return request.param


@glob_fixture("S1*_S[1-6]_RAW_*.zip", protocols=["zip"])
def S1_L0_SM_ZIP(request):
    """Path to a zipped SAFE S1 SM LEVEL 0 product"""
    return request.param


@glob_fixture("S1*_EW_RAW_*.SAFE")
def S1_L0_EW(request):
    """Path to a SAFE S1 EW LEVEL 0 product"""
    return request.param


@glob_fixture("S1*_EW_RAW_*.zarr")
def S1_L0_EW_ZARR(request):
    """Path to a zarr S1 EW LEVEL 0 product"""
    return request.param


@glob_fixture("S1*_EW_RAW_*.zip", protocols=["zip"])
def S1_L0_EW_ZIP(request):
    """Path to a zipped SAFE S1 EW LEVEL 0 product"""
    return request.param


# S2B_OPER_MSI_L0__DS_2BPS_20221223T230531_S20221223T220352_N05.09
# @glob_fixture("S2[A-Z]_OPER_MSI_L0__DS_[0-9A-Z]{4}_[0-9]{8}T[0-9]{6}_S[0-9]{8}T[0-9]{6}_N[0-9]{2}\.[0-9]{2}[^zarr]")
@glob_fixture("S2*_OPER_MSI_L0__DS_*_*_N*[!.zarr]")
def S2_L0(request):
    """Path to a S2 LEVEL 0 product"""
    return request.param


@glob_fixture("S2*_*_0_*.zip", protocols=["zip"])
def S2_L0_ZIP(request):
    """Path to a S2 LEVEL 0 product"""
    return request.param


@glob_fixture("S3[A|B|C|D]_OL_0_*.SEN3")
def S3_L0_OL(request):
    """Path to a S3 LEVEL 0 product"""
    return request.param


@glob_fixture("S3[A|B|C|D]_SL_0_*.SEN3")
def S3_L0_SL(request):
    """Path to a S3 LEVEL 0 product"""
    return request.param


@glob_fixture("S3[A|B|C|D]_MW_0_*.SEN3")
def S3_L0_MW(request):
    """Path to a S3 LEVEL 0 product"""
    return request.param


@glob_fixture("S3[A|B|C|D]_SR_0_*.SEN3")
def S3_L0_SR(request):
    """Path to a S3 LEVEL 0 product"""
    return request.param


@glob_fixture("S3*_OL_0_*.zip", protocols=["zip"])
def S3_L0_OL_ZIP(request):
    """Path to a S3 LEVEL 0 product"""
    return request.param


@glob_fixture("S3*_SL_0_*.zip", protocols=["zip"])
def S3_L0_SL_ZIP(request):
    """Path to a S3 LEVEL 0 product"""
    return request.param


@glob_fixture("S3*_SR_0_*.zip", protocols=["zip"])
def S3_L0_SR_ZIP(request):
    """Path to a S3 LEVEL 0 product"""
    return request.param


@glob_fixture("S3*_MW_0_*.zip", protocols=["zip"])
def S3_L0_MW_ZIP(request):
    """Path to a S3 LEVEL 0 product"""
    return request.param


@glob_fixture("S3*_OL_0_*.zarr")
def S3_L0_OL_ZARR(request):
    """Path to a S3 LEVEL 0 product"""
    return request.param


@glob_fixture("S3*_SR_0_*.zarr")
def S3_L0_SR_ZARR(request):
    """Path to a S3 LEVEL 0 product"""
    return request.param


@glob_fixture("S3*_MW_0_*.zarr")
def S3_L0_MW_ZARR(request):
    """Path to a S3 LEVEL 0 product"""
    return request.param


@glob_fixture("S3*_SL_0_*.zarr")
def S3_L0_SL_ZARR(request):
    """Path to a S3 LEVEL 0 product"""


# ############# S1 ##############
@pytest.fixture
def FAKE_S1_IW_SLC(EMBEDED_TEST_DATA_FOLDER):
    return os.path.join(
        EMBEDED_TEST_DATA_FOLDER,
        "FAKE",
        "S1A_IW_SLC__1SDV_20240926T060410_20240926T060432_055832_06D2A3_30C8.SAFE",
    )


@glob_fixture("S1?*_GRD?_1*.SAFE")
def S1_L1_GRD(request):
    """Path to a S1 LEVEL 1 product"""
    return request.param


@glob_fixture("S1?*_GRD?_1*.zarr")
def S1_L1_GRD_ZARR(request):
    """Path to a S1 LEVEL 1 product"""
    return request.param


@glob_fixture("S1?*_GRD?_1*[!.zarr][!.SAFE].zip", protocols=["zip"])
def S1_L1_GRD_ZIP(request):
    """Path to a S1 LEVEL 1 product in zip format"""
    return request.param


@glob_fixture("S1?*SLC__1*.SAFE")
def S1_L1_SLC(request):
    """Path to a S1 LEVEL 1 product"""
    return request.param


@glob_fixture("S1?*SLC__1*.zarr")
def S1_L1_SLC_ZARR(request):
    """Path to a S1 LEVEL 1 product"""
    return request.param


@glob_fixture("S1?*SLC__1*[!.zarr][!.SAFE].zip", protocols=["zip"])
def S1_L1_SLC_ZIP(request):
    """Path to a S1 LEVEL 1 product in zip format"""
    return request.param


@glob_fixture("S1*_IW_OCN*[!.zarr]")
def S1_IW_OCN(request):
    """Path to a S1 OCN LEVEL 1 product"""
    return request.param


@glob_fixture("S1*_IW_OCN*[!.zarr][!.SAFE].zip", protocols=["zip"])
def S1_IW_OCN_ZIP(request):
    """Path to a S1 OCN LEVEL 1 product"""
    return request.param


@glob_fixture("S1*_S[1-6]_OCN*[!.zarr]")
def S1_SM_OCN(request):
    """Path to a S1 OCN LEVEL 1 product"""
    return request.param


@glob_fixture("S1*_S[1-6]_OCN*[!.zarr][!.SAFE].zip", protocols=["zip"])
def S1_SM_OCN_ZIP(request):
    """Path to a S1 OCN LEVEL 1 product"""
    return request.param


# ############# S2 ##############
@pytest.fixture
def FAKE_S2_MSIL0(EMBEDED_TEST_DATA_FOLDER):
    return os.path.join(
        EMBEDED_TEST_DATA_FOLDER,
        "FAKE",
        "S2B_OPER_MSI_L0__DS_2BPS_20221223T230531_S20221223T220352_N05.09",
    )


@glob_fixture("S2*_MSIL1C*.SAFE")
def S2_MSIL1C(request):
    """Path to a S2 MSIL1C LEVEL 1 product"""
    return request.param


@glob_fixture("S2*_MSIL1C*[!.zarr][!.SAFE].zip", protocols=["zip"])
def S2_MSIL1C_ZIP(request):
    """Path to a S2 MSIL1C LEVEL 1 product in zip format"""
    return request.param


@glob_fixture("S2*_MSIL2A*.SAFE")
def S2_MSIL2A(request):
    """Path to a S2 MSIL2A LEVEL 2 product"""
    return request.param


@glob_fixture("S2*_MSIL2A*[!.zarr][!.SAFE].zip", protocols=["zip"])
def S2_MSIL2A_ZIP(request):
    """Path to a S2 MSIL2A LEVEL 2 product in zip format"""
    return request.param


# zarr products
@glob_fixture("S2*_MSIL1C_*.zarr.zip", protocols=["zip"])
def S2_MSIL1C_ZARR_ZIP(request):
    """Path to a S2 MSIL1C LEVEL 2 product in zarr zip format"""
    return request.param


@glob_fixture("S2*_MSIL2A*[!.SAFE].zarr.zip", protocols=["zip"])
def S2_MSIL2A_ZARR_ZIP(request):
    """Path to a S2 MSIL2A LEVEL 2 product in zarr zip format"""
    return request.param


# ############# S3 ##############


@glob_fixture("S3*_OL_1_ERR*.SEN3")
def S3OLCERR(request):
    """Path to a S3 OL LEVEL 1 product"""
    return request.param


@glob_fixture("S3*_OL_1_ERR*[!.zarr][!.SAFE].zip", protocols=["zip"])
def S3OLCERR_ZIP(request):
    """Path to a S3 OL LEVEL 1 product"""
    return request.param


@glob_fixture("S3*_OL_1_EFR*[!.zarr][!.SAFE].zip", protocols=["zip"])
def S3_OL_1_ZIP(request):
    """Path to a S3 OL LEVEL 1 product"""
    return request.param


@glob_fixture("S3*_OL_1_ERR*.SEN3")
def S3_OL_1(request):
    """Path to a S3 OL LEVEL 1 product"""
    return request.param


@glob_fixture("S3*_OL_2_L*R*[!.zarr][!.SAFE].zip", protocols=["zip"])
def S3_OL_2_ZIP(request):
    """Path to a S3 OL LEVEL 2 product"""
    return request.param


@glob_fixture("S3*_OL_2_L*R*.SEN3")
def S3_OL_2(request):
    """Path to a S3 OL LEVEL 2 product"""
    return request.param


@glob_fixture("S3*_SL_1_RBT*.SEN3")
def S3_SL_1_RBT(request):
    """Path to a S3 SL 1 RBT product"""
    return request.param


@glob_fixture("S3*_SL_1_RBT*[!.zarr][!.SAFE].zip", protocols=["zip"])
def S3_SL_1_RBT_ZIP(request):
    """"""
    return request.param


@glob_fixture("S3*_SL_2_FRP*.SEN3")
def S3SLSFRP(request):
    """Path to a S3 SL 2 LST product"""
    return request.param


@glob_fixture("S3*_SL_2_FRP*[!.zarr][!.SAFE].zip", protocols=["zip"])
def S3SLSFRP_ZIP(request):
    """Path to a S3 SL 2 LST product"""
    return request.param


@glob_fixture("S3*_SL_2_LST*.SEN3")
def S3_SL_2_LST(request):
    """Path to a S3 SL 2 LST product"""
    return request.param


@glob_fixture("S3*_SL_2_LST*[!.zarr][!.SAFE].zip", protocols=["zip"])
def S3_SL_2_LST_ZIP(request):
    """Path to a S3 SL 2 LST product"""
    return request.param


@glob_fixture("S3*_SY_2_SYN*.SEN3")
def S3_SY_2_SYN(request):
    """Path to a S3 SY 2 SYN product"""
    return request.param


@glob_fixture("S3*_SY_2_SYN*[!.zarr][!.SAFE].zip", protocols=["zip"])
def S3_SY_2_SYN_ZIP(request):
    """Path to a S3 SY 2 SYN product"""
    return request.param


@glob_fixture("S3*_SR_1_SRA*.SEN3")
def S3_SR_1_SRA(request):
    """Path to a S3 SR 1 SRA product"""
    return request.param


@glob_fixture("S3*_SR_1_SRA*[!.zarr][!.SAFE].zip", protocols=["zip"])
def S3_SR_1_SRA_ZIP(request):
    """Path to a S3 SR 1 SRA product"""
    return request.param


@glob_fixture("S3*_SR_2_LAN_HY*.SEN3")
def S3_SR_2_LAN_HY(request):
    """Path to a S3 SR 2 LAN product"""
    return request.param


@glob_fixture("S3*_SR_2_LAN_HY*[!.zarr][!.SAFE].zip", protocols=["zip"])
def S3_SR_2_LAN_HY_ZIP(request):
    """Path to a S3 SR 2 LAN product"""
    return request.param


# ############# S3 ZARR ##############


@glob_fixture("S1*_IW_OCN*.zarr")
def S1_IW_OCN_ZARR(request):
    """Path to a S1 OCN LEVEL 1 product"""
    return request.param


@glob_fixture("S1*_IW_OCN*[!.SAFE].zarr.zip", protocols=["zip"])
def S1_IW_OCN_ZARR_ZIP(request):
    """Path to a S1 OCN LEVEL 1 product"""
    return request.param


@glob_fixture("S1*_S[1-6]_OCN*.zarr")
def S1_SM_OCN_ZARR(request):
    """Path to a S1 OCN LEVEL 1 product"""
    return request.param


@glob_fixture("S1*_S[1-6]_OCN*.zarr.zip", protocols=["zip"])
def S1_SM_OCN_ZARR_ZIP(request):
    """Path to a S1 OCN LEVEL 1 product"""
    return request.param


@glob_fixture("S2*_MSIL1C*.zarr")
def S2_MSIL1C_ZARR(request):
    """Path to a S2 MSIL1C LEVEL 1 product"""
    return request.param


@glob_fixture("S2*_MSIL2A*.zarr")
def S2_MSIL2A_ZARR(request):
    """Path to a S2 MSIL2A LEVEL 2 product"""
    return request.param


@glob_fixture("S3*_SR_0*.zarr")
def S3_SR_0_ZARR(request):
    """Path to a S3 SR LEVEL 0 zarr product"""
    return request.param


@glob_fixture("S3*_SR_1*.zarr")
def S3_SR_1_ZARR(request):
    """Path to a S3 SR LEVEL 1 zarr product"""
    return request.param


@glob_fixture("S3*_SR_2*.zarr")
def S3_SR_2_ZARR(request):
    """Path to a S3 SR LEVEL 2 zarr product"""
    return request.param


@glob_fixture("S3*_OL_0_EFR*.zarr")
def S3_OL_0_ZARR(request):
    """Path to a S3 OL LEVEL 0 product"""
    return request.param


@glob_fixture("S3*_OL_1_ERR*.zarr")
def S3OLCERR_ZARR(request):
    """Path to a S3 OL LEVEL 1 product"""
    return request.param


@glob_fixture("S3*_OL_1_EFR*.zarr")
def S3_OL_1_ZARR(request):
    """Path to a S3 OL LEVEL 1 product"""
    return request.param


@glob_fixture("S3*_OL_1_E*R*.zarr.zip")
def S3_OL_1_ZARR_ZIPP(request):
    """Path to a S3 OL LEVEL 1 product"""
    return request.param


@glob_fixture("S3*_OL_2_L*R*.zarr")
def S3_OL_2_ZARR(request):
    """Path to a S3 OL LEVEL 1 product"""
    return request.param


@glob_fixture("S3*_OL_2_L*R*.zarr.zip")
def S3_OL_2_ZARR_ZIPP(request):
    """Path to a S3 OL LEVEL 2 product"""
    return request.param


@glob_fixture("S3*_SL_0_SLT*.zarr")
def S3_SL_0_ZARR(request):
    """Path to a S3 SL LEVEL 0 product"""
    return request.param


@glob_fixture("S3*_SL_1_RBT*.zarr")
def S3_SL_1_ZARR(request):
    """Path to a S3 SL LEVEL 1 product"""
    return request.param


@glob_fixture("S3*_SL_1_RBT*.zarr.zip")
def S3_SL_1_ZARR_ZIP(request):
    """Path to a S3 SL LEVEL 1 product"""
    return request.param


@glob_fixture("S3*_SL_2_FRP*.zarr")
def S3SLSFRP_ZARR(request):
    """Path to a S3 SL LEVEL 2 product"""
    return request.param


@glob_fixture("S3*_SL_2_FRP*.zarr.zip")
def S3SLSFRP_ZARR_ZIP(request):
    """Path to a S3 SL LEVEL 2 product"""
    return request.param


@glob_fixture("S3*_SL_2_LST*.zarr")
def S3_SL_2_ZARR(request):
    """Path to a S3 SL LEVEL 2 product"""
    return request.param


@glob_fixture("S3*_SL_2_LST*.zarr.zip")
def S3_SL_2_ZARR_ZIP(request):
    """Path to a S3 SL LEVEL 2 product"""
    return request.param


@glob_fixture("S3*_SY_2_SYN*.zarr")
def S3_SY_2_ZARR(request):
    """Path to a S3 SY LEVEL 2 product"""
    return request.param


@glob_fixture("S3*_SY_2_SYN*.zarr.zip")
def S3_SY_2_ZARR_ZIP(request):
    """Path to a S3 SY LEVEL 2 product"""
    return request.param


"""
Fake
"""


@glob_fixture(
    "FAKE_S3A_OL_1_EFR____20220116T092821_20220116T093121_20220117T134858_0179_081_036_2160_LN1_O_NT_002.cog",
    with_protocol=False,
)
def FAKE_S3_OL_1_COG(request):
    return request.param


@pytest.fixture(scope="session")
def tree(EMBEDED_TEST_DATA_FOLDER: str):
    snippet_path = os.path.join(EMBEDED_TEST_DATA_FOLDER, "snippet_xfdumanifest.xml")
    with open(snippet_path) as f:
        return parse_xml(f)


# ----------------------------------#
# --------- Dask Cluster  ----------#
# ----------------------------------#


# Compatibility between function level fixture (like dask_client_all) and hypothesis.
# Note that function level fixture are estimated one for all hypothesis.
# If the function level fixture is parametized, it loop over the fixture, each sub fixture being estimated once
# for all the hypothesis. The sub_fixture get deleted before the next sub fixture is estimated.
# TLDR : it work and is necessary for my dask client. There is a test in convenience that check it.
settings.register_profile(
    "function_fixture_fast",
    deadline=timedelta(milliseconds=20000),
    max_examples=10,
    suppress_health_check=(HealthCheck.function_scoped_fixture,),
)
settings.register_profile(
    "function_fixture_slow",
    deadline=timedelta(milliseconds=5000),
    suppress_health_check=(HealthCheck.function_scoped_fixture,),
)
# The small hypothesis tests are far slower with dask distributed.
settings.load_profile("function_fixture_fast")


# ----------------------------------#
# ---------   TRIGGERING  ----------#
# ----------------------------------#
@pytest.fixture
def setup_triggering():
    # Inject into venv
    os.environ["EOPF_ROOT"] = os.path.join(PARENT_DATA_PATH, "eopf")
    os.environ["EOPF_CONFIG"] = os.path.join(EMBEDED_TEST_DATA_PATH, "config")


@pytest.fixture
def TRIGGER_YAML_HEAVY_FILE_FILLED(
    EMBEDED_TEST_DATA_FOLDER,
    FOLDER_WITH_LOGGING_CONFIGS,
    FOLDER_WITH_CONFIGS,
    OUTPUT_DIR,
    S2_MSIL2A,
    setup_triggering,
):

    trigger_filename = "trigger-heavy.yaml"
    filepath = os.path.join(EMBEDED_TEST_DATA_FOLDER, "triggering", trigger_filename)
    with open(filepath) as f:
        data = yaml.safe_load(f)

    data["io"]["output_products"][0]["path"] = os.path.join(
        OUTPUT_DIR,
        data["io"]["output_products"][0]["path"],
    )
    data["io"]["output_products"][1]["path"] = os.path.join(
        OUTPUT_DIR,
        data["io"]["output_products"][1]["path"],
    )
    data["dask_context"] = {
        "cluster_type": "local",
        "cluster_config": {"processes": True, "threads_per_worker": 1},
        "client_config": {},
        "dask_config": {
            "temporary-directory": OUTPUT_DIR,
            "distributed.worker.local_directory": OUTPUT_DIR,
        },
    }
    data["config"][0] = os.path.join(FOLDER_WITH_CONFIGS, "eopf.toml")
    data["logging"][0] = os.path.join(FOLDER_WITH_LOGGING_CONFIGS, "eopf.json")
    data["eoqc"] = {
        "config_folders": [os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol")],
    }
    output_name = os.path.join(OUTPUT_DIR, trigger_filename)
    with open(output_name, mode="w") as f:
        yaml.safe_dump(data, f)

    return output_name


@pytest.fixture
def TRIGGER_YAML_FILE_FILLED(
    EMBEDED_TEST_DATA_FOLDER,
    FOLDER_WITH_LOGGING_CONFIGS,
    FOLDER_WITH_CONFIGS,
    OUTPUT_DIR,
    S2_MSIL2A,
    setup_triggering,
):
    trigger_filename = "trigger.yaml"
    data, used_output_dir = FILL_YAML(
        EMBEDED_TEST_DATA_FOLDER,
        FOLDER_WITH_CONFIGS,
        FOLDER_WITH_LOGGING_CONFIGS,
        OUTPUT_DIR,
        S2_MSIL2A,
        trigger_filename,
    )
    output_name = os.path.join(used_output_dir, trigger_filename)
    with open(output_name, mode="w") as f:
        yaml.safe_dump(data, f)
    return output_name


@pytest.fixture
def TRIGGER_YAML_ERROR_FILE_FILLED(
    EMBEDED_TEST_DATA_FOLDER,
    FOLDER_WITH_LOGGING_CONFIGS,
    FOLDER_WITH_CONFIGS,
    OUTPUT_DIR,
    S2_MSIL2A,
    setup_triggering,
):
    trigger_filename = "trigger_error.yaml"
    data, used_output_dir = FILL_YAML(
        EMBEDED_TEST_DATA_FOLDER,
        FOLDER_WITH_CONFIGS,
        FOLDER_WITH_LOGGING_CONFIGS,
        OUTPUT_DIR,
        S2_MSIL2A,
        trigger_filename,
    )
    output_name = os.path.join(used_output_dir, trigger_filename)
    with open(output_name, mode="w") as f:
        yaml.safe_dump(data, f)
    return output_name


@pytest.fixture
def TRIGGER_YAML_BAD_OPEN_FILE_FILLED(
    EMBEDED_TEST_DATA_FOLDER,
    FOLDER_WITH_LOGGING_CONFIGS,
    FOLDER_WITH_CONFIGS,
    OUTPUT_DIR,
    S2_MSIL2A,
    setup_triggering,
):
    trigger_filename = "trigger_bad_open.yaml"
    data, used_output_dir = FILL_YAML(
        EMBEDED_TEST_DATA_FOLDER,
        FOLDER_WITH_CONFIGS,
        FOLDER_WITH_LOGGING_CONFIGS,
        OUTPUT_DIR,
        S2_MSIL2A,
        trigger_filename,
    )
    output_name = os.path.join(used_output_dir, trigger_filename)
    with open(output_name, mode="w") as f:
        yaml.safe_dump(data, f)
    return output_name


@pytest.fixture
def TRIGGER_YAML_NOT_ACCEPTED_OPEN_FILE_FILLED(
    EMBEDED_TEST_DATA_FOLDER,
    FOLDER_WITH_LOGGING_CONFIGS,
    FOLDER_WITH_CONFIGS,
    OUTPUT_DIR,
    S2_MSIL2A,
    setup_triggering,
):
    trigger_filename = "trigger_not_accepted_open.yaml"
    data, used_output_dir = FILL_YAML(
        EMBEDED_TEST_DATA_FOLDER,
        FOLDER_WITH_CONFIGS,
        FOLDER_WITH_LOGGING_CONFIGS,
        OUTPUT_DIR,
        S2_MSIL2A,
        trigger_filename,
    )
    output_name = os.path.join(used_output_dir, trigger_filename)
    with open(output_name, mode="w") as f:
        yaml.safe_dump(data, f)
    return output_name


@pytest.fixture
def TRIGGER_YAML_RELATIVE_FILLED(
    EMBEDED_TEST_DATA_FOLDER,
    FOLDER_WITH_LOGGING_CONFIGS,
    FOLDER_WITH_CONFIGS,
    OUTPUT_DIR,
    S2_MSIL2A,
    setup_triggering,
):
    trigger_filename = "trigger.yaml"
    data, used_output_dir = FILL_YAML(
        EMBEDED_TEST_DATA_FOLDER,
        FOLDER_WITH_CONFIGS,
        FOLDER_WITH_LOGGING_CONFIGS,
        OUTPUT_DIR,
        S2_MSIL2A,
        trigger_filename,
        relative=True,
    )
    output_name = os.path.join(used_output_dir, trigger_filename)
    with open(output_name, mode="w") as f:
        yaml.safe_dump(data, f)
    return output_name, used_output_dir


def FILL_YAML(
    EMBEDED_TEST_DATA_FOLDER,
    FOLDER_WITH_CONFIGS,
    FOLDER_WITH_LOGGING_CONFIGS,
    OUTPUT_DIR,
    S2_MSIL2A,
    trigger_filename,
    relative=False,
):

    # ToDO construc blosc from bloscdesc
    used_output_dir = os.path.join(
        OUTPUT_DIR,
        os.path.splitext(os.path.basename(trigger_filename))[0],
    )
    os.makedirs(used_output_dir, exist_ok=True)
    filepath = os.path.join(EMBEDED_TEST_DATA_FOLDER, "triggering", trigger_filename)
    with open(filepath) as f:
        data = yaml.safe_load(f)

    data["io"]["input_products"][0]["path"] = S2_MSIL2A
    if not relative:
        data["general_configuration"]["dask__export_graphs"] = os.path.join(
            used_output_dir,
            "graphs",
        )
        data["io"]["output_products"][0]["path"] = os.path.join(
            used_output_dir,
            data["io"]["output_products"][0]["path"],
        )
        data["io"]["output_products"][1]["path"] = os.path.join(
            used_output_dir,
            data["io"]["output_products"][1]["path"],
        )
        data["breakpoints"]["folder"] = os.path.join(
            used_output_dir,
            data["breakpoints"]["folder"],
        )
    else:
        data["general_configuration"]["dask__export_graphs"] = os.path.join(
            ".",
            "graphs",
        )
        data["io"]["output_products"][0]["path"] = os.path.join(
            ".",
            data["io"]["output_products"][0]["path"],
        )
        data["io"]["output_products"][1]["path"] = os.path.join(
            ".",
            data["io"]["output_products"][1]["path"],
        )
        data["breakpoints"]["folder"] = os.path.join(
            ".",
            data["breakpoints"]["folder"],
        )

    # data["dask_context"] = {
    #    "cluster_type": "local",
    #    "cluster_config": {"processes": True},
    #    "client_config": {},
    # }
    if relative:
        data["config"][0] = "./eopf.toml"
        data["logging"][0] = "./eopf.json"
        shutil.copy(os.path.join(FOLDER_WITH_CONFIGS, "eopf.toml"), used_output_dir)
        shutil.copy(
            os.path.join(FOLDER_WITH_LOGGING_CONFIGS, "eopf.json"),
            used_output_dir,
        )
    else:
        data["config"][0] = os.path.join(FOLDER_WITH_CONFIGS, "eopf.toml")
        data["logging"][0] = os.path.join(FOLDER_WITH_LOGGING_CONFIGS, "eopf.json")
    data["eoqc"] = {
        "config_folders": [os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol")],
    }
    return data, used_output_dir


@pytest.fixture
def TRIGGER_YAML_ERROR_BEST_EFFORT_FILE_FILLED(
    EMBEDED_TEST_DATA_FOLDER,
    FOLDER_WITH_LOGGING_CONFIGS,
    FOLDER_WITH_CONFIGS,
    OUTPUT_DIR,
    S2_MSIL2A,
    setup_triggering,
):
    trigger_filename = "trigger_error.yaml"
    data, used_output_dir = FILL_YAML(
        EMBEDED_TEST_DATA_FOLDER,
        FOLDER_WITH_CONFIGS,
        FOLDER_WITH_LOGGING_CONFIGS,
        OUTPUT_DIR,
        S2_MSIL2A,
        trigger_filename,
    )
    data["general_configuration"]["triggering__error_policy"] = "BEST_EFFORT"
    output_name = os.path.join(used_output_dir, trigger_filename)
    with open(output_name, mode="w") as f:
        yaml.safe_dump(data, f)
    return output_name


@pytest.fixture
def TRIGGER_YAML_ERROR_CRITICAL_FILE_FILLED(
    EMBEDED_TEST_DATA_FOLDER,
    FOLDER_WITH_LOGGING_CONFIGS,
    FOLDER_WITH_CONFIGS,
    OUTPUT_DIR,
    S2_MSIL2A,
    setup_triggering,
):
    trigger_filename = "trigger_error.yaml"
    data, used_output_dir = FILL_YAML(
        EMBEDED_TEST_DATA_FOLDER,
        FOLDER_WITH_CONFIGS,
        FOLDER_WITH_LOGGING_CONFIGS,
        OUTPUT_DIR,
        S2_MSIL2A,
        trigger_filename,
    )
    data["general_configuration"]["triggering__error_policy"] = "FAIL_ON_CRITICAL"
    output_name = os.path.join(used_output_dir, trigger_filename)
    with open(output_name, mode="w") as f:
        yaml.safe_dump(data, f)

    return output_name


@pytest.fixture
def TRIGGER_YAML_REGEX_FILE_FILLED(
    EMBEDED_TEST_DATA_FOLDER,
    FOLDER_WITH_LOGGING_CONFIGS,
    FOLDER_WITH_CONFIGS,
    OUTPUT_DIR,
    S2_MSIL2A,
    setup_triggering,
):
    trigger_filename = "trigger.yaml"
    data, used_output_dir = FILL_YAML(
        EMBEDED_TEST_DATA_FOLDER,
        FOLDER_WITH_CONFIGS,
        FOLDER_WITH_LOGGING_CONFIGS,
        OUTPUT_DIR,
        S2_MSIL2A,
        trigger_filename,
    )
    data["io"]["input_products"][0]["path"] = TEST_DATA_PATH
    data["io"]["input_products"][0].update(
        {
            "regex": "S2*_MSIL2A*.SAFE",
            "multiplicity": "exactly_one",
        },
    )
    data["io"]["input_products"][0]["engine"] = "safe"
    data["io"]["input_products"][0]["type"] = "regex"
    output_name = os.path.join(used_output_dir, trigger_filename)
    with open(output_name, mode="w") as f:
        yaml.safe_dump(data, f)

    return output_name


@pytest.fixture
def TRIGGER_YAML_DATATREE_FILE_FILLED(
    EMBEDED_TEST_DATA_FOLDER,
    FOLDER_WITH_LOGGING_CONFIGS,
    FOLDER_WITH_CONFIGS,
    OUTPUT_DIR,
    S2_MSIL2A,
    setup_triggering,
):
    trigger_filename = "trigger.yaml"
    data, used_output_dir = FILL_YAML(
        EMBEDED_TEST_DATA_FOLDER,
        FOLDER_WITH_CONFIGS,
        FOLDER_WITH_LOGGING_CONFIGS,
        OUTPUT_DIR,
        S2_MSIL2A,
        trigger_filename,
    )
    data["general_configuration"]["triggering__use_datatree"] = True
    data["general_configuration"]["triggering__validate_run"] = True
    data["general_configuration"]["dask__export_graphs"] = os.path.join(
        used_output_dir,
        "graphs",
    )
    data["general_configuration"]["triggering__use_default_filename"] = True
    data["io"]["input_products"][0]["path"] = S2_MSIL2A
    data["io"]["output_products"][0]["path"] = os.path.join(
        used_output_dir,
        data["io"]["output_products"][0]["path"],
    )
    data["io"]["output_products"][0]["opening_mode"] = "w-"
    data["io"]["output_products"][1]["path"] = os.path.join(
        used_output_dir,
        data["io"]["output_products"][1]["path"],
    )
    data["io"]["output_products"][1]["opening_mode"] = "w-"
    data["breakpoints"]["folder"] = os.path.join(
        used_output_dir,
        data["breakpoints"]["folder"] + "_datatree",
    )
    output_name = os.path.join(used_output_dir, trigger_filename)
    with open(output_name, mode="w") as f:
        yaml.safe_dump(data, f)
    return output_name


@pytest.fixture
def TRIGGER_YAML_CONTAINER_FILE_FILLED(
    EMBEDED_TEST_DATA_FOLDER,
    FOLDER_WITH_LOGGING_CONFIGS,
    FOLDER_WITH_CONFIGS,
    OUTPUT_DIR,
    S2_MSIL2A,
    setup_triggering,
):
    trigger_filename = "trigger_container.yaml"
    data, used_output_dir = FILL_YAML(
        EMBEDED_TEST_DATA_FOLDER,
        FOLDER_WITH_CONFIGS,
        FOLDER_WITH_LOGGING_CONFIGS,
        OUTPUT_DIR,
        S2_MSIL2A,
        trigger_filename,
    )
    data["breakpoints"]["folder"] = os.path.join(
        used_output_dir,
        data["breakpoints"]["folder"] + "_container",
    )
    output_name = os.path.join(used_output_dir, trigger_filename)
    with open(output_name, mode="w") as f:
        yaml.safe_dump(data, f)

    return output_name


@pytest.fixture
def TRIGGER_YAML_S3_FILE_FILLED(
    EMBEDED_TEST_DATA_FOLDER,
    FOLDER_WITH_LOGGING_CONFIGS,
    FOLDER_WITH_CONFIGS,
    OUTPUT_DIR,
    setup_triggering,
    s3_test_data,
    s3_output_test_data,
    s3_config_real,
    s3_output_config_real,
):
    trigger_filename = "trigger.yaml"
    data, used_output_dir = FILL_YAML(
        EMBEDED_TEST_DATA_FOLDER,
        FOLDER_WITH_CONFIGS,
        FOLDER_WITH_LOGGING_CONFIGS,
        OUTPUT_DIR,
        S2_MSIL2A,
        trigger_filename,
    )
    data["io"]["input_products"][0]["path"] = f"{s3_test_data[0]}://{s3_test_data[1]}/olci_zarr_test.zarr"
    data["io"]["input_products"][0]["reader_params"] = {
        "storage_options": s3_config_real,
    }
    data["io"]["input_products"][0]["engine"] = "zarr"
    data["io"]["output_products"][0]["path"] = (
        f"{s3_output_test_data[0]}://{s3_output_test_data[1]}/{str(uuid.uuid4())}/olci_zarr_test_cpy_trigg.zarr"
    )
    data["io"]["input_products"][0]["writer_params"] = {
        "storage_options": s3_output_config_real,
    }
    data["breakpoints"]["folder"] = os.path.join(
        used_output_dir,
        data["breakpoints"]["folder"],
    )
    data["io"]["output_products"][0]["writer_params"] = {
        "storage_options": s3_output_config_real,
    }
    data["io"]["output_products"][0]["opening_mode"] = "w"
    output_name = os.path.join(used_output_dir, "triggers3.yaml")
    with open(output_name, mode="w") as f:
        yaml.safe_dump(data, f)

    return output_name


@pytest.fixture
def TRIGGER_YAML_TEMPLATE(
    TEST_DATA_FAKE_SECRET,
    setup_triggering,
):
    return TRIGGER_TEMPLATE_PATH


@pytest.fixture
def TEST_DATA_SECRET(OUTPUT_DIR, s3_output_config_real):
    test_data_secret = {"test_data": s3_output_config_real}
    with (AnyPath.cast(OUTPUT_DIR) / "test_data_secret.json").open("w") as f:
        json.dump(test_data_secret, f)
    EOConfiguration().load_secret_file(
        os.path.join(OUTPUT_DIR, "test_data_secret.json"),
    )
    return AnyPath.cast(OUTPUT_DIR) / "test_data_secret.json"


@pytest.fixture
def TEST_DATA_FAKE_SECRET(OUTPUT_DIR, s3_config_fake):
    test_data_secret = {"test_data": s3_config_fake}
    with (AnyPath.cast(OUTPUT_DIR) / "test_data_fake_secret.json").open("w") as f:
        json.dump(test_data_secret, f)
    EOConfiguration().load_secret_file(
        os.path.join(OUTPUT_DIR, "test_data_fake_secret.json"),
    )
    return AnyPath.cast(OUTPUT_DIR) / "test_data_fake_secret.json"


@pytest.fixture(scope="module")
def FOLDER_WITH_CONFIGS(EMBEDED_TEST_DATA_FOLDER):
    return os.path.join(EMBEDED_TEST_DATA_FOLDER, "config")


@pytest.fixture(scope="module")
def FOLDER_WITH_LOGGING_CONFIGS(EMBEDED_TEST_DATA_FOLDER):
    return os.path.join(EMBEDED_TEST_DATA_FOLDER, "logging")


@pytest.fixture(autouse=True, scope="module")
def setup_log_and_conf(
    request,
    FOLDER_WITH_CONFIGS,
    FOLDER_WITH_LOGGING_CONFIGS,
    EMBEDED_TEST_DATA_FOLDER,
):
    if "no_autouse_fixture" in request.keywords:
        # Skip applying the fixture for this test
        yield
        return
    print("Start log and conf setup")
    from eopf.config.config import EOConfiguration

    # Deactivate automatic 'dask.distributed' scheduler search as this one is deactivated
    dask.config.set(scheduler=None)
    conf = EOConfiguration()
    conf.clear_loaded_configurations()
    # TODO : These have been added by the conf test, unregister requirement param might be needed at some point
    conf["foo2"] = "truc"
    conf["foonodefaults"] = "machin"
    conf["foo1"] = "truc"
    conf.load_file(os.path.join(FOLDER_WITH_CONFIGS, "eopf.toml"))
    conf.register_requested_parameter("logging__folder", FOLDER_WITH_LOGGING_CONFIGS)
    conf.register_requested_parameter("logging__level", "DEBUG")
    # conf.register_requested_parameter(
    #    "qualitycontrol__folder",
    #    os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol"),
    # )
    conf.register_requested_parameter(
        "model__folder",
        default_value=os.path.join(EMBEDED_TEST_DATA_FOLDER, "product", "models"),
    )
    conf["model__folder"] = os.path.join(EMBEDED_TEST_DATA_FOLDER, "product", "models")
    conf.register_requested_parameter(
        "dask_utils__compute__step",
        9999,
        True,
        description="Number of dask future computed simultaneously in dask_utils",
    )
    eo_logging = EOLogging()
    eo_logging.reset()
    eo_logging.enable_default_conf()
    eo_logging.get_logger("eopf")

    print(f"Available conf : {conf.param_list_available}")

    yield

    conf.clear_loaded_configurations()

    eo_logging.reset()
    print("Finished log and conf setup")


@pytest.fixture(scope="function")
def dask_context(
    setup_log_and_conf,
    FOLDER_WITH_CONFIGS,
    FOLDER_WITH_LOGGING_CONFIGS,
    EMBEDED_TEST_DATA_FOLDER,
):
    with init_from_eo_configuration() as ctx:
        print(f"DASK Context : {ctx}")
        yield ctx
    # Deactivate automatic 'dask.distributed' scheduler search as this one is deactivated
    dask.config.set(scheduler=None)


@pytest.fixture(scope="function")
def dask_context_processes(
    setup_log_and_conf,
    FOLDER_WITH_CONFIGS,
    FOLDER_WITH_LOGGING_CONFIGS,
    EMBEDED_TEST_DATA_FOLDER,
):
    with DaskContext(
        cluster_type=ClusterType.LOCAL,
        cluster_config={
            "processes": True,
            "n_workers": 2,
            "threads_per_worker": 1,
            "scheduler_port": 0,
            "dashboard_address": 0,  # random dashboard port
        },
    ) as ctx:
        print(f"DASK Context : {ctx}")
        print_dask_client_cluster_info(ctx.client)
        yield ctx

    # Deactivate automatic 'dask.distributed' scheduler search as this one is deactivated
    dask.config.set(scheduler=None)


@pytest.fixture(scope="function")
def dask_context_threads(
    setup_log_and_conf,
    FOLDER_WITH_CONFIGS,
    FOLDER_WITH_LOGGING_CONFIGS,
    EMBEDED_TEST_DATA_FOLDER,
):
    with DaskContext(
        cluster_type=ClusterType.LOCAL,
        cluster_config={"processes": True, "n_workers": 1, "threads_per_worker": 2},
    ) as ctx:
        print(f"DASK Context : {ctx}")
        print_dask_client_cluster_info(ctx.client)
        yield ctx

    # Deactivate automatic 'dask.distributed' scheduler search as this one is deactivated
    dask.config.set(scheduler=None)


@pytest.fixture(scope="function")
def dask_gateway_context(
    setup_log_and_conf,
    FOLDER_WITH_CONFIGS,
    FOLDER_WITH_LOGGING_CONFIGS,
    EMBEDED_TEST_DATA_FOLDER,
):
    dask_gateway_address = os.getenv("DASK_GATEWAY__ADDRESS")
    jupyterhub_api_token = os.getenv("JUPYTERHUB_API_TOKEN")

    if dask_gateway_address is None or jupyterhub_api_token is None:
        raise Exception("Missing DASK_GATEWAY__ADDRESS or JUPYTERHUB_API_TOKEN")

    with DaskContext(
        cluster_type=ClusterType.GATEWAY,
        cluster_config={
            "address": dask_gateway_address,
            "auth": {"type": "jupyterhub", "api_token": jupyterhub_api_token},
            "image": "registry.eopf.copernicus.eu/cpm/eopf-cpm:latest",
            "worker_memory": 4,
            "n_workers": 8,
            "scheduler_port": 0,
            "dashboard_address": 0,  # random dashboard port
        },
        client_config={"timeout": "320s"},
    ) as ctx:
        print(f"DASK Context : {ctx}")
        yield ctx
    # Deactivate automatic 'dask.distributed' scheduler search as this one is deactivated
    dask.config.set(scheduler=None)


@pytest.fixture
def fake_quality_product():
    product = init_datatree("test")
    product.attrs.setdefault("stac_discovery", {}).setdefault("properties", {})["product:type"] = "FAKEONE"
    product["measurements/radiance/oa01_radiance"] = dask.array.ones((1000, 1000), (250, 250)) * 2048
    product["measurements/radiance/oa01_radiance"].attrs["long_name"] = "truc"
    product["measurements/radiance/oa01_radiance"].attrs["short_name"] = "oa01_radiance"
    product["measurements/radiance/oa01_radiance"].attrs["dtype"] = "truc"
    # need to set it to data to make the exact comparison
    product["measurements/radiance/oa01_radiance"].data.attrs["long_name"] = "truc"
    product["measurements/radiance/oa01_radiance"].data.attrs["short_name"] = "oa01_radiance"
    product["measurements/radiance/oa01_radiance"].data.attrs["dtype"] = "truc"
    product["measurements/radiance/oa02_radiance"] = dask.array.ones((1000, 1000), (250, 250)) * 2048
    product["measurements/radiance/oa02_radiance"].attrs["long_name"] = "truc"
    product["measurements/radiance/oa02_radiance"].attrs["short_name"] = "oa02_radiance"
    product["measurements/radiance/oa02_radiance"].attrs["dtype"] = "truc"
    product["measurements/radiance/oa02_radiance"].data.attrs["long_name"] = "truc"
    product["measurements/radiance/oa02_radiance"].data.attrs["short_name"] = "oa02_radiance"
    product["measurements/radiance/oa02_radiance"].data.attrs["dtype"] = "truc"
    product["measurements/empty_group/empty"] = dask.array.ones((10, 10), (10, 10)) * 2048
    product["measurements/empty_group/empty"].attrs["long_name"] = "truc"
    product["measurements/empty_group/empty"].attrs["short_name"] = "truc"
    product["measurements/empty_group/empty"].attrs["dtype"] = "truc"
    product["measurements/empty_group/empty"].data.attrs["long_name"] = "truc"
    product["measurements/empty_group/empty"].data.attrs["short_name"] = "truc"
    product["measurements/empty_group/empty"].data.attrs["dtype"] = "truc"

    product.short_names = {
        "oa01_radiance": "measurements/radiance/oa01_radiance",
        "oa02_radiance": "measurements/radiance/oa02_radiance",
    }
    product.attrs["other_metadata"].update(
        {
            "radiance_coeff": 2.03,
            "absolute_orbit_number": 12,
            "datatake_type": "INS-NOBS",
        },
    )
    product.attrs["stac_discovery"] = {
        "type": "Feature",
        "stac_version": "1.1.0",
        "stac_extensions": [
            "https://cs-si.github.io/eopf-stac-extension/v1.2.0/schema.json",
            "https://stac-extensions.github.io/sat/v1.0.0/schema.json",
            "https://stac-extensions.github.io/product/v0.1.0/schema.json",
            "https://stac-extensions.github.io/processing/v1.2.0/schema.json",
        ],
        "id": "S3A_SL_2_LST____20220614T130003_20220614T130503_20220614T135543_0299_086_238",
        "geometry": {
            "coordinates": [
                [
                    [50.28376, -13.843143],
                    [47.965759, -13.308908],
                    [48.387905, -11.565237],
                    [50.69191, -12.0927],
                    [50.28376, -13.843143],
                ],
            ],
            "type": "Polygon",
        },
        "gsd": "1000",
        "bbox": [50.69191, -13.843143, 47.965759, -11.565237],
        "properties": {
            "collection": "004.06.00",
            "datetime": None,
            "start_datetime": "2022-06-14T13:00:43.45Z",
            "end_datetime": "2022-06-14T13:12:40.45Z",
            "created": "2022-06-14T13:57:37Z",
            "instruments": ["slstr"],
            "constellation": "sentinel-3",
            "product:timeliness_category": "NR",
            "mission": "copernicus",
            "platform": "sentinel-3A",
            "sat:anx_datetime": "2022-06-14T12:40:20.457854",
            "sat:absolute_orbit": 32936,
            "sat:relative_orbit": 238,
            "sat:orbit_state": "ascending",
            "sat:platform_international_designator": "2016-011A",
            "eopf:instrument_mode": "INS-NOBS",
            "eopf:datatake_id": "350542",
            "product:type": "FAKEONE",
            "product:timeliness": "PT1H30M",
            "processing:version": "1.1",
            "processing:datetime": "2022-06-14T13:57:37Z",
            "processing:facility": "ESA S3MPC",
            "processing:software": {"Sentinel-1 IPF": "002.71"},
            "processing:level": "L2",
            "providers": [
                {"name": "S3MPC", "roles": ["processor"]},
                {"name": "ACRI-ST", "roles": ["producer"]},
            ],
        },
        "links": [
            {"rel": "self", "href": "./.zattrs.json", "type": "application/json"},
        ],
        "assets": {},
    }

    product.attrs["other_metadata"]["integration_time"] = {}
    for b in (
        "b01",
        "b02",
        "b03",
        "b04",
        "b05",
        "b06",
        "b07",
        "b08",
        "B8a",
        "b09",
        "b10",
        "b11",
        "b12",
    ):
        product.attrs["other_metadata"]["integration_time"][b] = 1.30

    product.attrs["processing_history"] = {
        "Level-1 Product": [
            {
                "processor": "L1.1 processor",
                "version": "2.2",
                "facility": "ESA-ESRIN",
                "time": "2022-06-14T13:10:43.459284Z",
                "inputs": ["SXX_L0.SAFE"],
                "outputs": ["SXX_L1-1.SAFE"],
                "adfs": ["ADF_L1.SAFE"],
            },
            {
                "processor": "L1.2 processor",
                "version": "2.2",
                "facility": "ESA-ESRIN",
                "time": "2022-06-14T13:15:43.459284Z",
                "inputs": ["SXX_L1-1.SAFE"],
                "outputs": ["SXX_L1-2.SAFE"],
                "adfs": ["ADF_L1.SAFE"],
            },
        ],
        "Level-0 Product": [
            {
                "processor": "L0 processor",
                "version": "2.1",
                "facility": "ESA-ESRIN",
                "time": "2022-06-14T13:03:43.459284Z",
                "inputs": ["sat_data.SAFE"],
                "outputs": ["SXX_L0.SAFE"],
                "adfs": ["ADF_L0.SAFE"],
            },
        ],
    }
    print("in fixture !!!")
    print(repr(product))
    return product


@pytest.fixture
def fake_quality_datatree():
    product = DataTree(name="test")
    product.product_type = "FAKEONE"
    # Create groups
    product["measurements"] = DataTree(name="measurements")
    product["measurements/radiance"] = DataTree(name="radiance")
    product["measurements/empty_group"] = DataTree(name="empty_group")

    # --- OA01 ---
    oa01 = xr.DataArray(
        da.ones((1000, 1000), chunks=(250, 250)) * 2048,
        name="oa01_radiance",
    )
    oa01.attrs.update(
        {
            "long_name": "truc",
            "short_name": "oa01_radiance",
            "dtype": "truc",
        },
    )

    # --- OA02 ---
    oa02 = xr.DataArray(
        da.ones((1000, 1000), chunks=(250, 250)) * 2048,
        name="oa02_radiance",
    )
    oa02.attrs.update(
        {
            "long_name": "truc",
            "short_name": "oa02_radiance",
            "dtype": "truc",
        },
    )

    # --- Empty group variable ---
    empty = xr.DataArray(
        da.ones((10, 10), chunks=(10, 10)) * 2048,
        name="empty",
    )
    empty.attrs.update(
        {
            "long_name": "truc",
            "short_name": "truc",
            "dtype": "truc",
        },
    )

    product["measurements/radiance/oa01_radiance"] = oa01
    product["measurements/radiance/oa02_radiance"] = oa02
    product["measurements/empty_group/empty"] = empty

    product.attrs["other_metadata"] = {
        "radiance_coeff": 2.03,
        "absolute_orbit_number": 12,
        "datatake_type": "INS-NOBS",
        "eopf_category": "eoproduct",
    }
    product.attrs["stac_discovery"] = {
        "type": "Feature",
        "stac_version": "1.1.0",
        "stac_extensions": [
            "https://cs-si.github.io/eopf-stac-extension/v1.2.0/schema.json",
            "https://stac-extensions.github.io/sat/v1.0.0/schema.json",
            "https://stac-extensions.github.io/product/v0.1.0/schema.json",
            "https://stac-extensions.github.io/processing/v1.2.0/schema.json",
        ],
        "id": "S3A_SL_2_LST____20220614T130003_20220614T130503_20220614T135543_0299_086_238",
        "geometry": {
            "coordinates": [
                [
                    [50.28376, -13.843143],
                    [47.965759, -13.308908],
                    [48.387905, -11.565237],
                    [50.69191, -12.0927],
                    [50.28376, -13.843143],
                ],
            ],
            "type": "Polygon",
        },
        "gsd": "1000",
        "bbox": [50.69191, -13.843143, 47.965759, -11.565237],
        "properties": {
            "collection": "004.06.00",
            "datetime": None,
            "start_datetime": "2022-06-14T13:00:43.45Z",
            "end_datetime": "2022-06-14T13:12:40.45Z",
            "created": "2022-06-14T13:57:37Z",
            "instruments": ["slstr"],
            "constellation": "sentinel-3",
            "product:timeliness_category": "NR",
            "mission": "copernicus",
            "platform": "sentinel-3A",
            "sat:anx_datetime": "2022-06-14T12:40:20.457854",
            "sat:absolute_orbit": 32936,
            "sat:relative_orbit": 238,
            "sat:orbit_state": "ascending",
            "sat:platform_international_designator": "2016-011A",
            "eopf:instrument_mode": "INS-NOBS",
            "eopf:datatake_id": "350542",
            "product:type": "FAKEONE",
            "product:timeliness": "PT1H30M",
            "processing:version": "1.1",
            "processing:datetime": "2022-06-14T13:57:37Z",
            "processing:facility": "ESA S3MPC",
            "processing:software": {"Sentinel-1 IPF": "002.71"},
            "processing:level": "L2",
            "providers": [
                {"name": "S3MPC", "roles": ["processor"]},
                {"name": "ACRI-ST", "roles": ["producer"]},
            ],
        },
        "links": [
            {"rel": "self", "href": "./.zattrs.json", "type": "application/json"},
        ],
        "assets": {},
    }

    product.attrs["other_metadata"]["integration_time"] = {}
    for b in (
        "b01",
        "b02",
        "b03",
        "b04",
        "b05",
        "b06",
        "b07",
        "b08",
        "B8a",
        "b09",
        "b10",
        "b11",
        "b12",
    ):
        product.attrs["other_metadata"]["integration_time"][b] = 1.30

    product.attrs["processing_history"] = {
        "Level-1 Product": [
            {
                "processor": "L1.1 processor",
                "version": "2.2",
                "facility": "ESA-ESRIN",
                "time": "2022-06-14T13:15:43.459284Z",
                "inputs": ["SXX_L0.SAFE"],
                "outputs": ["SXX_L1-1.SAFE"],
                "adfs": ["ADF_L1.SAFE"],
            },
            {
                "processor": "L1.2 processor",
                "version": "2.2",
                "facility": "ESA-ESRIN",
                "time": "2022-06-14T13:10:43.459284Z",
                "inputs": ["SXX_L1-1.SAFE"],
                "outputs": ["SXX_L1-2.SAFE"],
                "adfs": ["ADF_L1.SAFE"],
            },
        ],
        "Level-0 Product": [
            {
                "processor": "L0 processor",
                "version": "2.1",
                "facility": "ESA-ESRIN",
                "time": "2022-06-14T13:03:43.459284Z",
                "inputs": ["sat_data.SAFE"],
                "outputs": ["SXX_L0.SAFE"],
                "adfs": ["ADF_L0.SAFE"],
            },
        ],
    }
    product.cpm.update_short_names_from_tree()
    product.cpm.sort_processing_history()
    return product


@pytest.fixture
def fake_quality_repla_product(fake_quality_datatree):
    product = init_datatree("test")
    product.attrs = fake_quality_datatree.attrs.copy()
    product.cpm.product_type = "FAKEONEREPLA"
    return product


@pytest.fixture
def fake_quality_container(fake_quality_datatree):
    container = DataTree(name="testcont")
    container.cpm.product_kind == EOCONTAINER_CATEGORY
    container["subproduct"] = fake_quality_datatree
    container.attrs["stac_discovery"] = {
        "type": "Feature",
        "stac_version": "1.1.0",
        "stac_extensions": [
            "https://cs-si.github.io/eopf-stac-extension/v1.2.0/schema.json",
            "https://stac-extensions.github.io/sat/v1.0.0/schema.json",
            "https://stac-extensions.github.io/product/v0.1.0/schema.json",
            "https://stac-extensions.github.io/processing/v1.2.0/schema.json",
        ],
        "id": "S3A_SL_2_LST____20220614T130003_20220614T130503_20220614T135543_0299_086_238",
        "geometry": {
            "coordinates": [
                [
                    [50.28376, -13.843143],
                    [47.965759, -13.308908],
                    [48.387905, -11.565237],
                    [50.69191, -12.0927],
                ],
            ],
            "type": "Polygon",
        },
        "gsd": "1000",
        "bbox": [50.69191, -13.843143, 47.965759, -11.565237],
        "properties": {
            "collection": "004.06.00",
            "datetime": None,
            "start_datetime": "2022-06-14T13:00:43.45Z",
            "end_datetime": "2022-06-14T13:12:40.45Z",
            "created": "2022-06-14T13:57:37Z",
            "instruments": ["slstr"],
            "constellation": "sentinel-3",
            "mission": "copernicus",
            "platform": "sentinel-3A",
            "sat:anx_datetime": "2022-06-14T12:40:20.457854",
            "sat:absolute_orbit": 32936,
            "sat:relative_orbit": 238,
            "sat:orbit_state": "ascending",
            "sat:platform_international_designator": "2016-011A",
            "eopf:instrument_mode": "INS-NOBS",
            "eopf:datatake_id": "350542",
            "product:type": "FAKECONT",
            "product:timeliness": "PT1H30M",
            "processing:version": "1.1",
            "processing:datetime": "2022-06-14T13:57:37Z",
            "processing:facility": "ESA S3MPC",
            "processing:software": {"Sentinel-1 IPF": "002.71"},
            "processing:level": "L2",
            "providers": [
                {"name": "S3MPC", "roles": ["processor"]},
                {"name": "ACRI-ST", "roles": ["producer"]},
            ],
        },
        "links": [
            {"rel": "self", "href": "./.zattrs.json", "type": "application/json"},
        ],
        "assets": {},
    }

    container.cpm.product_kind = EOCONTAINER_CATEGORY
    container.cpm.product_type = "FAKECONT"

    container["subcont"] = DataTree(name="subconty")
    container["subcont"].cpm.product_type = "FAKECTONY"
    container["subcont"].cpm.product_kind = EOCONTAINER_CATEGORY
    container["subcont"].attrs["stac_discovery"] = {
        "type": "Feature",
        "stac_version": "1.1.0",
        "stac_extensions": [
            "https://cs-si.github.io/eopf-stac-extension/v1.2.0/schema.json",
            "https://stac-extensions.github.io/sat/v1.0.0/schema.json",
            "https://stac-extensions.github.io/product/v0.1.0/schema.json",
            "https://stac-extensions.github.io/processing/v1.2.0/schema.json",
        ],
        "id": "S3A_SL_2_LST____20220614T130003_20220614T130503_20220614T135543_0299_086_238",
        "geometry": {
            "coordinates": [
                [
                    [50.28376, -13.843143],
                    [47.965759, -13.308908],
                    [48.387905, -11.565237],
                    [50.69191, -12.0927],
                ],
            ],
            "type": "Polygon",
        },
        "gsd": "1000",
        "bbox": [50.69191, -13.843143, 47.965759, -11.565237],
        "properties": {
            "collection": "004.06.00",
            "datetime": None,
            "start_datetime": "2022-06-14T13:00:43.45Z",
            "end_datetime": "2022-06-14T13:12:40.45Z",
            "created": "2022-06-14T13:57:37Z",
            "instruments": ["slstr"],
            "constellation": "sentinel-3",
            "mission": "copernicus",
            "platform": "sentinel-3A",
            "sat:anx_datetime": "2022-06-14T12:40:20.457854",
            "sat:absolute_orbit": 32936,
            "sat:relative_orbit": 238,
            "sat:orbit_state": "ascending",
            "sat:platform_international_designator": "2016-011A",
            "eopf:instrument_mode": "INS-NOBS",
            "eopf:datatake_id": "350542",
            "product:type": "FAKECONTY",
            "product:timeliness": "PT1H30M",
            "processing:version": "1.1",
            "processing:datetime": "2022-06-14T13:57:37Z",
            "processing:facility": "ESA S3MPC",
            "processing:software": {"Sentinel-1 IPF": "002.71"},
            "processing:level": "L2",
            "providers": [
                {"name": "S3MPC", "roles": ["processor"]},
                {"name": "ACRI-ST", "roles": ["producer"]},
            ],
        },
        "links": [
            {"rel": "self", "href": "./.zattrs.json", "type": "application/json"},
        ],
        "assets": {},
    }

    return container


@pytest.fixture
def fake_template_product():
    product = init_datatree("test")
    product.product_type = "TEMPLATE_PRODUCT_TYPE"
    # Create groups
    product["measurements"] = DataTree(name="measurements")
    product["measurements/radiance"] = DataTree(name="radiance")
    product["measurements/empty_group"] = DataTree(name="empty_group")

    # --- OA01 ---
    oa01 = xr.DataArray(
        da.ones((1000, 1000), chunks=(250, 250)) * 2048,
        name="oa01_radiance",
    )
    oa01.attrs.update(
        {
            "long_name": "truc",
            "short_name": "oa01_radiance",
            "dtype": "truc",
        },
    )

    # --- OA02 ---
    oa02 = xr.DataArray(
        da.ones((1000, 1000), chunks=(250, 250)) * 2048,
        name="oa02_radiance",
    )
    oa02.attrs.update(
        {
            "long_name": "truc",
            "short_name": "oa02_radiance",
            "dtype": "truc",
        },
    )

    # --- Empty group variable ---
    empty = xr.DataArray(
        da.ones((10, 10), chunks=(10, 10)) * 2048,
        name="empty",
    )
    empty.attrs.update(
        {
            "long_name": "truc",
            "short_name": "truc",
            "dtype": "truc",
        },
    )

    product["measurements/radiance/oa01_radiance"] = oa01
    product["measurements/radiance/oa02_radiance"] = oa02
    product["measurements/empty_group/empty"] = empty
    product.cpm.short_names = {
        "oa01_radiance": "measurements/radiance/oa01_radiance",
        "oa02_radiance": "measurements/radiance/oa02_radiance",
    }
    product.attrs["other_metadata"] = {
        "radiance_coeff": 2.03,
        "absolute_orbit_number": 12,
        "datatake_type": "INS-NOBS",
    }
    product.attrs["stac_discovery"] = {
        "type": "Feature",
        "stac_version": "1.1.0",
        "stac_extensions": [
            "https://cs-si.github.io/eopf-stac-extension/v1.2.0/schema.json",
            "https://stac-extensions.github.io/sat/v1.0.0/schema.json",
            "https://stac-extensions.github.io/product/v0.1.0/schema.json",
            "https://stac-extensions.github.io/processing/v1.2.0/schema.json",
        ],
        "id": "S3A_SL_2_LST____20220614T130003_20220614T130503_20220614T135543_0299_086_238",
        "geometry": {
            "coordinates": [
                [
                    [50.28376, -13.843143],
                    [47.965759, -13.308908],
                    [48.387905, -11.565237],
                    [50.69191, -12.0927],
                    [50.28376, -13.843143],
                ],
            ],
            "type": "Polygon",
        },
        "gsd": "1000",
        "bbox": [50.69191, -13.843143, 47.965759, -11.565237],
        "properties": {
            "collection": "004.06.00",
            "datetime": None,
            "start_datetime": "2022-06-14T13:00:43.45Z",
            "end_datetime": "2022-06-14T13:12:40.45Z",
            "created": "2022-06-14T13:57:37Z",
            "platform": "sentinel-3A",
            "instruments": ["slstr"],
            "constellation": "sentinel-3",
            "mission": "copernicus",
            "sat:anx_datetime": "2022-06-14T12:40:20.457854",
            "sat:absolute_orbit": 32936,
            "sat:relative_orbit": 238,
            "sat:orbit_state": "ascending",
            "sat:platform_international_designator": "2016-011A",
            "eopf:instrument_mode": "INS-NOBS",
            "eopf:datatake_id": "350542",
            "product:type": "TEMPLATE_PRODUCT_TYPE",
            "processing:version": "1.1",
            "processing:datetime": "2022-06-14T13:57:37Z",
            "product:timeliness": "PT1H30M",
            "product:timeliness_category": "NRT",
            "processing:facility": "ESA S3MPC",
            "processing:software": {"Sentinel-1 IPF": "002.71"},
            "processing:level": "L2",
            "providers": [
                {"name": "S3MPC", "roles": ["processor"]},
                {"name": "ACRI-ST", "roles": ["producer"]},
            ],
        },
        "links": [
            {"rel": "self", "href": "./.zattrs.json", "type": "application/json"},
        ],
        "assets": {},
    }
    product.attrs["other_metadata"]["integration_time"] = {}
    for b in (
        "b01",
        "b02",
        "b03",
        "b04",
        "b05",
        "b06",
        "b07",
        "b08",
        "B8a",
        "b09",
        "b10",
        "b11",
        "b12",
    ):
        product.attrs["other_metadata"]["integration_time"][b] = 1.30

    product.cpm.product_kind = EOPRODUCT_CATEGORY

    return product
