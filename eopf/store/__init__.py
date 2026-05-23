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
"""The store package provides stores that allow reading and writing the EOProducts.

All stores are based on the main abstract EOProductStore class.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from eopf.store.reader_dispatcher import open_datatree
    from eopf.store.writer_dispatcher import write_datatree

__all__ = ["open_datatree", "write_datatree"]


# PEP 562 lazy exports keep store helpers import-compatible without loading reader/writer stacks eagerly.
def __getattr__(name: str) -> Any:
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
