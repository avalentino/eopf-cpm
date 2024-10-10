import pytest
from pytest_lazyfixture import lazy_fixture

from eopf import EOSafeStore, EOZarrStore, convert
from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.exceptions.errors import EOStoreProductAlreadyExistsError

import os
from eopf.common.file_utils import AnyPath
from eopf.store.safe import EOSafeStore
from eopf.common.constants import OpeningMode
from eopf.store.zarr import EOZarrStore
from eopf.common.constants import EOPF_CPM_PATH

INPUT_DIR = EOPF_CPM_PATH / "../docs/source/_data/"
OUTPUT_DIR = EOPF_CPM_PATH / "../tests/data/store/"

@pytest.mark.unit
@pytest.mark.need_files
@pytest.mark.parametrize(
    "legacy_product",
    [
        "S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3",
    ],
)
def test_create_already_exists(legacy_product):
    legacy_path = AnyPath(os.path.join(INPUT_DIR.path, legacy_product))
    nameprod = legacy_product.split('.')[0]

    safe_store = EOSafeStore(legacy_path, mask_and_scale=False)
    eop = safe_store.load(name = nameprod)
    # save to ZARR
    write_store = EOZarrStore(OUTPUT_DIR)
    write_store.open(mode=OpeningMode.CREATE_OVERWRITE)
    write_store[nameprod] = eop
    write_store.close()
    
    # Load the ZARR product
    zarr_product_path = OUTPUT_DIR / nameprod + ".zarr"
    assert zarr_product_path.exists()

    # load the zarr
    eo_ll = EOZarrStore(zarr_product_path, mask_and_scale=True).load()
    # (eo_ll["iwv"].coords["latitude"].compute().data == eop["iwv"].coords["latitude"].compute().data * eop["iwv"].coords["latitude"].attrs["scale_factor"]).all()

    # get each coordinate of each EOVariable in measurements
    for eovname in eop._groups.get('measurements')._variables.keys():
        eop_variable = eop[eovname]
        scalable_coords = [
                coord_name
                for coord_name in eop_variable._data.coords
                if (
                    "scale_factor" in eop_variable._data.coords[coord_name].attrs
                    or "add_offset" in eop_variable._data.coords[coord_name].attrs
                )
            ]
        for coord_name in scalable_coords:
            scale_factor = eop[eovname].coords[coord_name].attrs.get("scale_factor", 1.0)
            add_offset = eop[eovname].coords[coord_name].attrs.get("add_offset", 0.0)
            expected_data = eop[eovname].coords[coord_name].compute().data * scale_factor + add_offset
            output_data = eo_ll[eovname].coords[coord_name].compute().data
            assert (output_data == expected_data).all
            # assert abs(output_data - expected_data).max() == pytest.approx(0.0, abs=0.0) # 1e-9

    assert zarr_product_path.exists()
    # delete the zarr file
    zarr_product_path.rm(recursive=True)