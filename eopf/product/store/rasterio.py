import glob
import pathlib
from collections.abc import MutableMapping
from typing import TYPE_CHECKING, Any, Iterator, List, Optional, Union

import numpy as np
import rioxarray
import xarray

from eopf.exceptions import StoreNotOpenError
from eopf.product.store.abstract import EOProductStore

if TYPE_CHECKING:  # pragma: no cover

    from eopf.product.core.eo_object import EOObject


class EORasterIOAccessor(EOProductStore):
    """
    Accessor representation to access Raster like jpg2000 or tiff.

    Parameters
    ----------
    url: str
        path or url to access

    Attributes
    ----------
    url: str
        path or url to access
    """

    def __init__(self, url: str) -> None:
        super().__init__(url)
        self._ref: Optional[Any] = None
        self._mode: Optional[str] = None

    def __getitem__(self, key: str) -> Any:
        from eopf.product.core.eo_group import EOGroup
        from eopf.product.core.eo_variable import EOVariable

        if self._ref is None:
            raise StoreNotOpenError("Store must be open before access to it")
        node = self._select_node(key)
        if isinstance(node, xarray.Variable):
            return EOVariable(data=node)

        if isinstance(node, xarray.core.coordinates.Coordinates):
            return EOGroup(
                variables={key: EOVariable(data=value.variable.to_base_variable()) for key, value in node.items()},
            )

        group = EOGroup()
        group["value"] = EOVariable(data=node.data)
        group["coordinates"] = EOGroup(
            variables={key: EOVariable(data=value.variable.to_base_variable()) for key, value in node.coords.items()},
        )
        return group

    def __len__(self) -> int:
        if self._ref is None:
            raise StoreNotOpenError("Store must be open before access to it")
        return 2

    def __setitem__(self, key: str, value: "EOObject") -> None:  # pragma: no cover
        if self._mode == "r":
            raise KeyError("This is only available in writing mode")
        if self._ref is None:
            raise StoreNotOpenError("Store must be open before accessing it")

        if "[^/]STAR" in self.url:
            import re
            from pathlib import Path
            r = re.search(r"S2[A-D]_MSI(L1C|L2A)_(\d{8}T\d{6})_.*_(T\d{2}[A-Z]{3})_.*", self.url)
            if r:
                breakpoint()
                abs_orbit = "A026231"
                tile_name = r[1] + "_" + r[3] + "_"+ abs_orbit + "_" + r[2]
                url = Path(self.url.replace("[^/]STAR", tile_name))
                breakpoint()
        else:
            url = Path(self.url)

        if len(value.dims) == 2:
            print(self.url, key, value.dims)
            import xarray
            import numpy as np
            if value.dtype == np.dtype("float64"):
               value = value.astype(np.uint8)
            da = xarray.DataArray(value)
            da.rio.set_spatial_dims(x_dim=value.dims[1], y_dim=value.dims[0])
 
            da.rio.to_raster(
                url,
                lock = True,
                compute = True
            ) 
        else:
            print(f">>>>>>>>>> no {self.url}, {key}, {value.dims}")

    # docstr-coverage: inherited
    def close(self) -> None:
        if self._ref is None:
            raise StoreNotOpenError("Store must be open before access to it")
        super().close()
        self._mode = None
        self._ref = None

    # docstr-coverage: inherited
    @property
    def is_erasable(self) -> bool:
        return False

    # docstr-coverage: inherited
    def is_group(self, path: str) -> bool:
        try:
            node = self._select_node(path)
            return isinstance(node, (xarray.core.coordinates.Coordinates, xarray.DataArray))
        except KeyError:
            return False

    # docstr-coverage: inherited
    def is_variable(self, path: str) -> bool:
        try:
            node = self._select_node(path)
            return isinstance(node, xarray.Variable)
        except KeyError:
            return False

    # docstr-coverage: inherited
    @property
    def is_writeable(self) -> bool:
        return True

    # docstr-coverage: inherited
    def iter(self, path: str) -> Iterator[str]:
        node = self._select_node(path)
        if path in ["", "/"]:
            return iter(["value", "coordinates"])

        if isinstance(node, xarray.core.coordinates.Coordinates):
            return iter(node.keys())  # type: ignore

        return iter([])

    # docstr-coverage: inherited
    def open(self, mode: str = "r", **kwargs: Any) -> None:
        super().open(mode=mode)
        if "chunks" not in kwargs:
            kwargs["chunks"] = True
        if mode == "r":
            self._ref = rioxarray.open_rasterio(self.url, **kwargs)
        else:
            self._ref = True
        self._mode = mode

    # docstr-coverage: inherited
    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:  # pragma: no cover
        raise NotImplementedError

    # docstr-coverage: inherited
    @staticmethod
    def guess_can_read(file_path: str) -> bool:
        return pathlib.Path(file_path).suffix in [".tiff", ".tif", ".jp2"]

    def _select_node(self, path: str) -> Union[xarray.DataArray, xarray.Variable, xarray.core.coordinates.Coordinates]:
        if self._ref is None:
            raise StoreNotOpenError("Store must be open before access to it")

        if isinstance(self._ref, (list, xarray.Dataset)):
            raise NotImplementedError

        if path in ["", "/"]:
            return self._ref

        if path in ["value", "/value"]:
            return self._ref.variable

        if any(path.startswith(key) for key in ["coordinates", "/coordinates"]):
            path = path.partition("coordinates")[-1]
            if not path:
                return self._ref.coords
            if path.startswith("/"):
                path = path[1:]
            if path in self._ref.coords:
                return self._ref.coords[path].variable.to_base_variable()
        raise KeyError()


class EOMultiSourceRasterIOAccessor(EOProductStore):
    """Accessor representation to access rasters like jpg2000 or tiff from multiple files and stacking them together.

    Parameters
    ----------
    url: str
        path or url to access

    Attributes
    ----------
    url: str
        path or url to access
    """

    def __init__(self, url: str):
        super().__init__("")
        self.urls: List[str] = [p for p in glob.iglob(url)]
        self._source_order: List[str] = []
        self._stores: List[EORasterIOAccessor] = []

    def open(self, mode: str = "r", **kwargs: Any) -> None:
        if mode != "r":
            raise NotImplementedError()

        super().open()
        try:
            self._source_order = kwargs["source_order"]
        except KeyError as e:
            raise TypeError(f"Missing configuration parameter: {e}")

        if not self.urls:
            raise FileNotFoundError
        self._sort_source_urls()
        self._stores = [EORasterIOAccessor(url) for url in self.urls]
        for store in self._stores:
            # FIXME: rioxarray fails to open the raster in case of complex data if chunks != None
            store.open(mode)

    def _get_ndarray_from_stores(self) -> np.typing.NDArray[Any]:
        ndarray_list = [store["value"] for store in self._stores]
        padded_shape = np.stack([arr.shape for arr in ndarray_list]).max(axis=0)
        pad_width_list = []
        for ndarray in ndarray_list:
            pad_width = []
            for nth_dim_pad, nth_dim_shape in zip(padded_shape, ndarray.shape):
                pad_width.append([0, nth_dim_pad - nth_dim_shape])
            pad_width_list.append(pad_width)
        return np.concatenate(
            [np.pad(arr, pad_width, constant_values=np.nan) for arr, pad_width in zip(ndarray_list, pad_width_list)],
        )

    def __getitem__(self, key: str) -> "EOObject":
        """
        This method is used to return eo_variables if parameters value match

        Parameters
        ----------
        key: str
            xpath

        Return
        ----------
        EOVariable
        """
        from eopf.product.core import EOVariable

        ndarray = self._get_ndarray_from_stores()
        return EOVariable(data=ndarray)

    def _sort_source_urls(self) -> None:
        """
        Sort the URLS contained in self.urls according to the priority given in self._source_order
        """
        sorted_urls = []
        for src_id in self._source_order:
            sorted_urls += [matching_url for matching_url in self.urls if src_id in matching_url]
        self.urls = sorted_urls

    def __iter__(self) -> Iterator[str]:
        """Has no functionality within this store"""
        yield from ()

    def __len__(self) -> int:
        """Has no functionality within this accessor"""
        return 0

    def __setitem__(self, key: str, value: Any) -> None:
        """Has no functionality within this store"""
        raise NotImplementedError()

    # docstr-coverage: inherited
    def is_group(self, path: str) -> bool:
        return False

    # docstr-coverage: inherited
    def is_variable(self, path: str) -> bool:
        if path in ["", "/"]:
            return False
        return True

    def iter(self, path: str) -> Iterator[str]:
        """Has no functionality within this store"""
        if not self.is_variable(path):
            raise KeyError
        yield from ()

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        raise NotImplementedError()


class EOFoldedMultiSourceRasterIOAccessor(EOMultiSourceRasterIOAccessor):
    """Accessor representation to access rasters like jpg2000 or tiff from multiple files and stacking them together.
    Optionally, one of the dimensions of the N-dimensinal raster can be folded to generate a N+1-dimensional raster.

    Parameters
    ----------
    url: str
        path or url to access

    Attributes
    ----------
    url: str
        path or url to access
    """

    def open(self, mode: str = "r", **kwargs: Any) -> None:
        super().open(**kwargs)
        try:
            self._dimension_to_fold = kwargs["dimension_to_fold"]
            self._folded_dimension_size_xpath = kwargs["folded_dimension_size"]
        except KeyError as e:
            raise TypeError(f"Missing configuration parameter: {e}")

    def _parse_xml_xpath(self, xml_xpath: str) -> str:
        """
        Extracts the value of an xpath from a XML file.

        Parameters
        ----------
        key: str
            String in the form 'xml_file_path:xpath'

        Return
        ----------
        str
        """
        import lxml

        xml_url, xpath = xml_xpath.split(":")
        try:
            curr_dir = pathlib.Path(self.urls[0]).parent
            xml_file = next(curr_dir.glob(xml_url))
            xpath_list = lxml.etree.parse(str(xml_file)).xpath(xpath)
            elem = xpath_list[0]
        except (StopIteration, IndexError):
            raise KeyError
        return elem.text

    def __getitem__(self, key: str) -> "EOObject":
        """
        This method is used to return eo_variables if parameters value match

        Parameters
        ----------
        key: str
            xpath

        Raise
        ----------
        AttributeError, it the given key doesn't match

        Return
        ----------
        EOVariable
        """
        from eopf.product.core import EOVariable

        folded_dimension_size = int(self._parse_xml_xpath(self._folded_dimension_size_xpath))
        ndarray = super()._get_ndarray_from_stores()
        if self._dimension_to_fold != 1:
            raise NotImplementedError
        else:
            folded_shape = [ndarray.shape[0], -1, folded_dimension_size, ndarray.shape[2]]
        reshaped_ndarray = np.reshape(ndarray, folded_shape)
        return EOVariable(data=reshaped_ndarray)
