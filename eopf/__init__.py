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
"""Earth Observation Platform Core Python Modules"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

__version__ = "3.0.0rc3"

if TYPE_CHECKING:
    from eopf.common.constants import OpeningMode
    from eopf.config import EOConfiguration
    from eopf.store.reader_dispatcher import open_datatree
    from eopf.store.writer_dispatcher import write_datatree

# More features to be imported and listed here
__all__ = [
    "__version__",
    "open_datatree",
    "write_datatree",
    "EOConfiguration",
    "OpeningMode",
]


# PEP 562 lazy exports keep the public top-level API while avoiding heavy imports at package import time.
def __getattr__(name: str) -> Any:
    if name == "EOConfiguration":
        from eopf.config import EOConfiguration  # pylint: disable=import-outside-toplevel

        globals()[name] = EOConfiguration
        return EOConfiguration
    if name == "OpeningMode":
        from eopf.common.constants import OpeningMode  # pylint: disable=import-outside-toplevel

        globals()[name] = OpeningMode
        return OpeningMode
    if name == "open_datatree":
        from eopf.store.reader_dispatcher import open_datatree  # pylint: disable=import-outside-toplevel

        globals()[name] = open_datatree
        return open_datatree
    if name == "write_datatree":
        from eopf.store.writer_dispatcher import write_datatree  # pylint: disable=import-outside-toplevel

        globals()[name] = write_datatree
        return write_datatree
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted([*globals(), *__all__])
