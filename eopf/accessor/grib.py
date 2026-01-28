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

grib.py

GRIB data accessor implementation

"""

from typing import (
    TYPE_CHECKING,
    Any,
    Iterable,
    Iterator,
    KeysView,
    MutableMapping,
    Optional,
    cast,
)

import numpy as np
import xarray as xr

from eopf.accessor import EOAccessorFactory
from eopf.accessor.abstract import EOReadOnlyAccessor
from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.common.functions_utils import not_none
from eopf.common.type_utils import Chunk
from eopf.product import EOVariable
from eopf.product.eo_group import EOGroup
from eopf.product.utils.eopath_utils import downsplit_eo_path

if TYPE_CHECKING:  # pragma: no cover
    from eopf.accessor.abstract import EOAccessor
    from eopf.product.eo_object import EOObject


@EOAccessorFactory.register_accessor("grib")
class EOGribAccessor(EOReadOnlyAccessor):
    """
     GRIB file accessor to extract data from Grib
     File is opened using xarray open dataset using cfgrib

    Examples
     --------
     >>> grib_store = EOGribAccessor("AUX_ECMWFT.grib")
     >>> with open_accessor(grib_store, indexpath=""):
     >>>   grib_store["msl"]

    """

    _DATA_KEY = "values"
    _COORDINATE_0_KEY = "distinctLatitudes"
    _COORDINATE_1_KEY = "distinctLongitudes"

    # Known longitude coordinate names in GRIB files
    _LONGITUDE_COORD_NAMES = ["longitude", "lon", "distinctLongitudes", "x"]

    def __init__(self, url: str | AnyPath, **kwargs: Any) -> None:
        super().__init__(url, **kwargs)
        # open is the file reader class.
        self._ds: Optional[xr.Dataset] = None

    @staticmethod
    def _crosses_antimeridian(longitudes: np.ndarray) -> bool:
        """
        Detect if longitude array crosses the antimeridian.

        This checks for:
        1. Large jumps in longitude values indicating crossing (values near both 180 and -180)
        2. Mixed conventions (some values in 0-360 range, some in -180-180 range)

        Parameters
        ----------
        longitudes : np.ndarray
            Array of longitude values

        Returns
        -------
        bool
            True if antimeridian crossing is detected
        """
        # Check if we have both large positive (near 180) and large negative (near -180) values
        has_large_positive = np.any(longitudes > 170)
        has_large_negative = np.any(longitudes < -170)

        # If using -180 to 180 range and crossing the antimeridian
        if has_large_positive and has_large_negative:
            return True

        # Check for mixed conventions (some in 0-360, some in -180-180)
        has_negative = np.any(longitudes < 0)
        has_above_180 = np.any(longitudes > 180)
        if has_negative and has_above_180:
            return True

        return False

    @staticmethod
    def _normalize_longitudes_to_360(longitudes: np.ndarray) -> np.ndarray:
        """
        Convert longitudes to [0, 360] range.

        Values in [-180, 180] are converted to [0, 360].
        Values already in [0, 360] are kept as-is.

        Parameters
        ----------
        longitudes : np.ndarray
            Array of longitude values

        Returns
        -------
        np.ndarray
            Longitude values normalized to [0, 360] range
        """
        return np.mod(longitudes, 360.0)

    def _fix_antimeridian_crossing(self, ds: xr.Dataset) -> xr.Dataset:
        """
        Check for antimeridian crossing and fix longitude coordinates if needed.

        If crossing is detected:
        1. Normalize all longitudes to [0, 360] range
        2. Reindex the dataset with corrected, sorted longitudes

        Parameters
        ----------
        ds : xr.Dataset
            The xarray dataset to check and fix

        Returns
        -------
        xr.Dataset
            The dataset with fixed longitude coordinates (if crossing was detected),
            or the original dataset unchanged
        """
        # Find the longitude coordinate name
        lon_coord_name = None
        for name in self._LONGITUDE_COORD_NAMES:
            if name in ds.coords:
                lon_coord_name = name
                break

        if lon_coord_name is None:
            return ds  # No longitude coordinate found

        lon_values = ds.coords[lon_coord_name].values

        if not self._crosses_antimeridian(lon_values):
            return ds  # No crossing, return unchanged

        # Normalize longitudes to 0-360 range
        new_lon_values = self._normalize_longitudes_to_360(lon_values)

        # Create a new dataset with updated longitude coordinate
        ds = ds.assign_coords({lon_coord_name: new_lon_values})

        # Sort/reindex by the new longitude values to ensure proper ordering
        ds = ds.sortby(lon_coord_name)

        return ds

    def open(
        self,
        mode: OpeningMode | str = OpeningMode.OPEN,
        chunk_sizes: Optional[Chunk] = None,
        **kwargs: Any,
    ) -> "EOAccessor":
        """Open the store in the given mode

        Parameters
        ----------
        mode: OpeningMode | str , optional
            mode to open the store; default to open
        chunk_sizes: Chunk
            Chunk sizes along each dimension
        **kwargs: Any
            extra kwargs of open on library used
        """

        # open is a class (constructor).
        if "mask_and_scale" in kwargs:
            kwargs.pop("mask_and_scale")
        local_path: AnyPath = self.url.get()
        kwargs_args = {key: val for key, val in kwargs.items() if key != "chunks"}
        self._ds = xr.open_dataset(local_path.path, engine="cfgrib", chunks=self._chunk_sizes, **kwargs_args)

        # Fix antimeridian crossing if present (normalize longitudes to 0-360 and reindex)
        self._ds = self._fix_antimeridian_crossing(self._ds)

        # Declare it opened when we know all ressources are allocated
        super().open(mode, chunk_sizes, **kwargs)
        return self

    def close(self) -> None:
        self.check_is_opened()
        not_none(self._ds).close()
        self._ds = None
        super().close()

    def is_group(self, path: str) -> bool:
        self.check_is_opened()
        return path in ["", "/", "coordinates", "/coordinates", "coordinates/", "/coordinates/"]

    def is_variable(self, path: str) -> bool:
        self.check_is_opened()
        group, sub_path = downsplit_eo_path(path)
        if group == "coordinates":
            return sub_path in not_none(self._ds).coords
        return path in not_none(self._ds)

    def iter(self, path: str) -> Iterator[str]:
        self.check_is_opened()
        keys: Iterable[str]
        if path in ["", "/"]:
            keys = ["coordinates", *cast(KeysView[str], not_none(self._ds).keys())]
        elif path in ["coordinates", "/coordinates", "coordinates/", "/coordinates/"]:
            keys = cast(KeysView[str], not_none(self._ds).coords.keys())
        else:
            raise KeyError(f"key {path} not exist")
        return iter(keys)

    def __getitem__(self, key: str) -> "EOObject":
        """

        Parameters
        ----------
        key :
        data name to get from the grib

        Returns
        -------
        EOVariable with data or empty group if the key aims to the group

        """
        self.check_is_opened()
        if self.is_group(key):
            return EOGroup()
        if not self.is_variable(key):
            raise KeyError(f"{key} not found in {self.url}")
        group, sub_path = downsplit_eo_path(key)
        if group == "coordinates":
            data = not_none(self._ds).coords[sub_path]
        else:
            data = not_none(self._ds)[key]
        return EOVariable(data=data)

    def __setitem__(self, key: str, value: "EOObject") -> None:
        raise NotImplementedError()

    def __len__(self) -> int:
        self.check_is_opened()
        # We have one group (coordinates).
        return 1 + len(not_none(self._ds))

    @staticmethod
    def guess_can_read(file_path: str) -> bool:
        return AnyPath(file_path).suffix in [".grib"]

    def write_attrs(self, group_path: str, attrs: Optional[MutableMapping[str, Any]] = None) -> None:
        raise NotImplementedError()
