import os

import numpy as np
import pytest
import s3fs
import xarray as xr

# from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.product import EOVariable
from eopf.store.safe import EOSafeStore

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
        "key": os.environ.get("S3_KEY"),
        "secret": os.environ.get("S3_SECRET"),
        "client_kwargs": {"endpoint_url": "https://s3.sbg.perf.cloud.ovh.net/", "region_name": s3_region},
    }

    legacy_prod_path = AnyPath(legacy_product_url, **s3_config)
    assert legacy_prod_path.exists() is True

    s3_fs = s3fs.S3FileSystem(key=s3_key, secret=s3_secret, client_kwargs=s3_config["client_kwargs"])
    legacy_file_path = os.path.join(legacy_product_url, legacy_file_path)
    assert s3_fs.exists(legacy_file_path) is True
    with s3_fs.open(legacy_file_path, "rb") as f:
        xds = xr.open_dataset(f, engine=xarray_engine, decode_cf=mask_and_scale)
        assert legacy_var_name in xds
        xr_var = xds[legacy_var_name]
        assert isinstance(xr_var, xr.core.dataarray.DataArray)

    ss = EOSafeStore(legacy_prod_path, mask_and_scale=mask_and_scale)
    eop = ss.load()
    eopf_var = eop[eopf_var_path]
    assert isinstance(eopf_var, EOVariable)

    # lst_inadir
    assert eopf_var.is_masked is mask_and_scale
    assert eopf_var.is_scaled is mask_and_scale
    if mask_and_scale is False:
        assert np.issubdtype(eopf_var.dtype, np.integer) is True
    else:
        assert np.issubdtype(eopf_var.dtype, np.floating) is True

    xds.close()
