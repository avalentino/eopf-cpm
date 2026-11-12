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
"""The store package provides stores that allow reading and writing the EOProducts.

All stores are based on the main abstract EOProductStore class.
"""

from __future__ import annotations

from .netcdf_reader import EODataTreeNetCdfReader

# PEP 328 explicit relative imports are intentional here for package re-exports.
from .reader_dispatcher import open_datatree
from .reader_registry import EOReaderRegistry
from .writer_dispatcher import write_datatree
from .zarr_reader import EODataTreeZarrReader

__all__ = ["open_datatree", "write_datatree", "EOReaderRegistry", "EODataTreeNetCdfReader", "EODataTreeZarrReader"]
