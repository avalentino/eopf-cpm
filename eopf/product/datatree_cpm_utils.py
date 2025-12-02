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
datatree_cpm_utils.py

mixins for eovariables

"""
# scale_mask_utils_refactored.py
from __future__ import annotations

from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:  # pragma: no cover
    from eopf.store.mapping_manager import EOPFAbstractMappingManager




def get_short_names_from_mappings(
    mapping_manager: "EOPFAbstractMappingManager" , product_type: str, processing_version: str, relative_path: Optional[str] = None
) -> dict[str, str]:
    """
    Retrieve short_names from mapping based on product_type

    Parameters
    ----------
    mapping_manager: the mapping manager to get shortnames from
    product_type: str
    processing_version: str
        version of product_type

    Returns
    -------
    short names dictionary dict[str, str]
    """

    eop_short_names: dict[str, str] = {}
    if product_type not in ["", " ", "\x00"]:
        mapping_short_names = mapping_manager.parse_shortnames(
            product_type=product_type,
            processing_version=processing_version,
        )
        if mapping_short_names is None:
            return eop_short_names

        if relative_path is None or relative_path == "/":
            for short_name, abs_path in mapping_short_names:
                eop_short_names[short_name] = abs_path
        else:
            eop_path = PurePosixPath(relative_path)
            for short_name, abs_path in mapping_short_names:
                try:
                    rel_path = PurePosixPath(abs_path).relative_to(eop_path)
                    eop_short_names[short_name] = str(rel_path)
                except ValueError:
                    pass

    return eop_short_names