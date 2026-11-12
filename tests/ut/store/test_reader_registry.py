#
# Copyright 2026 CS - SOPRA STERIA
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

"""Tests for EOReaderRegistry."""

import pytest

from eopf.exceptions.errors import EONoRegisteredReaderError
from eopf.store.abstract import EOReader
from eopf.store.reader_registry import EOReaderRegistry

from .utils import isolated_reader_registry


class _FakeReaderA(EOReader):
    @classmethod
    def guess_can_open(cls, filename_or_obj):
        return str(filename_or_obj).endswith(".a")

    def open_datatree(self, *args, **kwargs):
        raise NotImplementedError


class _FakeReaderB(EOReader):
    PRIORITY = 1

    @classmethod
    def guess_can_open(cls, filename_or_obj):
        value = str(filename_or_obj)
        return value.endswith(".b") or value.endswith(".common")

    def open_datatree(self, *args, **kwargs):
        raise NotImplementedError


class _FakeReaderC(EOReader):
    PRIORITY = 2

    @classmethod
    def guess_can_open(cls, filename_or_obj):
        return str(filename_or_obj).endswith(".common")

    def open_datatree(self, *args, **kwargs):
        raise NotImplementedError


class _NonDiscoverableReader(EOReader):
    DISCOVERABLE_BY_TARGET = False

    @classmethod
    def guess_can_open(cls, filename_or_obj):
        return str(filename_or_obj).endswith(".common")

    def open_datatree(self, *args, **kwargs):
        raise NotImplementedError


class _FakeEntryPoint:
    def __init__(self, name: str, reader_cls: type):
        self.name = name
        self.reader_cls = reader_cls
        self.load_count = 0

    def load(self):
        self.load_count += 1
        return self.reader_cls


@pytest.mark.unit
def test_get_candidates_by_target_returns_single_match(
    isolated_reader_registry,
):
    EOReaderRegistry._entry_points = {
        "reader_a": _FakeEntryPoint(
            "reader_a",
            _FakeReaderA,
        ),
    }

    candidates = EOReaderRegistry.get_candidates_by_target(
        "product.a",
    )

    assert candidates == [_FakeReaderA]


@pytest.mark.unit
def test_get_candidates_by_target_returns_multiple_matches(
    isolated_reader_registry,
):
    EOReaderRegistry._entry_points = {
        "reader_b": _FakeEntryPoint(
            "reader_b",
            _FakeReaderB,
        ),
        "reader_c": _FakeEntryPoint(
            "reader_c",
            _FakeReaderC,
        ),
    }

    candidates = EOReaderRegistry.get_candidates_by_target(
        "product.common",
    )

    assert candidates == [_FakeReaderC, _FakeReaderB]


@pytest.mark.unit
def test_get_candidates_by_target_ignores_non_discoverable_reader(
    isolated_reader_registry,
):
    EOReaderRegistry._entry_points = {
        "reader_b": _FakeEntryPoint(
            "reader_b",
            _FakeReaderB,
        ),
        "reader_c": _FakeEntryPoint(
            "reader_c",
            _NonDiscoverableReader,
        ),
    }

    candidates = EOReaderRegistry.get_candidates_by_target(
        "product.common",
    )

    assert candidates == [_FakeReaderB]

    assert (
        EOReaderRegistry.get_by_name("reader_c")
        is _NonDiscoverableReader
    )

    assert (
        EOReaderRegistry.is_discoverable_by_target("reader_c")
        is False
    )


@pytest.mark.unit
def test_get_candidates_by_target_orders_by_descending_priority(
    isolated_reader_registry,
):
    EOReaderRegistry._entry_points = {
        "reader_b": _FakeEntryPoint(
            "reader_b",
            _FakeReaderB,
        ),
        "reader_c": _FakeEntryPoint(
            "reader_c",
            _FakeReaderC,
        ),
    }

    candidates = EOReaderRegistry.get_candidates_by_target(
        "product.common",
    )

    assert candidates == [_FakeReaderC, _FakeReaderB]


@pytest.mark.unit
def test_reader_priority_is_available(
    isolated_reader_registry,
):
    EOReaderRegistry._entry_points = {
        "reader_c": _FakeEntryPoint(
            "reader_c",
            _FakeReaderC,
        ),
    }

    assert EOReaderRegistry.priority("reader_c") == 2


@pytest.mark.unit
def test_get_candidates_by_target_raises_when_no_match(
    isolated_reader_registry,
):
    EOReaderRegistry._entry_points = {
        "reader_a": _FakeEntryPoint(
            "reader_a",
            _FakeReaderA,
        ),
    }

    with pytest.raises(
        EONoRegisteredReaderError,
        match=r"No registered reader compatible",
    ):
        EOReaderRegistry.get_candidates_by_target(
            "product.unknown",
        )


@pytest.mark.unit
def test_get_by_name_returns_registered_reader(
    isolated_reader_registry,
):
    EOReaderRegistry._entry_points = {
        "reader_b": _FakeEntryPoint(
            "reader_b",
            _FakeReaderB,
        ),
    }

    reader_cls = EOReaderRegistry.get_by_name(
        "reader_b",
    )

    assert reader_cls is _FakeReaderB


@pytest.mark.unit
def test_get_by_name_raises_when_missing(
    isolated_reader_registry,
):
    with pytest.raises(
        EONoRegisteredReaderError,
        match=r"No registered reader with name",
    ):
        EOReaderRegistry.get_by_name(
            "missing_reader",
        )


@pytest.mark.unit
def test_available_returns_copy_of_registry(
    isolated_reader_registry,
):
    EOReaderRegistry._entry_points = {
        "reader_a": _FakeEntryPoint(
            "reader_a",
            _FakeReaderA,
        ),
    }

    available = EOReaderRegistry.available()

    available["reader_b"] = _FakeReaderB

    assert EOReaderRegistry.available() == {
        "reader_a": _FakeReaderA,
    }


@pytest.mark.unit
def test_disabled_reader_is_not_available_or_discoverable(
    isolated_reader_registry,
):
    EOReaderRegistry._entry_points = {
        "reader_a": _FakeEntryPoint(
            "reader_a",
            _FakeReaderA,
        ),
    }

    EOReaderRegistry.disable("reader_a")

    assert EOReaderRegistry.available() == {}

    assert EOReaderRegistry.registered() == {
        "reader_a": _FakeReaderA,
    }

    assert EOReaderRegistry.is_enabled("reader_a") is False

    with pytest.raises(
        EONoRegisteredReaderError,
        match=r"Reader 'reader_a' is disabled",
    ):
        EOReaderRegistry.get_by_name("reader_a")

    with pytest.raises(
        EONoRegisteredReaderError,
    ):
        EOReaderRegistry.get_candidates_by_target(
            "product.a",
        )


@pytest.mark.unit
def test_reader_can_be_enabled_and_disabled(
    isolated_reader_registry,
):
    EOReaderRegistry._entry_points = {
        "reader_a": _FakeEntryPoint(
            "reader_a",
            _FakeReaderA,
        ),
    }

    EOReaderRegistry.disable("reader_a")
    EOReaderRegistry.enable("reader_a")

    assert EOReaderRegistry.is_enabled(
        "reader_a",
    )

    assert (
        EOReaderRegistry.get_by_name("reader_a")
        is _FakeReaderA
    )


@pytest.mark.unit
def test_contains_returns_true_when_registered_and_false_otherwise(
    isolated_reader_registry,
):
    EOReaderRegistry._entry_points = {
        "reader_a": _FakeEntryPoint(
            "reader_a",
            _FakeReaderA,
        ),
    }

    assert EOReaderRegistry.contains("reader_a") is True
    assert EOReaderRegistry.contains("reader_b") is False


# ----------------------------------------------------------------------
# Lazy entry-point loading
# ----------------------------------------------------------------------


@pytest.mark.unit
def test_contains_lazy_reader_without_loading(
    isolated_reader_registry,
):
    entry_point = _FakeEntryPoint(
        "reader_a",
        _FakeReaderA,
    )

    EOReaderRegistry._entry_points = {
        "reader_a": entry_point,
    }

    assert EOReaderRegistry.contains("reader_a") is True
    assert entry_point.load_count == 0


@pytest.mark.unit
def test_contains_returns_false_for_unknown_lazy_reader(
    isolated_reader_registry,
):
    entry_point = _FakeEntryPoint(
        "reader_a",
        _FakeReaderA,
    )

    EOReaderRegistry._entry_points = {
        "reader_a": entry_point,
    }

    assert EOReaderRegistry.contains("reader_b") is False
    assert entry_point.load_count == 0


@pytest.mark.unit
def test_get_by_name_loads_lazy_reader(
    isolated_reader_registry,
):
    entry_point = _FakeEntryPoint(
        "reader_a",
        _FakeReaderA,
    )

    EOReaderRegistry._entry_points = {
        "reader_a": entry_point,
    }

    reader_cls = EOReaderRegistry.get_by_name(
        "reader_a",
    )

    assert reader_cls is _FakeReaderA
    assert entry_point.load_count == 1

    assert EOReaderRegistry.registered() == {
        "reader_a": _FakeReaderA,
    }


@pytest.mark.unit
def test_get_by_name_loads_lazy_reader_only_once(
    isolated_reader_registry,
):
    entry_point = _FakeEntryPoint(
        "reader_a",
        _FakeReaderA,
    )

    EOReaderRegistry._entry_points = {
        "reader_a": entry_point,
    }

    first = EOReaderRegistry.get_by_name(
        "reader_a",
    )
    second = EOReaderRegistry.get_by_name(
        "reader_a",
    )

    assert first is _FakeReaderA
    assert second is _FakeReaderA
    assert first is second

    assert entry_point.load_count == 1


@pytest.mark.unit
def test_disable_lazy_reader_does_not_load_reader(
    isolated_reader_registry,
):
    entry_point = _FakeEntryPoint(
        "reader_a",
        _FakeReaderA,
    )

    EOReaderRegistry._entry_points = {
        "reader_a": entry_point,
    }

    EOReaderRegistry.disable("reader_a")

    assert EOReaderRegistry.is_enabled(
        "reader_a",
    ) is False

    assert entry_point.load_count == 1


@pytest.mark.unit
def test_enable_lazy_reader_does_not_load_reader(
    isolated_reader_registry,
):
    entry_point = _FakeEntryPoint(
        "reader_a",
        _FakeReaderA,
    )

    EOReaderRegistry._entry_points = {
        "reader_a": entry_point,
    }

    EOReaderRegistry.disable("reader_a")
    EOReaderRegistry.enable("reader_a")

    assert EOReaderRegistry.is_enabled(
        "reader_a",
    ) is True

    assert entry_point.load_count == 1


@pytest.mark.unit
def test_get_by_name_rejects_disabled_lazy_reader(
    isolated_reader_registry,
):
    entry_point = _FakeEntryPoint(
        "reader_a",
        _FakeReaderA,
    )

    EOReaderRegistry._entry_points = {
        "reader_a": entry_point,
    }

    EOReaderRegistry.disable("reader_a")

    with pytest.raises(
        EONoRegisteredReaderError,
        match=r"Reader 'reader_a' is disabled",
    ):
        EOReaderRegistry.get_by_name(
            "reader_a",
        )

    assert entry_point.load_count == 1


@pytest.mark.unit
def test_get_by_target_returns_matching_reader(
    isolated_reader_registry,
):
    EOReaderRegistry._entry_points = {
        "reader_a": _FakeEntryPoint(
            "reader_a",
            _FakeReaderA,
        ),
    }

    reader_cls = EOReaderRegistry.get_by_target(
        "product.a",
    )

    assert reader_cls is _FakeReaderA


@pytest.mark.unit
def test_get_by_target_raises_when_no_match(
    isolated_reader_registry,
):
    EOReaderRegistry._entry_points = {
        "reader_a": _FakeEntryPoint(
            "reader_a",
            _FakeReaderA,
        ),
    }

    with pytest.raises(
        EONoRegisteredReaderError,
        match=r"No reader found for target",
    ):
        EOReaderRegistry.get_by_target(
            "product.unknown",
        )


@pytest.mark.unit
def test_enable_raises_for_unknown_reader(
    isolated_reader_registry,
):
    with pytest.raises(
        EONoRegisteredReaderError,
        match=r"No registered reader with format",
    ):
        EOReaderRegistry.enable(
            "missing_reader",
        )


@pytest.mark.unit
def test_disable_raises_for_unknown_reader(
    isolated_reader_registry,
):
    with pytest.raises(
        EONoRegisteredReaderError,
        match=r"No registered reader with format",
    ):
        EOReaderRegistry.disable(
            "missing_reader",
        )


@pytest.mark.unit
def test_priority_raises_for_unknown_reader(
    isolated_reader_registry,
):
    with pytest.raises(
        EONoRegisteredReaderError,
        match=r"No registered reader with format",
    ):
        EOReaderRegistry.priority(
            "missing_reader",
        )


class _NotAReader:
    pass


@pytest.mark.unit
def test_get_by_name_raises_for_invalid_reader_type(
    isolated_reader_registry,
):
    invalid_entry_point = _FakeEntryPoint(
        "invalid_reader",
        _NotAReader,
    )

    EOReaderRegistry._entry_points = {
        "invalid_reader": invalid_entry_point,
    }

    with pytest.raises(
        TypeError,
        match=r"does not provide an EOReader subclass",
    ):
        EOReaderRegistry.get_by_name(
            "invalid_reader",
        )
