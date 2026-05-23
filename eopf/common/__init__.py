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


"""
__init__.py

API import for common module

"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .constants import OpeningMode

__all__ = ["OpeningMode"]


# PEP 562 lazy exports keep this package API available without importing heavy constants eagerly.
def __getattr__(name: str) -> Any:
    if name == "OpeningMode":
        from .constants import OpeningMode  # pylint: disable=import-outside-toplevel

        globals()[name] = OpeningMode
        return OpeningMode
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted([*globals(), *__all__])
