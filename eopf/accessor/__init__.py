#
# Copyright (C) 2026 CS Group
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

from eopf.accessor.abstract import EOAccessor
from eopf.accessor.accessor_factory import EOAccessorRegistry
from eopf.accessor.attribute_to_flag_var import FromAttributesToFlagValueAccessor, FromAttributesToVariableAccessor
from eopf.accessor.filename_to_variable import FilenameToVariableAccessor, PathToAttrAccessor
from eopf.accessor.grib import EOGribAccessor
from eopf.accessor.netcdf_accessors import EONetCDFDAttrAccessor, EONetCDFDimensionAccessor
from eopf.accessor.xml_accessors import XMLAnglesAccessor, XMLManifestAccessor, XMLMultipleFilesAccessor, XMLTPAccessor
from eopf.common.type_utils import module_available

__all__ = [
    "EOAccessor",
    "EOAccessorRegistry",
    "EONetCDFDimensionAccessor",
    "XMLManifestAccessor",
    "XMLAnglesAccessor",
    "XMLTPAccessor",
    "EOGribAccessor",
    "FromAttributesToVariableAccessor",
    "FromAttributesToFlagValueAccessor",
    "FilenameToVariableAccessor",
    "PathToAttrAccessor",
    "XMLMultipleFilesAccessor",
    "EONetCDFDAttrAccessor",
]

if module_available("dask"):
    from eopf.accessor.memmap_accessors import FixedMemMapAccessor as FixedMemMapAccessor  # pylint: disable=useless-import-alias
    from eopf.accessor.memmap_accessors import MemMapAccessor as MemMapAccessor  # pylint: disable=useless-import-alias
    from eopf.accessor.memmap_accessors import MultipleFilesMemMapAccessor as MultipleFilesMemMapAccessor  # pylint: disable=useless-import-alias
    from eopf.accessor.rasterio import (
        EOFoldedMultiSourceRasterIOAccessor as EOFoldedMultiSourceRasterIOAccessor,  # pylint: disable=useless-import-alias
    )
    from eopf.accessor.rasterio import (
        EOMultiSourceRasterIOAccessor as EOMultiSourceRasterIOAccessor,  # pylint: disable=useless-import-alias
    )
    from eopf.accessor.rasterio import (
        EORasterIOAccessor as EORasterIOAccessor,  # pylint: disable=useless-import-alias
    )
    from eopf.accessor.xml_accessors import XMLSingleFileAccessor as XMLSingleFileAccessor  # pylint: disable=useless-import-alias

    __all__.extend(
        [
            "EORasterIOAccessor",
            "MemMapAccessor",
            "FixedMemMapAccessor",
            "EOMultiSourceRasterIOAccessor",
            "EOFoldedMultiSourceRasterIOAccessor",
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
