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
from typing import Any
from unittest import mock

import pytest
from xarray import DataArray

from eopf.accessor import (
    FromAttributesToFlagValueAccessor,
    FromAttributesToVariableAccessor,
)
from eopf.exceptions.errors import AccessorNotOpenError
from tests.store.empty_test_store import EmptyTestStore


@pytest.mark.unit
@pytest.mark.parametrize(
    "store, kwargs",
    [
        (FromAttributesToVariableAccessor(""), {}),
        (FromAttributesToFlagValueAccessor(""), {"flag_values": [1, 2, 3], "flag_meanings": "23 1 5"}),
    ],
)
@pytest.mark.parametrize("attrs, attr_name, index", [({"a": [23]}, "a", 0), ({"a": [23], "B": [1, 5, 23]}, "B", 1)])
def test_fromattributestovar_accessor(
        attrs: dict,
        store: FromAttributesToVariableAccessor,
        attr_name: str,
        index: Any,
        kwargs: dict,
):
    with (
        mock.patch.object(EmptyTestStore, "load", return_value=DataArray(attrs=attrs)),
        mock.patch.object(EmptyTestStore, "__iter__", return_value=iter(["value", "other"])),
        mock.patch.object(EmptyTestStore, "__len__", return_value=2),
    ):
        store.open(store_cls="tests.store.empty_test_store.EmptyTestStore", attr_name=attr_name, index=index, **kwargs)
        assert store._extract_data("value"), [attrs[attr_name][index]]

        assert len([i for i in store]) == len(store)
        assert len([i for i in store]) == len([i for i in store.iter("")])

    with pytest.raises(NotImplementedError):
        store.write_attrs("", {})

    store.close()


@pytest.mark.unit
def test_fromattributestovar_accessor_errors():
    store = FromAttributesToVariableAccessor("")
    with pytest.raises(AccessorNotOpenError):
        store.close()
    with pytest.raises(AccessorNotOpenError):
        store[""] = DataArray()
    with pytest.raises(AccessorNotOpenError):
        store.is_group("")
    with pytest.raises(AccessorNotOpenError):
        len(store)
    with pytest.raises(AccessorNotOpenError):
        _ = store["value"]


@pytest.mark.unit
@pytest.mark.parametrize(
    "store, kwargs",
    [
        (FromAttributesToVariableAccessor(""), {}),
        (FromAttributesToFlagValueAccessor(""), {"flag_values": [1, 2, 3], "flag_meanings": "23 1 5"}),
    ],
)
@pytest.mark.parametrize("attrs, attr_name, index", [({"a": [23]}, "a", 0), ({"a": [23], "B": [1, 5, 23]}, "B", 1)])
def test_fromattributestovarstore(
        attrs: dict,
        store: FromAttributesToVariableAccessor,
        attr_name: str,
        index: Any,
        kwargs: dict,
):
    with (
        mock.patch.object(EmptyTestStore, "load", return_value=DataArray(attrs=attrs)),
        mock.patch.object(EmptyTestStore, "__iter__", return_value=iter(["value", "other"])),
        mock.patch.object(EmptyTestStore, "__len__", return_value=2),
    ):
        store.open(store_cls="tests.store.empty_test_store.EmptyTestStore", attr_name=attr_name, index=index, **kwargs)
        assert store._extract_data("value") == [attrs[attr_name][index]]

        assert len([i for i in store]) == len(store)
        assert len([i for i in store]) == len([i for i in store.iter("")])

    with pytest.raises(NotImplementedError):
        store.write_attrs("", {})
