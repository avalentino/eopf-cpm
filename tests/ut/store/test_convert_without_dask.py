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
from xarray import DataTree

from eopf import EOConfiguration
from eopf.store import convert as convert_module
from eopf.store.convert import NamingStrategy

pytest_plugins = ("tests.ut.store.utils",)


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


@pytest.mark.unit
def test_convert_generated_name_registers_builtin_writer_for_engine(monkeypatch, tmp_path, isolated_writer_registry):
    product = DataTree(name="MY_PRODUCT")
    written_paths = []

    monkeypatch.setattr(convert_module, "open_datatree", lambda *args, **kwargs: product)
    monkeypatch.setattr(convert_module, "_validate_converted", lambda *args, **kwargs: None)
    monkeypatch.setattr(convert_module, "add_eopf_cpm_entry_to_history", lambda *args, **kwargs: None)

    def fake_write_datatree(filename_or_obj, dtree, **kwargs):
        written_paths.append(filename_or_obj)

    monkeypatch.setattr(convert_module, "write_datatree", fake_write_datatree)

    convert_module.convert(
        "source.SEN3",
        str(tmp_path),
        target_store_kwargs={"engine": "cpm_zarr"},
        naming_strategy=NamingStrategy.PRODUCT_NAME,
    )

    assert written_paths == [tmp_path / "MY_PRODUCT.zarr"]


@pytest.mark.unit
def test_convert_generated_name_reports_available_writers_for_unknown_engine(
    monkeypatch,
    tmp_path,
    isolated_writer_registry,
):
    product = DataTree(name="MY_PRODUCT")

    monkeypatch.setattr(convert_module, "open_datatree", lambda *args, **kwargs: product)
    monkeypatch.setattr(convert_module, "_validate_converted", lambda *args, **kwargs: None)
    monkeypatch.setattr(convert_module, "add_eopf_cpm_entry_to_history", lambda *args, **kwargs: None)

    with pytest.raises(Exception, match=r"No registered writer with format : zarr, available : .*cpm_zarr"):
        convert_module.convert(
            "source.SEN3",
            str(tmp_path),
            target_store_kwargs={"engine": "zarr"},
            naming_strategy=NamingStrategy.PRODUCT_NAME,
        )
