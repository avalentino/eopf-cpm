#
# Copyright (C) 2026 CS Group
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

from eopf import EOConfiguration
from eopf.store import convert as convert_module


@pytest.mark.unit
def test_convert_does_not_require_distributed_by_default(monkeypatch):
    EOConfiguration()["store__convert__use_multithreading"] = False

    def fail_if_called(feature: str) -> None:
        raise AssertionError(f"{feature} should not be required")

    monkeypatch.setattr(convert_module, "require_distributed", fail_if_called)

    with convert_module._setup_dask():
        pass


@pytest.mark.unit
def test_convert_requires_distributed_when_multithreading_is_enabled(monkeypatch):
    EOConfiguration()["store__convert__use_multithreading"] = True

    def fail_if_called(feature: str) -> None:
        raise ImportError(f"{feature} requires distributed")

    monkeypatch.setattr(convert_module, "require_distributed", fail_if_called)

    with pytest.raises(
        ImportError,
        match="Multithreaded convert requires the Dask distributed package.*without --use-multithreading",
    ):
        convert_module._setup_dask()
