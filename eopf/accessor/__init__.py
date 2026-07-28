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
"""

The accessor package provides accessor that allow reading and writing the data from files.

All accessor are based on the main abstract EOAccessor class.
"""

# PEP 328 explicit relative imports are intentional here for package re-exports.
from ..common.type_utils import module_available
from .abstract import EOAccessor
from .accessor_factory import EOAccessorRegistry
from .attribute_to_flag_var import FromAttributesToFlagValueAccessor, FromAttributesToVariableAccessor
from .filename_to_variable import FilenameToVariableAccessor, PathToAttrAccessor
from .grib import EOGribAccessor
from .netcdf_accessors import EONetCDFDAttrAccessor, EONetCDFDimensionAccessor
from .xml_accessors import XMLAnglesAccessor, XMLManifestAccessor, XMLMultipleFilesAccessor, XMLTPAccessor

__all__ = [
    "EOAccessor",
    "EOAccessorRegistry",
    "EOGribAccessor",
    "EONetCDFDAttrAccessor",
    "EONetCDFDimensionAccessor",
    "FilenameToVariableAccessor",
    "FromAttributesToFlagValueAccessor",
    "FromAttributesToVariableAccessor",
    "PathToAttrAccessor",
    "XMLAnglesAccessor",
    "XMLManifestAccessor",
    "XMLMultipleFilesAccessor",
    "XMLTPAccessor",
]

if module_available("dask"):
    from .memmap_accessors import FixedMemMapAccessor as FixedMemMapAccessor  # pylint: disable=useless-import-alias
    from .memmap_accessors import MemMapAccessor as MemMapAccessor  # pylint: disable=useless-import-alias
    from .memmap_accessors import (
        MultipleFilesMemMapAccessor as MultipleFilesMemMapAccessor,  # pylint: disable=useless-import-alias
    )
    from .rasterio import (
        EOFoldedMultiSourceRasterIOAccessor as EOFoldedMultiSourceRasterIOAccessor,  # pylint: disable=useless-import-alias
    )
    from .rasterio import (
        EOMultiSourceRasterIOAccessor as EOMultiSourceRasterIOAccessor,  # pylint: disable=useless-import-alias
    )
    from .rasterio import (
        EORasterIOAccessor as EORasterIOAccessor,  # pylint: disable=useless-import-alias
    )
    from .xml_accessors import XMLSingleFileAccessor as XMLSingleFileAccessor  # pylint: disable=useless-import-alias

    __all__.extend(
        [
            "EOFoldedMultiSourceRasterIOAccessor",
            "EOMultiSourceRasterIOAccessor",
            "EORasterIOAccessor",
            "FixedMemMapAccessor",
            "MemMapAccessor",
            "MultipleFilesMemMapAccessor",
            "XMLSingleFileAccessor",
        ],
    )
else:
    EOAccessorRegistry.register_unavailable_accessor(
        "MemMap",
        "S2MemMap",
        "FixedMemMap",
        "MemMapToAttrAccessor",
        "jp2",
        "jp2metadata",
        "multi_source_raster",
        "folded_multi_source_raster",
        "xmlsinglefile",
        dependency="dask",
    )

try:
    from l0.common.eopf_converters.l0_accessors import L0Accessor  # noqa: F401
except ImportError:
    pass
