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
from xarray import DataArray, DataTree

from eopf import EODataTreeStore
from eopf.common.constants import EOPF_CPM_PATH, OpeningMode
from eopf.common.file_utils import AnyPath

INPUT_DIR = AnyPath(EOPF_CPM_PATH) / "../docs/source/_data/"
OUTPUT_DIR = AnyPath(EOPF_CPM_PATH) / "../tests/data/store/"


@pytest.mark.unit
def test_datetime64_encoding():
    """
    Test wether datetime64 EOVariables are correctly encoded and decoded when written by the EOZarrStore
    """
    output_directory = TemporaryDirectory()

    eo_data = DataTree(name="")
    eo_data["measurements"] = DataTree()
    data = da.from_array(arange(1000).astype("datetime64[ns]"), chunks=100)
    reference_eov = DataArray(data=data, dims="x")
    eo_data["measurements/time"] = reference_eov
    st = EODataTreeStore(url=output_directory.name).open(mode=OpeningMode.CREATE)
    st.write("eo_data", eo_data)
    print(AnyPath(output_directory.name).ls())

    # test by loading the DataTree
    input_dir = os.path.join(output_directory.name, "eo_data.zarr")
    st = EODataTreeStore(url=input_dir).open(mode=OpeningMode.OPEN)
    eo_product = st.load()
    assert eo_product.measurements.time.data.dtype == reference_eov.data.dtype

    # test by retrieving the individual variable
    st2 = EODataTreeStore(url=input_dir).open(mode=OpeningMode.OPEN)
    eov_from_zarr = st2.load()["measurements/time"]
    assert eov_from_zarr.data.dtype == reference_eov.data.dtype

    output_directory.cleanup()
