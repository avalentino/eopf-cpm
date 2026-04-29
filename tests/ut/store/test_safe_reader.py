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
import pytest

from eopf.store.safe_reader import EODataTreeSafeReader

pytestmark = pytest.mark.dask_only
dask = pytest.importorskip("dask")
pytest.importorskip("distributed")
@pytest.mark.unit
def test_safe_read(S2_MSIL2A_unit):
    store = EODataTreeSafeReader().open_datatree(filename_or_obj=S2_MSIL2A_unit)
    product = store.load()
    print(product)
    assert product is not None
    assert product.cpm.processing_version == "1.0.0"
    assert product.cpm.processing_software is not None
