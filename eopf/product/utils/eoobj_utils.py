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
eobj_utils.py

Utilities for EOObject manipulation

"""
import re
from typing import Any, Optional, cast

from eopf import EOVariable
from eopf.product.eo_object import EOObject

# since the __getitem__ of stores can not return None
# one can use the NONE_EOV
NONE_EOObj: EOObject = EOVariable(name="None")


def is_None_EOObj(eov: EOObject) -> bool:
    """EOVariable used as replacement for None"""
    return eov.name == "None"


def extract_epsg_code(obj: EOObject) -> Optional[int]:
    eo_object_root = obj
    while eo_object_root.is_root is False:
        eo_object_root = cast(EOObject, eo_object_root.parent)  # should not be None unless eo_object_root.is_root
    crs_epsg_with_prefix: Optional[str] = cast(dict[str, Any], eo_object_root.attrs.get("other_metadata", {})).get(
        "horizontal_CRS_code",
    )
    if crs_epsg_with_prefix is not None:
        crs_epsg_regex = re.compile(r"^EPSG\:(\d+)$")
        if re.match(crs_epsg_regex, crs_epsg_with_prefix):
            return int(re.sub(crs_epsg_regex, r"\1", crs_epsg_with_prefix))
    return None
