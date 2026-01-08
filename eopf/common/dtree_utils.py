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
dtree_utils.py

datatree utils

"""

from xarray import DataArray

# since the __getitem__ of stores can not return None
# one can use the NONE_EOV
NONE_Array: DataArray = DataArray(name="None")


def is_None_Array(ar: DataArray) -> bool:
    """DataArray used as replacement for None"""
    return ar.name == "None"


def is_attrs_only(da: DataArray) -> bool:
    return da.equals(DataArray(attrs=da.attrs))
