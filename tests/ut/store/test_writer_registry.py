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
""" """

import pytest

from eopf.exceptions.errors import (
    EOAmbiguousWriterError,
    EONoRegisteredWriterError,
)
from eopf.store.writer_registry import EOWriterRegistry

pytest_plugins = ("tests.ut.store.utils",)


@pytest.fixture
def register_entry_point(isolated_writer_registry):
    def _register(name: str, writer_cls):
        class FakeEntryPoint:
            def __init__(self):
                self.name = name

            def load(self):
                return writer_cls

        EOWriterRegistry._entry_points[name] = FakeEntryPoint()

    return _register


class _FakeWriterA:
    WRITER_NAME = "writer_a"
    PRIORITY = 0
    DISCOVERABLE_BY_TARGET = True

    @classmethod
    def guess_can_write(cls, filename_or_obj):
        return str(filename_or_obj).endswith(".a")


class _FakeWriterB:
    WRITER_NAME = "writer_b"
    PRIORITY = 0
    DISCOVERABLE_BY_TARGET = True

    @classmethod
    def guess_can_write(cls, filename_or_obj):
        return str(filename_or_obj).endswith(".b")


class _FakeWriterCommon1:
    WRITER_NAME = "writer_common1"
    PRIORITY = 0
    DISCOVERABLE_BY_TARGET = True

    @classmethod
    def guess_can_write(cls, filename_or_obj):
        return str(filename_or_obj).endswith(".common")


class _FakeWriterCommon2:
    WRITER_NAME = "writer_common2"
    PRIORITY = 0
    DISCOVERABLE_BY_TARGET = True

    @classmethod
    def guess_can_write(cls, filename_or_obj):
        return str(filename_or_obj).endswith(".common")


class _PriorityWriter1(_FakeWriterCommon1):
    PRIORITY = 1


class _PriorityWriter2(_FakeWriterCommon2):
    PRIORITY = 2


class _EqualPriorityWriter1(_FakeWriterCommon1):
    PRIORITY = 2


class _EqualPriorityWriter2(_FakeWriterCommon2):
    PRIORITY = 2


class _PriorityWriterA(_FakeWriterA):
    PRIORITY = 3


class _HiddenWriter(_FakeWriterCommon2):
    DISCOVERABLE_BY_TARGET = False


@pytest.mark.unit
def test_get_by_target_returns_matching_writer(
    isolated_writer_registry,
    register_entry_point,
):
    register_entry_point("writer_a", _FakeWriterA)
    register_entry_point("writer_b", _FakeWriterB)

    writer = EOWriterRegistry.get_by_target("output.a")

    assert writer is _FakeWriterA


@pytest.mark.unit
def test_get_by_target_raises_if_no_writer_found(
    isolated_writer_registry,
    register_entry_point,
):
    register_entry_point("writer_a", _FakeWriterA)

    with pytest.raises(
        EONoRegisteredWriterError,
        match=r"No registered writer compatible with filename : output.unknown",
    ):
        EOWriterRegistry.get_by_target("output.unknown")


@pytest.mark.unit
def test_get_by_target_raises_if_multiple_writers_match(
    isolated_writer_registry,
    register_entry_point,
):
    register_entry_point("writer1", _FakeWriterCommon1)
    register_entry_point("writer2", _FakeWriterCommon2)

    with pytest.raises(
        EOAmbiguousWriterError,
        match=r"Multiple writers with priority 0",
    ):
        EOWriterRegistry.get_by_target("file.common")


@pytest.mark.unit
def test_get_by_target_returns_highest_priority_writer(
    isolated_writer_registry,
    register_entry_point,
):
    register_entry_point("writer1", _PriorityWriter1)
    register_entry_point("writer2", _PriorityWriter2)

    assert EOWriterRegistry.get_by_target("file.common") is _PriorityWriter2


@pytest.mark.unit
def test_get_by_target_raises_if_highest_priority_is_not_unique(
    isolated_writer_registry,
    register_entry_point,
):
    register_entry_point("writer1", _EqualPriorityWriter1)
    register_entry_point("writer2", _EqualPriorityWriter2)

    with pytest.raises(
        EOAmbiguousWriterError,
        match=r"priority 2",
    ):
        EOWriterRegistry.get_by_target("file.common")


@pytest.mark.unit
def test_writer_priority_is_available(
    isolated_writer_registry,
    register_entry_point,
):
    register_entry_point("writer_a", _PriorityWriterA)

    assert EOWriterRegistry.priority("writer_a") == 3


@pytest.mark.unit
def test_get_by_target_ignores_non_discoverable_writer(
    isolated_writer_registry,
    register_entry_point,
):
    register_entry_point("writer1", _FakeWriterCommon1)
    register_entry_point("writer2", _HiddenWriter)

    writer = EOWriterRegistry.get_by_target("file.common")

    assert writer is _FakeWriterCommon1
    assert EOWriterRegistry.get_by_name("writer2") is _HiddenWriter


@pytest.mark.unit
def test_disabled_writer_is_not_available_or_discoverable(
    isolated_writer_registry,
    register_entry_point,
):
    register_entry_point("writer_a", _FakeWriterA)

    EOWriterRegistry.disable("writer_a")

    assert "writer_a" not in EOWriterRegistry.available()
    assert "writer_a" in EOWriterRegistry.registered()
    assert EOWriterRegistry.registered()["writer_a"] is _FakeWriterA
    assert EOWriterRegistry.is_enabled("writer_a") is False

    with pytest.raises(
        EONoRegisteredWriterError,
        match=r"Writer 'writer_a' is disabled",
    ):
        EOWriterRegistry.get_by_name("writer_a")

    with pytest.raises(EONoRegisteredWriterError):
        EOWriterRegistry.get_by_target("output.a")


@pytest.mark.unit
def test_writer_can_be_enabled_and_disabled(
    isolated_writer_registry,
    register_entry_point,
):
    register_entry_point("writer_a", _FakeWriterA)

    EOWriterRegistry.disable("writer_a")
    assert EOWriterRegistry.is_enabled("writer_a") is False

    EOWriterRegistry.enable("writer_a")

    assert EOWriterRegistry.is_enabled("writer_a") is True
    assert EOWriterRegistry.get_by_name("writer_a") is _FakeWriterA


@pytest.mark.unit
def test_get_by_name_returns_writer(
    isolated_writer_registry,
    register_entry_point,
):
    register_entry_point("writer_a", _FakeWriterA)

    writer_cls = EOWriterRegistry.get_by_name("writer_a")

    assert writer_cls is _FakeWriterA


@pytest.mark.unit
def test_get_by_name_raises_when_missing():
    with pytest.raises(
        EONoRegisteredWriterError,
        match=r"No registered writer with name : missing_writer",
    ):
        EOWriterRegistry.get_by_name("missing_writer")


@pytest.mark.unit
def test_available_returns_copy(
    isolated_writer_registry,
    register_entry_point,
):
    register_entry_point("writer_a", _FakeWriterA)

    available = EOWriterRegistry.available()
    available["writer_b"] = _FakeWriterB

    assert EOWriterRegistry.available()["writer_a"] is _FakeWriterA


@pytest.mark.unit
def test_contains(
    isolated_writer_registry,
    register_entry_point,
):
    register_entry_point("writer_a", _FakeWriterA)

    assert EOWriterRegistry.contains("writer_a") is True
    assert EOWriterRegistry.contains("writer_b") is False


@pytest.mark.unit
def test_contains_checks_discovered_entry_points(
    isolated_writer_registry,
    monkeypatch,
):
    class FakeEntryPoint:
        name = "mock_writer"

    monkeypatch.setattr(
        "eopf.store.writer_registry.entry_points",
        lambda group=None: [FakeEntryPoint()],
    )

    assert EOWriterRegistry.contains("mock_writer")


@pytest.mark.unit
def test_get_by_name_loads_writer_from_entry_point(
    isolated_writer_registry,
):
    class MockWriter:
        WRITER_NAME = "mock_writer"
        PRIORITY = 1
        DISCOVERABLE_BY_TARGET = True

    class FakeEntryPoint:
        name = "mock_writer"

        def load(self):
            return MockWriter

    EOWriterRegistry._entry_points["mock_writer"] = FakeEntryPoint()

    writer = EOWriterRegistry.get_by_name("mock_writer")

    assert writer is MockWriter


@pytest.mark.unit
def test_get_by_target_loads_writer_from_entry_point(
    isolated_writer_registry,
):
    class MockWriter:
        WRITER_NAME = "mock_writer"
        PRIORITY = 1
        DISCOVERABLE_BY_TARGET = True

        @classmethod
        def guess_can_write(cls, filename_or_obj):
            return str(filename_or_obj).endswith(".mock")

    class FakeEntryPoint:
        name = "mock_writer"

        def load(self):
            return MockWriter

    EOWriterRegistry._entry_points["mock_writer"] = FakeEntryPoint()

    writer = EOWriterRegistry.get_by_target("product.mock")

    assert writer is MockWriter


@pytest.mark.unit
def test_contains_entry_point_without_loading(
    isolated_writer_registry,
):
    class FakeEntryPoint:
        name = "mock_writer"

    EOWriterRegistry._entry_points["mock_writer"] = FakeEntryPoint()

    assert EOWriterRegistry.contains("mock_writer")
    assert "mock_writer" not in EOWriterRegistry._writers
