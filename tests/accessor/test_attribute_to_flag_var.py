from typing import Any
from unittest import mock

import pytest

from eopf.accessor import (
    FromAttributesToFlagValueAccessor,
    FromAttributesToVariableAccessor,
)
from eopf.exceptions.errors import AccessorNotOpenError
from eopf.product import EOGroup
from tests.product.test_eo_container import EmptyTestStore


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
        mock.patch.object(EmptyTestStore, "__getitem__", return_value=EOGroup(attrs=attrs)),
        mock.patch.object(EmptyTestStore, "__iter__", return_value=iter(["value", "other"])),
        mock.patch.object(EmptyTestStore, "__len__", return_value=2),
    ):
        store.open(
            store_cls="tests.product.test_eo_container.EmptyTestStore", attr_name=attr_name, index=index, **kwargs
        )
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
        store[""] = EOGroup()
    with pytest.raises(AccessorNotOpenError):
        store.is_group("")
    with pytest.raises(AccessorNotOpenError):
        len(store)
    with pytest.raises(AccessorNotOpenError):
        store._extract_data("value")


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
        mock.patch.object(EmptyTestStore, "__getitem__", return_value=EOGroup(attrs=attrs)),
        mock.patch.object(EmptyTestStore, "__iter__", return_value=iter(["value", "other"])),
        mock.patch.object(EmptyTestStore, "__len__", return_value=2),
    ):
        store.open(
            store_cls="tests.product.test_eo_container.EmptyTestStore", attr_name=attr_name, index=index, **kwargs
        )
        assert store._extract_data("value"), [attrs[attr_name][index]]

        assert len([i for i in store]) == len(store)
        assert len([i for i in store]) == len([i for i in store.iter("")])

    with pytest.raises(NotImplementedError):
        store.write_attrs("", {})
