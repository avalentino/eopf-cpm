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
import os
from tempfile import TemporaryDirectory

import numpy as np
import pytest
import s3fs
import xarray as xr

from eopf.common.constants import EOPF_CPM_PATH

# from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.product import EOVariable
from eopf.store.convert import convert
from eopf.store.mapping_factory import EOPFMappingFactory
from eopf.store.mapping_manager import EOPFMappingManager
from eopf.store.safe import EOSafeStore
from eopf.store.zarr import EOZarrStore

# from eopf.store.zarr import EOZarrStore


@pytest.mark.real_s3
@pytest.mark.integration
@pytest.mark.parametrize(
    ("mask_and_scale", "eopf_var_path", "legacy_file_path", "legacy_var_name", "xarray_engine", "legacy_product_url"),
    [
        (
            False,
            "measurements/lst_inadir",
            "LST_in.nc",
            "LST",
            "h5netcdf",
            "s3://cpm-input/cpm/s03/S3B_SL_2_LST____20230822T052122_20230822T052422_20230822T072255_0180_083_119_2700_PS2_O_NR_004.SEN3",  # noqa: E501
        ),
        (
            True,
            "measurements/lst_inadir",
            "LST_in.nc",
            "LST",
            "h5netcdf",
            "s3://cpm-input/cpm/s03/S3B_SL_2_LST____20230822T052122_20230822T052422_20230822T072255_0180_083_119_2700_PS2_O_NR_004.SEN3",  # noqa: E501
        ),
        (
            False,
            "quality/inadir/lst_uncertainty_atm",
            "LST_ancillary_ds.nc",
            "LST_uncertainty_locATM",
            "h5netcdf",
            "s3://cpm-input/cpm/s03/S3B_SL_2_LST____20230822T052122_20230822T052422_20230822T072255_0180_083_119_2700_PS2_O_NR_004.SEN3",  # noqa: E501
        ),
        (
            True,
            "quality/inadir/lst_uncertainty_atm",
            "LST_ancillary_ds.nc",
            "LST_uncertainty_locATM",
            "h5netcdf",
            "s3://cpm-input/cpm/s03/S3B_SL_2_LST____20230822T052122_20230822T052422_20230822T072255_0180_083_119_2700_PS2_O_NR_004.SEN3",  # noqa: E501
        ),
    ],
)
def test_EOSafeStore_mask_and_scale(
    mask_and_scale: bool,
    eopf_var_path: str,
    legacy_file_path: str,
    legacy_var_name: str,
    xarray_engine: str,
    legacy_product_url: str,
):
    s3_key = os.environ.get("S3_KEY")
    s3_secret = os.environ.get("S3_SECRET")
    s3_region = os.environ.get("S3_REGION")
    if s3_key is None or s3_secret is None or s3_region is None:
        assert False, "Failed because one of the environment variables S3_KEY, S3_SECRET or S3_REGION is missing"

    s3_config = {
        "key": s3_key,
        "secret": s3_secret,
        "client_kwargs": {"endpoint_url": "https://s3.sbg.perf.cloud.ovh.net/", "region_name": s3_region},
    }

    legacy_prod_path = AnyPath(legacy_product_url, **s3_config)
    assert legacy_prod_path.exists() is True

    mf = EOPFMappingFactory(mapping_path=AnyPath(EOPF_CPM_PATH) / "store/legacy_mapping")
    mm = EOPFMappingManager(mapping_factory=mf)
    ss = EOSafeStore(legacy_prod_path, mapping_manager=mm, mask_and_scale=mask_and_scale)
    eop = ss.load()
    eopf_var = eop[eopf_var_path]
    assert isinstance(eopf_var, EOVariable)

    # lst_inadir
    assert eopf_var.is_masked is mask_and_scale
    assert eopf_var.is_scaled is mask_and_scale

    s3_fs = s3fs.S3FileSystem(**s3_config)
    legacy_file_path = os.path.join(legacy_product_url, legacy_file_path)
    assert s3_fs.exists(legacy_file_path) is True
    with s3_fs.open(legacy_file_path, "rb") as f:
        xds = xr.open_dataset(f, engine=xarray_engine, decode_cf=mask_and_scale)
        assert legacy_var_name in xds
        xr_var = xds[legacy_var_name]
        assert isinstance(xr_var, xr.core.dataarray.DataArray)

        assert eopf_var.dtype == xr_var.dtype
        if mask_and_scale is False:
            assert np.issubdtype(eopf_var.dtype, np.integer) is True
            assert np.array_equal(eopf_var.data.data.compute(), xr_var.data, equal_nan=True)
        else:
            assert np.issubdtype(eopf_var.dtype, np.floating) is True
            assert (
                np.allclose(
                    eopf_var.data.data.compute(),
                    xr_var.data,
                    equal_nan=True,
                    rtol=np.finfo(xr_var.dtype).precision,
                )
                is True
            )

        xds.close()


@pytest.mark.real_s3
@pytest.mark.integration
@pytest.mark.parametrize(
    ("mask_and_scale", "eopf_var_path", "legacy_product_url"),
    [
        (
            False,
            "measurements/lst_inadir",
            "s3://cpm-input/cpm/s03/S3B_SL_2_LST____20230822T052122_20230822T052422_20230822T072255_0180_083_119_2700_PS2_O_NR_004.SEN3",  # noqa: E501
        ),
        (
            True,
            "measurements/lst_inadir",
            "s3://cpm-input/cpm/s03/S3B_SL_2_LST____20230822T052122_20230822T052422_20230822T072255_0180_083_119_2700_PS2_O_NR_004.SEN3",  # noqa: E501
        ),
        (
            False,
            "quality/inadir/lst_uncertainty_atm",
            "s3://cpm-input/cpm/s03/S3B_SL_2_LST____20230822T052122_20230822T052422_20230822T072255_0180_083_119_2700_PS2_O_NR_004.SEN3",  # noqa: E501
        ),
        (
            True,
            "quality/inadir/lst_uncertainty_atm",
            "s3://cpm-input/cpm/s03/S3B_SL_2_LST____20230822T052122_20230822T052422_20230822T072255_0180_083_119_2700_PS2_O_NR_004.SEN3",  # noqa: E501
        ),
        (
            False,
            "/measurements/rasters_60m/b02_60m",
            "s3://cpm-input/cpm/s02/S2A_MSIL2A_20220614T081611_N0400_R121_T36RVP_20220614T120009.SAFE",  # noqa: E501
        ),
        (
            True,
            "/measurements/rasters_60m/b02_60m",
            "s3://cpm-input/cpm/s02/S2A_MSIL2A_20220614T081611_N0400_R121_T36RVP_20220614T120009.SAFE",  # noqa: E501
        ),
        (
            False,
            "/conditions/msk_cloud_60m",
            "s3://cpm-input/cpm/s02/S2A_MSIL2A_20220614T081611_N0400_R121_T36RVP_20220614T120009.SAFE",  # noqa: E501
        ),
        (
            True,
            "/conditions/msk_cloud_60m",
            "s3://cpm-input/cpm/s02/S2A_MSIL2A_20220614T081611_N0400_R121_T36RVP_20220614T120009.SAFE",  # noqa: E501
        ),
    ],
)
def test_EOZarrStore_mask_and_scale(
    mask_and_scale: bool,
    eopf_var_path: str,
    legacy_product_url: str,
):
    s3_key = os.environ.get("S3_KEY")
    s3_secret = os.environ.get("S3_SECRET")
    s3_region = os.environ.get("S3_REGION")
    if s3_key is None or s3_secret is None or s3_region is None:
        assert False, "Failed because one of the environment variables S3_KEY, S3_SECRET or S3_REGION is missing"

    s3_config = {
        "key": s3_key,
        "secret": s3_secret,
        "client_kwargs": {"endpoint_url": "https://s3.sbg.perf.cloud.ovh.net/", "region_name": s3_region},
    }

    legacy_prod_path = AnyPath(legacy_product_url, **s3_config)
    assert legacy_prod_path.exists() is True

    tmp_dir = TemporaryDirectory(prefix="eopf-test")
    tmp_dir_path = tmp_dir.name
    zarr_path = AnyPath.cast(tmp_dir_path) / "eopf.zarr"

    mf = EOPFMappingFactory(mapping_path=AnyPath(EOPF_CPM_PATH) / "store/legacy_mapping")
    mm = EOPFMappingManager(mapping_factory=mf)
    convert(legacy_prod_path, zarr_path, mask_and_scale=mask_and_scale, source_store_kwargs={"mapping_manager": mm})

    zs = EOZarrStore(zarr_path, mask_and_scale=not mask_and_scale)
    eop = zs.load()
    eopf_var = eop[eopf_var_path]
    assert isinstance(eopf_var, EOVariable)

    eopf_var_path_parts = eopf_var_path.split("/")
    var_name = eopf_var_path_parts[-1]
    relative_group_path = os.sep.join(eopf_var_path_parts[:-1])
    absolute_group_path = zarr_path / relative_group_path
    xds = xr.open_zarr(absolute_group_path.path, decode_cf=not mask_and_scale)
    assert var_name in xds
    xr_var = xds[var_name]
    assert isinstance(xr_var, xr.core.dataarray.DataArray)

    assert np.issubdtype(eopf_var.dtype, np.floating) is True
    assert (
        np.allclose(
            eopf_var.data.data.compute(),
            xr_var.data.compute(),
            equal_nan=True,
            rtol=np.finfo(xr_var.dtype).precision,
        )
        is True
    )

    tmp_dir.cleanup()
