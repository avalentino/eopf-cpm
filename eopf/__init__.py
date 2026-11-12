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
"""Earth Observation Platform Core Python Modules"""

from __future__ import annotations

__version__ = "3.1.0rc3"

# PEP 328 explicit relative imports are intentional here for package re-exports.
from .config import EOConfiguration
from .product import dataarray_cpm_accessor as _dataarray_cpm_accessor  # noqa: F401
from .product import datatree_cpm_accessor as _datatree_cpm_accessor  # noqa: F401
from .store.reader_dispatcher import open_datatree
from .store.reader_registry import EOReaderRegistry
from .store.writer_dispatcher import write_datatree

__version__ = "3.1.0rc1"


# More features to be imported and listed here
__all__ = [
    "EOConfiguration",
    "__version__",
    "open_datatree",
    "write_datatree",
    "EOReaderRegistry",
]
