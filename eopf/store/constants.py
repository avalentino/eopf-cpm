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

"""Shared store constants."""

# Single source for dispatcher targeting and reader/writer capability checks.
# SAFE still has additional product-name pattern handling in its reader.
ZARR_EXTENSIONS = (".zarr", ".zarr.zip")
NETCDF_EXTENSIONS = (".nc", ".nc.zip")
SAFE_EXTENSIONS = (".SAFE", ".SAFE.zip", ".SEN3", ".SEN3.zip")
SAFE_EXTENSIONS_LOWER = tuple(extension.lower() for extension in SAFE_EXTENSIONS)
