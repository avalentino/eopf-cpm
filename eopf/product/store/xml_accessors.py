from typing import TYPE_CHECKING, Any, Iterator, MutableMapping, Optional, TextIO, Union, List

import lxml
import xarray as xr
import glob
import numpy as np
from datetime import datetime

from eopf.exceptions import StoreNotOpenError, XmlParsingError
from eopf.product.store import EOProductStore
from eopf.product.utils import (  # to be reviewed
    apply_xpath,
    parse_xml,
    translate_structure,
)

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.core.eo_object import EOObject


class XMLAnglesAccessor(EOProductStore):
    def __init__(self, url: str, **kwargs: Any) -> None:
        super().__init__(url)
        self._root = lxml.etree._ElementTree

    def open(self, mode: str = "r", **kwargs: Any) -> None:
        if mode != "r":
            raise NotImplementedError()

        super().open()

        # Recover configuration
        self._root = lxml.etree.parse(self.url)
        try:
            self._namespaces: dict[str, str] = kwargs["namespace"]
        except KeyError as e:
            raise TypeError(f"Missing configuration parameter: {e}")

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

        variable_data = self.create_eo_variable(key)
        return EOVariable(data=variable_data)

    def create_eo_variable(self, xpath: str) -> xr.DataArray:
        """
        This method is used to recover and create datasets with angles values stored under
        <<VALUES>> tag.

        """
        xpath_result = self._root.xpath(xpath, namespaces=self._namespaces)
        if len(xpath_result) == 0:
            raise KeyError(f"invalid xml xpath : {xpath}")
        eo_variable_data = self.get_values(f"{self._root.getpath(xpath_result[0])}/VALUES")
        return eo_variable_data

    def get_values(self, path: str) -> xr.DataArray:
        """
        This method is used to convert data from a xml node to a xarray dataarray

        Parameters
        -------
        path: str
            xpath to node "Values_List" item

        Returns
        -------
        xr.DataArray
        """
        list = self._root.xpath(path, namespaces=self._namespaces)
        # Convert every value from xml to a floating point representation
        array = [[float(i) for i in x.text.split()] for x in list]
        # Create 2d DataArray
        da = xr.DataArray(array, dims=["y_tiepoints", "x_tiepoints"])
        return da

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
        if path.endswith("Values_List"):
            return False
        nodes_matched = self._root.xpath(path, namespaces=self._namespaces)
        return len(nodes_matched) == 1

    # docstr-coverage: inherited
    def is_variable(self, path: str) -> bool:
        if not path.endswith("Values_List"):
            return False
        nodes_matched = self._root.xpath(path, namespaces=self._namespaces)
        return len(nodes_matched) == 1

    def iter(self, path: str) -> Iterator[str]:
        """Has no functionality within this store"""
        yield from ()

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        raise NotImplementedError()


class XMLTPAccessor(EOProductStore):
    def __init__(self, url: str, **kwargs: Any) -> None:
        super().__init__(url)
        self._root = lxml.etree._ElementTree

    def open(self, mode: str = "r", **kwargs: Any) -> None:
        # Assure that given url is path to legacy product or path to MTD_TL.xml file

        try:
            self._xmltp_step: Any = kwargs["step_path"]  # replace Any with actual type (typing issue)
            self._xmltp_value: Any = kwargs["values_path"]
            self._namespaces: Any = kwargs["namespace"]
        except KeyError as e:
            raise TypeError(f"Missing configuration parameter: {e}")
        self._root = lxml.etree.parse(self.url)
        super().open()

    def get_shape(self, xpath: str) -> list[int]:
        """
        This method is used to recover array shape from a given xpath node
        Parameters
        ----------
        xpath: str
            path to dimensions node

        Return
        ----------
        list(int):
            List with dimensions
        """
        list_ = self._root.xpath(xpath, namespaces=self._namespaces)
        return [len(list_), len(list_[0].text.split())]

    def get_tie_points_data(self, path: str) -> xr.DataArray:
        dom = self._root
        shape_y_x = self.get_shape(self._xmltp_value)
        resolution = float(dom.xpath(path, namespaces=self._namespaces)[0].text)
        step = float(dom.xpath(self._xmltp_step, namespaces=self._namespaces)[0].text)
        if path[-1] == "Y":
            data = [resolution - i * step - step / 2 for i in range(shape_y_x[0])]
        elif path[-1] == "X":
            data = [resolution + i * step + step / 2 for i in range(shape_y_x[1])]
        else:
            raise AttributeError("Invalid dimension")
        return xr.DataArray(data)

    def __getitem__(self, key: str) -> "EOObject":
        """
        This method is used to return eo_variables if parameter value match

        Parameters
        ----------
        key: str
            variable name

        Return
        ----------
        EOVariable, if the given key match

        Raise
        ----------
        AttributeError, it the given key doesn't match
        """
        from eopf.product.core import EOVariable

        if not len(self._root.xpath(key, namespaces=self._namespaces)):
            raise TypeError(f"Incorrect xpath {key}")

        return EOVariable(name=key, data=self.get_tie_points_data(key))

    def __iter__(self) -> Iterator[str]:
        raise NotImplementedError()

    def __len__(self) -> int:
        """Has no functionality within this store"""
        return 2

    def __setitem__(self, key: str, value: Any) -> None:
        """Has no functionality within this store"""
        raise NotImplementedError()

    def is_group(self, path: str) -> bool:
        # xmlTP accessors only returns variables
        return False

    def is_variable(self, path: str) -> bool:
        return len(self._root.xpath(path, namespaces=self._namespaces)) == 1

    def iter(self, path: str) -> Iterator[str]:
        """Has no functionality within this store"""
        yield from ()

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        raise NotImplementedError()


class XMLManifestAccessor(EOProductStore):
    KEYS = ["CF", "OM_EOP"]

    def __init__(self, url: str, **kwargs: Any) -> None:
        super().__init__(url)
        self._attrs: MutableMapping[str, Any] = {}
        for key in self.KEYS:
            self._attrs[key] = {}
        self._parsed_xml = None
        self._xml_fobj: Optional[TextIO] = None

    def open(self, mode: str = "r", **kwargs: Any) -> None:
        """Open the store, the xml file and set the necessary configuration parameters

        Parameters
        ----------
        mode: str, optional
            unused
        **kwargs: Any
            extra kwargs through which configuration parameters are passsed
        """
        if mode != "r":
            raise NotImplementedError()

        # get configuration parameters
        try:
            self._metada_mapping: MutableMapping[str, Any] = kwargs["metadata_mapping"]
            self._namespaces: dict[str, str] = kwargs["namespace"]
        except KeyError as e:
            raise TypeError(f"Missing configuration parameter: {e}")

        # open the manifest xml
        super().open(mode=mode)
        self._xml_fobj = open(self.url, mode="r")

    def close(self) -> None:
        if self._xml_fobj is None:
            raise StoreNotOpenError()
        super().close()
        self._xml_fobj.close()
        self._xml_fobj = None

    def __getitem__(self, key: str) -> "EOObject":
        """Getter for CF and OM_EOP attributes of the EOProduct

        Parameters
        ----------
        key: str, optional
            unused

        Returns
        ----------
        The CF an OM_EOP dictionary as attributes of a EOGroup: MutableMapping[str, Any]:
        """
        if self._xml_fobj is None:
            raise StoreNotOpenError("Store must be open before access to it")

        # computes CF and OM_EOP
        if self._parsed_xml is None:
            self._parse_xml()
        self._compute_om_eop()
        self._compute_cf()

        # create an EOGroup and set its attributes with a dictionary containing CF and OM_EOP
        from eopf.product.core import EOGroup

        eog: EOGroup = EOGroup("product_metadata", attrs=self._attrs)
        return eog

    def __iter__(self) -> Iterator[str]:
        """Iterator over the dict containing the CF and OM_EOP attributes of the EOProduct

        Returns
        ----------
        Iterator[str]:
            An iterator over self.KEYS
        """
        if self._xml_fobj is None:
            raise StoreNotOpenError("Store must be open before access to it")
        yield from self.KEYS

    def _parse_xml(self) -> None:
        """Parses the manifest xml and saves it in _parsed_xml

        Raises
        ----------
        StoreNotOpenError
            Trying to parse an xml that was not opened
        XmlParsingError
            Any error while parsing the xml
        """
        if self._xml_fobj is None:
            raise StoreNotOpenError("Store must be open before access to it")

        try:
            self._parsed_xml = parse_xml(self._xml_fobj)
        except Exception as e:
            raise XmlParsingError(f"Exception while computing xfdu dom: {e}")

    def _compute_cf(self) -> None:
        """Computes the CF dictionary of attributes and saves it in _metada_mapping

        Raises
        ----------
        StoreNotOpenError
            Trying to compute CF from an opened that was not opened
        XmlParsingError
            Any error while applying xpath
        """
        if self._xml_fobj is None:
            raise StoreNotOpenError("Store must be open before access to it")

        try:
            cf = {
                attr: apply_xpath(self._parsed_xml, self._metada_mapping["CF"][attr], self._namespaces)
                for attr in self._metada_mapping["CF"]
            }
            self._attrs["CF"] = cf
        except Exception as e:
            raise XmlParsingError(f"Exception while computing CF: {e}")

    def _compute_om_eop(self) -> None:
        """Computes the OM_EOP dictionary of attributes and saves it in _metada_mapping

        Raises
        ----------
        StoreNotOpenError
            Trying to compute CF from an opened that was not opened
        XmlParsingError
            Any error while from translate_structure
        """
        if self._xml_fobj is None:
            raise StoreNotOpenError("Store must be open before access to it")

        try:
            eop = {
                attr: translate_structure(self._metada_mapping["OM_EOP"][attr], self._parsed_xml, self._namespaces)
                for attr in self._metada_mapping["OM_EOP"]
            }
            self._attrs["OM_EOP"] = eop
        except Exception as e:
            raise XmlParsingError(f"Exception while computing OM_EOP: {e}")

    def __len__(self) -> int:
        """Has no functionality within this store"""
        raise NotImplementedError()

    def __setitem__(self, key: str, value: "EOObject") -> None:
        raise NotImplementedError()

    def is_group(self, path: str) -> bool:
        raise NotImplementedError()

    def is_variable(self, path: str) -> bool:
        raise NotImplementedError()

    def iter(self, path: str) -> Iterator[str]:
        """Has no functionality within this store"""
        raise NotImplementedError()

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        raise NotImplementedError()


class NDimensionalXPath:
    """Representation of an N-dimensional data structure containing XML elements.
    These elements are derived applying multiple xpath expressions on multiple XML files having the same structure.

    Parameters
    ----------
    xml_etree_roots: list[lxml._ElementTree]
        list of XML roots
    xpath_list: list[str]
        list of xpath strings to be applied on each XML tree root
    expand_array_nodes: bool, optional
        If True, each XML Element extracted from the xpaths may contain an array of values
    """
    def __init__(self, xml_etree_roots, xpath_list, expand_array_nodes=True):
        self._list = self._recursive_xpath(xml_etree_roots, xpath_list)
        if expand_array_nodes:
            self._expand_array_nodes()
        self._gen = None

    def _recursive_xpath(self, elem_list, xpath_list):
        """Recursively apply a list of xpaths on a list of XML elements.

        Parameters
        ----------
        elem_list: list[lxml._ElementTree]
            list of XML elements
        xpath_list: list[str]
            list of xpath strings to be applied on each XML element

        Return
        ----------
        list[lxml._ElementTree]
        """
        if len(xpath_list) == 1:
            #return [elem.xpath(xpath_list[0]) for elem in elem_list]
            return [extracted[0] if len(extracted := elem.xpath(xpath_list[0])) == 1 else extracted for elem in elem_list]
        else:
            return [self._recursive_xpath(elem.xpath(xpath_list[0]), xpath_list[1:]) for elem in elem_list]

    def _expand_array_nodes(self, sep=None):
        """Expand each XML element in the data structure as an array of values.

        Parameters
        ----------
        sep: str, optional
            Separator used to expand the textual content of each XML element
        """
        for idx, elem in self.enumerate():
            split_array = elem.text.split(sep)
            if len(split_array) > 1:
                self[idx] = []
                for value in split_array:
                    new_el = lxml.etree.Element(elem.tag)
                    new_el.text = value
                    self[idx].append(new_el)

    def __getitem__(self, key):
        to_ret = self._list[key[0]]
        for idx in key[1:]:
            to_ret = to_ret[idx]
        return to_ret

    def __setitem__(self, key, value):
        last_list = self._list
        while len(key) > 1:
            last_list = last_list[key[0]]
            key = key[1:]
        last_list[key[0]] = value

    def __iter__(self):
        self._gen = self.enumerate()
        return self

    def __next__(self):
        next_idx, next_val = next(self._gen)
        return next_val

    def __len__(self):
        num_elems = 0
        for v in self:
            num_elems += 1
        return num_elems

    def enumerate(self):
        """Generator yielding tuples in the form (index, value), where index is a tuple that can be used as an index,
        and value is an XML Element.

        Yields
        ----------
        (index, lxml._Element)
        """
        yield from self._enumerate(self._list, None)

    @staticmethod
    def _enumerate(lst, index):
        if isinstance(lst, lxml.etree._Element):
            yield (index,), lst
        else:
            for my_index, my_value in enumerate(lst):
                for sub_index, sub_value in NDimensionalXPath._enumerate(my_value, my_index):
                    if index is None:
                        yield sub_index, sub_value
                    else:
                        yield (index, *sub_index), sub_value

    def get_ndarray_shape(self):
        """Computes the shape of the N-dimensional array obtained from a list-of-list of depth N containing XML elements.
        The function computes also the amount of padding necessary in each dimension so that the N-dimensional array
        is not ragged.

        Return
        ----------
        list[int]
        """
        if len(self) == 0:
            return None
        return self._get_ndarray_shape(self._list)

    @staticmethod
    def _get_ndarray_shape(lst):
        """Computes the shape of the N-dimensional array obtained from a list-of-list of depth N containing XML elements.
        The function computes also the amount of padding necessary in each dimension so that the N-dimensional array
        is not ragged.
        Attention: the function assumes the tree representing the list-of-list is balanced, i.e. evey node has the same depth

        Parameters
        ----------
        lst: list
            list of lists of depth N corresponding to an N-dimensional array
        Return
        ----------
        list[int]
        """
        if isinstance(lst, lxml.etree._Element):
            return None

        max_sublist_shape = NDimensionalXPath._get_ndarray_shape(lst[0])
        if max_sublist_shape is None:
            return [len(lst)]

        for list_elem in lst[1:]:
            sublist_shape = NDimensionalXPath._get_ndarray_shape(list_elem)
            max_sublist_shape = [max(a, b) for a, b in zip(max_sublist_shape, sublist_shape)]
        return [len(lst), *max_sublist_shape]

    def to_ndarray(self, decode_function, type_str, default_value):
        """Creates a Numpy ndarray representation of the N-dimensional structure of XML elements generated by the xpath

        Parameters
        ----------
        decode_function: function
            function used to decode the xpath elements
        type_str: str
            string representation of the type of the output ndarray
        default_value: Any
            default value of the output ndarray. This is used only in case padding is necessary.
        Return
        ----------
        numpy.ndarray
        """
        shape = self.get_ndarray_shape()
        array = np.full(shape, default_value, dtype=type_str)
        for index, value in self.enumerate():
            array_index = np.pad(index, (0, len(shape)-len(index)))
            array[tuple(array_index)] = decode_function(value)
        return array


class XMLMultiSourceAccessor(EOProductStore):
    """Store representation to access multiple XML files and convert their fields in N-dimensional variables

    Inherits from EOProductStore

    Parameters
    ----------
    url: str
        path url or the target store

    Attributes
    ----------
    url: str
        url to the target store
    """
    def __init__(self, url: str, **kwargs: Any) -> None:
        super().__init__(url)
        self._root = None
        self.url = [p for p in glob.iglob(url)]
        self._source_order = None
        self._target_type = None

    def open(self, mode: str = "r", **kwargs: Any) -> None:
        """Open the store in the given mode

        Parameters
        ----------
        mode: str, optional
            mode to open the store
        **kwargs: Any
            extra kwargs of open on library used
        """
        if mode != "r":
            raise NotImplementedError()

        super().open()

        try:
            self._source_order = kwargs["source_order"]
            self._target_type = kwargs["target_type"]
        except KeyError as e:
            raise TypeError(f"Missing configuration parameter: {e}")

        self._sort_source_urls()
        self._root = [lxml.etree.parse(url) for url in self.url]

    def _sort_source_urls(self):
        """
        Sort the URLS contained in self.url according to the priority given in self._source_order
        """
        sorted_urls = []
        for src_id in self._source_order:
            sorted_urls += [matching_url for matching_url in self.url if src_id in matching_url]
        self.url = sorted_urls

    def _expand_array_nodes_from_target_type(self) -> bool:
        """
        Based on the target type, returns True if the XML field could be an array, otherwise False

        Return
        ----------
        bool
        """
        if 'enumeration' in self._target_type:
            return False
        elif self._target_type['name'] == 'complex64':
            return False
        else:
            return True

    def _decode_function_from_target_type(self):
        """
        This method is used to map a decode function to each target type

        Return
        ----------
        function
        """
        if 'enumeration' in self._target_type:
            return lambda x, dic=self._target_type['enumeration']: dic[x.text]

        elif self._target_type['name'] == 'datetime64[us]':
            return lambda x: np.datetime64(datetime.fromisoformat(x.text))

        elif self._target_type['name'] == 'float32':
            return lambda x: np.float32(x.text)

        elif self._target_type['name'] == 'int32':
            return lambda x: np.int32(x.text)

        elif self._target_type['name'] == 'bool':
            return lambda x: x.text == 'true' or x.text == 'True'

        elif self._target_type['name'] == 'complex64':
            return lambda x: float(x.find('re').text) + 1j * float(x.find('im').text)

        elif self._target_type['name'] == '|S128':
            return lambda x: x.text

        else:
            raise NotImplementedError

    def __getitem__(self, key: str) -> "EOObject":
        """
        This method is used to return eo_variables if parameters value match

        Parameters
        ----------
        key: str
            String containing multiple xpath expressions separated by the '#' character.
            For each source file in self._root, all the xpath expressions are executed sequentially to create
            different dimensions of the output variable.
            corresponds to a different

        Return
        ----------
        EOVariable
        """
        from eopf.product.core import EOVariable

        nd_xml_elem = NDimensionalXPath(self._root,
                                        key.split('#'),
                                        expand_array_nodes=self._expand_array_nodes_from_target_type())
        decode_function = self._decode_function_from_target_type()
        ndarray = nd_xml_elem.to_ndarray(decode_function, self._target_type['name'], self._target_type['default_value'])
        if len(ndarray.shape) == 0:
            raise KeyError
        return EOVariable(data=ndarray)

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
        nd_xml_elem = NDimensionalXPath(self._root,
                                        path.split('#'),
                                        expand_array_nodes=False)
        if not nd_xml_elem:
            return False
        return True

    def iter(self, path: str) -> Iterator[str]:
        """Has no functionality within this store"""
        if not self.is_variable(path):
            raise KeyError
        yield from ()

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        raise NotImplementedError()
