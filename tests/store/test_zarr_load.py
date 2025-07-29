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

import dask.array as da
import pytest
from numpy import arange

from eopf.common.constants import EOPF_CPM_PATH, OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.product import EOGroup, EOProduct, EOVariable
from eopf.store.safe import EOSafeStore
from eopf.store.zarr import EOZarrStore

INPUT_DIR = AnyPath.cast(EOPF_CPM_PATH) / "../docs/source/_data/"
OUTPUT_DIR = AnyPath.cast(EOPF_CPM_PATH) / "../tests/data/store/"


@pytest.mark.unit
@pytest.mark.need_files
@pytest.mark.parametrize(
    "legacy_product",
    [
        "S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3",
    ],
)
def test_zarr_load_scale_unscaled(legacy_product):
    """
    Check that when an EOZarrStore is loaded with mask_and_scale = True
    and was not saved previously masked and scaled,
    load method will scale the coordinates with the 'scale_factor'
    defined as per coordinates attributes.

    """
    legacy_path = AnyPath(os.path.join(INPUT_DIR.path, legacy_product))
    nameprod = legacy_product.split(".")[0]

    # load EOSafeStore with mask_and_scale=False
    safe_store = EOSafeStore(legacy_path, mask_and_scale=False)
    eop = safe_store.load(name=nameprod)
    # save to ZARR
    write_store = EOZarrStore(OUTPUT_DIR)
    write_store.open(mode=OpeningMode.CREATE_OVERWRITE)
    write_store[nameprod] = eop
    write_store.close()

    # Load the ZARR product
    zarr_product_path = OUTPUT_DIR / nameprod + ".zarr"
    assert zarr_product_path.exists()

    # load the zarr with mask_and_scale=True
    eo_ll = EOZarrStore(zarr_product_path, mask_and_scale=True).load()

    # get each coordinate of each EOVariable in measurements
    for eovname in eop._groups.get("measurements")._variables.keys():
        eop_variable = eop._groups.get("measurements")._variables[eovname]
        scalable_coords = [
            coord_name
            for coord_name in eop_variable._data.coords
            if (
                "scale_factor" in eop_variable._data.coords[coord_name].attrs
                or "add_offset" in eop_variable._data.coords[coord_name].attrs
            )
        ]
        for coord_name in scalable_coords:
            # The coordinates are scaled as per "scale_factor" and "add_offset"
            scale_factor = (
                eop._groups.get("measurements")._variables[eovname].coords[coord_name].attrs.get("scale_factor", 1.0)
            )
            add_offset = (
                eop._groups.get("measurements")._variables[eovname].coords[coord_name].attrs.get("add_offset", 0.0)
            )
            expected_data = (
                eop._groups.get("measurements")._variables[eovname].coords[coord_name].compute().data * scale_factor
                + add_offset
            )
            output_data = eo_ll._groups.get("measurements")._variables[eovname].coords[coord_name].compute().data
            assert (output_data == expected_data).all()

    # delete the zarr file
    assert zarr_product_path.exists()
    zarr_product_path.rm(recursive=True)
    assert not zarr_product_path.exists()


@pytest.mark.unit
@pytest.mark.need_files
@pytest.mark.parametrize(
    ("legacy_product", "mask_and_scale_safe", "mask_and_scale_zarr"),
    [
        (
            "S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3",
            False,
            False,
        ),
        (
            "S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3",
            True,
            False,
        ),
        (
            "S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3",
            True,
            True,
        ),
    ],
)
def test_zarr_load_mask_and_scale(legacy_product, mask_and_scale_safe, mask_and_scale_zarr):
    """
    (Test case 1)
    Check that when an EOZarrStore is loaded with mask_and_scale = False
    and was not saved previously masked and scaled (False),
    load method will not scale the coordinates with the 'scale_factor'
    defined as per coordinates attributes. (no scaling)

    (Test case 2)
    Check that when an EOZarrStore is loaded with mask_and_scale = False
    and was saved previously masked and scaled (True),
    load method will not scale the coordinates with the 'scale_factor'
    defined as per coordinates attributes. (no scaling, already scaled)

    (Test case 3)
    Check that when an EOZarrStore is loaded with mask_and_scale = True
    and was saved previously masked and scaled (True),
    load method will not scale the coordinates with the 'scale_factor'
    defined as per coordinates attributes. (no scaling, already scaled)

    """
    legacy_path = AnyPath(os.path.join(INPUT_DIR.path, legacy_product))
    nameprod = legacy_product.split(".")[0]

    # load EOSafeStore with mask_and_scale=False
    safe_store = EOSafeStore(legacy_path, mask_and_scale=mask_and_scale_safe)
    eop = safe_store.load(name=nameprod)
    # save to ZARR
    write_store = EOZarrStore(OUTPUT_DIR, mask_and_scale=mask_and_scale_zarr)
    write_store.open(mode=OpeningMode.CREATE_OVERWRITE)
    write_store[nameprod] = eop
    write_store.close()

    # Load the ZARR product
    zarr_product_path = OUTPUT_DIR / nameprod + ".zarr"
    assert zarr_product_path.exists()

    # load the zarr with mask_and_scale=True
    eo_ll = EOZarrStore(zarr_product_path, mask_and_scale=mask_and_scale_zarr).load()

    # get each coordinate of each EOVariable in measurements
    for eovname in eop._groups.get("measurements")._variables.keys():
        eop_variable = eop._groups.get("measurements")._variables[eovname]
        scalable_coords = [
            coord_name
            for coord_name in eop_variable._data.coords
            if (
                "scale_factor" in eop_variable._data.coords[coord_name].attrs
                or "add_offset" in eop_variable._data.coords[coord_name].attrs
            )
        ]
        for coord_name in scalable_coords:
            # The coordinates are not scaled; have the same values as in EOProduct loaded with EOSafeStore
            expected_data = eop._groups.get("measurements")._variables[eovname].coords[coord_name].compute().data
            output_data = eo_ll._groups.get("measurements")._variables[eovname].coords[coord_name].compute().data
            assert (output_data == expected_data).all()

    # delete the zarr file
    assert zarr_product_path.exists()
    zarr_product_path.rm(recursive=True)
    assert not zarr_product_path.exists()


@pytest.mark.unit
def test_datetime64_encoding():
    """
    Test wether datetime64 EOVariables are correctly encoded and decoded when written by the EOZarrStore
    """
    output_directory = TemporaryDirectory()

    eo_data = EOProduct(name="")
    eo_data["measurements"] = EOGroup()
    data = da.from_array(arange(1000).astype("datetime64[ns]"), chunks=100)
    reference_eov = EOVariable(data=data, dims="x")
    eo_data["measurements/time"] = reference_eov
    with EOZarrStore(url=output_directory.name).open(mode=OpeningMode.CREATE_OVERWRITE) as st:
        st["eo_data"] = eo_data

    # test by loading the EOProduct
    input_dir = os.path.join(output_directory.name, "eo_data.zarr")
    with EOZarrStore(url=input_dir).open(mode=OpeningMode.OPEN) as st:
        eo_product = st.load()
        assert eo_product.measurements.time.data.dtype == reference_eov.data.dtype

    # test by retrieving the individual variable
    with EOZarrStore(url=input_dir).open(mode=OpeningMode.OPEN) as st2:
        eov_from_zarr = st2["measurements/time"]
        assert eov_from_zarr.data.dtype == reference_eov.data.dtype

    output_directory.cleanup()
