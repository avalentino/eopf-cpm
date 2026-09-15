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
"""Tests for importing modules with optional search folders."""

import sys
from pathlib import Path

import pytest

from eopf.common.import_utils import import_module


@pytest.mark.unit
def test_import_module_without_folder() -> None:
    assert import_module("sys") is sys


@pytest.mark.unit
def test_import_module_from_relative_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module_name = "import_utils_test_module"
    (tmp_path / f"{module_name}.py").write_text("VALUE = 42\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", list(sys.path))

    try:
        module = import_module(module_name, Path("."))
        assert module.VALUE == 42
        assert import_module(module_name, tmp_path) is module
        assert sys.path[0] == str(tmp_path)
        assert sys.path.count(str(tmp_path)) == 1
    finally:
        sys.modules.pop(module_name, None)


@pytest.mark.unit
def test_import_module_missing_folder(tmp_path: Path) -> None:
    folder = tmp_path / "missing"
    before = list(sys.path)

    with pytest.raises(ImportError, match="Import folder .* does not exist") as error:
        import_module("sys", folder)

    assert isinstance(error.value.__cause__, ImportError)
    assert sys.path == before


@pytest.mark.unit
def test_import_module_missing_module() -> None:
    with pytest.raises(ImportError, match="Module import_utils_missing_module not found") as error:
        import_module("import_utils_missing_module")

    assert isinstance(error.value.__cause__, ModuleNotFoundError)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("source", "exception_type"),
    [
        ("raise RuntimeError('initialization failed')\n", RuntimeError),
        ("def invalid syntax\n", SyntaxError),
        ("import import_utils_missing_dependency\n", ModuleNotFoundError),
    ],
)
def test_import_module_initialization_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str, exception_type: type[Exception],
) -> None:
    module_name = "import_utils_failing_module"
    (tmp_path / f"{module_name}.py").write_text(source, encoding="utf-8")
    monkeypatch.setattr(sys, "path", list(sys.path))

    try:
        with pytest.raises(ImportError, match=module_name) as error:
            import_module(module_name, tmp_path)

        assert isinstance(error.value.__cause__, exception_type)
        assert str(tmp_path) in sys.path
    finally:
        sys.modules.pop(module_name, None)
