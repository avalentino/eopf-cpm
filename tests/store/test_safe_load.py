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
from pytest_lazyfixture import lazy_fixture

from eopf.store.datatree_safe import EODataTreeSafeStore


@pytest.mark.unit
@pytest.mark.parametrize(
    "product_path, product_type",
    [
        (
                lazy_fixture("S2_MSIL2A"),
                "S02MSIL2A",
        ),
    ],
)
def test_safe_load(product_path, product_type):
    store = EODataTreeSafeStore(url=product_path)
    product = store.load()
    print(product)
    assert product is not None
