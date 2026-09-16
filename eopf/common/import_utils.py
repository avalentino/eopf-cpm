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
"""Module import helpers."""

import importlib
import logging
import sys
from pathlib import Path
from types import ModuleType

logger = logging.getLogger(__name__)


def import_module(module_name: str, folder: Path | None = None) -> ModuleType:
    """Import a module using an optional additional search folder.

    Parameters
    ----------
    module_name
        Fully qualified module name passed to ``importlib.import_module``.
    folder
        Optional search folder, resolved against the current working directory.

    Returns
    -------
    ModuleType
        The imported module, following Python's normal module caching rules.

    Raises
    ------
    ImportError
        If the folder does not exist or the import fails. The original exception
        is retained as the cause.

    Notes
    -----
    The resolved folder is prepended to ``sys.path`` if not already present,
    with an INFO log message. This change persists even if the import fails.
    """
    try:
        if folder is not None:
            import_path = folder.resolve()
            if not import_path.exists():
                raise ImportError(f"Import folder {import_path} does not exist")
            if str(import_path) not in sys.path:
                logger.info("Adding %s to sys.path for imports", import_path)
                sys.path.insert(0, str(import_path))
        return importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        raise ImportError(f"Module {module_name} not found") from exc
    except Exception as exc:
        # Module initialization can raise arbitrary application exceptions.
        raise ImportError(f"Error while importing module {module_name}: {exc}") from exc
