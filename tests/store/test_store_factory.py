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

from eopf import EOZarrStore
from eopf.exceptions.errors import EOStoreFactoryNoRegisteredStoreError
from eopf.store.abstract import EOProductStore
from eopf.store.store_factory import EOStoreFactory


@pytest.mark.unit
@pytest.mark.parametrize("filename, format, expected_type", [("test.zarr", "zarr", EOZarrStore)])
def test_store_factory(filename, format, expected_type):
    factory = EOStoreFactory
    store = factory.get_product_store_by_format(format)
    assert isinstance(store, type) and issubclass(store, EOProductStore)

    with pytest.raises(EOStoreFactoryNoRegisteredStoreError):
        store = factory.get_product_store_by_format("false_format")

    with pytest.raises(EOStoreFactoryNoRegisteredStoreError):
        store = factory.get_product_store_by_file("file.false")
