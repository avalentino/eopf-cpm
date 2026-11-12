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
"""
rasterio.py

EOAccessor implementation for rasterio data access

"""

import pytest

from eopf.store.reader_registry import EOReaderRegistry
from eopf.store.writer_registry import EOWriterRegistry


@pytest.fixture
def isolated_reader_registry():
    previous_readers = dict(EOReaderRegistry._readers)
    previous_entry_points = dict(EOReaderRegistry._entry_points)
    previous_discoverable = dict(EOReaderRegistry._discoverable_by_target)
    previous_enabled = dict(EOReaderRegistry._enabled)
    previous_priorities = dict(EOReaderRegistry._priorities)

    EOReaderRegistry.clear()

    try:
        yield
    finally:
        EOReaderRegistry.clear()

        EOReaderRegistry._readers.update(previous_readers)
        EOReaderRegistry._entry_points.update(previous_entry_points)
        EOReaderRegistry._discoverable_by_target.update(
            previous_discoverable,
        )
        EOReaderRegistry._enabled.update(previous_enabled)
        EOReaderRegistry._priorities.update(previous_priorities)

@pytest.fixture
def isolated_writer_registry():
    EOWriterRegistry.clear()

    try:
        yield
    finally:
        EOWriterRegistry.clear()
