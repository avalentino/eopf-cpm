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

import pytest
from pytest_lazyfixture import lazy_fixture

from eopf import EOSafeStore, EOZarrStore, convert
from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.exceptions.errors import EOStoreProductAlreadyExistsError


@pytest.mark.unit
@pytest.mark.need_files
@pytest.mark.parametrize(
    "input_path, glob_pattern",
    [
        (lazy_fixture("S3_OL_1"), "S03OLCERR*"),
    ],
)
def test_convert(
    input_path: str,
    glob_pattern,
    OUTPUT_DIR: str,
):
    convert(input_path, os.path.join(OUTPUT_DIR, "convert"))
    products = AnyPath.cast(os.path.join(OUTPUT_DIR, "convert")).glob(glob_pattern)
    assert len(products) > 0
    measurements = products[0].glob("measurements")
    assert len(measurements) == 1
    products[0].rm(recursive=True)


@pytest.mark.unit
@pytest.mark.need_files
@pytest.mark.parametrize(
    "input_path",
    [
        (lazy_fixture("S3_OL_1")),
    ],
)
def test_create_already_exists(
    input_path: str,
    OUTPUT_DIR: str,
):
    read_store = EOSafeStore(input_path)
    read_store.open()
    eop = read_store.load()
    read_store.close()
    write_store = EOZarrStore(OUTPUT_DIR)
    write_store.open(mode=OpeningMode.CREATE_OVERWRITE)
    write_store["sample_product"] = eop
    write_store.close()
    product = AnyPath.cast(OUTPUT_DIR) / "sample_product.zarr"
    assert product.exists() is True
    write_store = EOZarrStore(OUTPUT_DIR)
    write_store.open(mode=OpeningMode.CREATE)
    with pytest.raises(EOStoreProductAlreadyExistsError):
        write_store["sample_product"] = eop
    product.rm(recursive=True)
