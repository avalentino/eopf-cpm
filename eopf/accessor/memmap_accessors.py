import errno
import glob
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, Iterator, MutableMapping

import numpy as np

from eopf.accessor import EOAccessorFactory
from eopf.accessor.abstract import AccessorStatus, EOAccessor
from eopf.accessor.memmap_accessors_impl import FixedMemMap, MemMap, MultipleFileMemMap
from eopf.exceptions.errors import AccessorInvalidRequestError, MissingArgumentError
from eopf.logging.log import EOLogging
from eopf.product import EOVariable

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.eo_object import EOObject


@EOAccessorFactory.register_accessor("MemMap")
class MemMapAccessor(EOAccessor):
    def __init__(self, url: str, **kwargs: Any) -> None:
        super().__init__(url)
        url = next(glob.iglob(url), url)

        try:
            self._primary_header_length_bytes = kwargs["primary_header_length_bytes"]
            self._ancillary_header_length_bytes = kwargs["ancillary_header_length_bytes"]
            self._packet_length_start_position_bytes = kwargs["packet_length_start_position_bytes"]
            self._packet_length_stop_position_bytes = kwargs["packet_length_stop_position_bytes"]
        except KeyError as e:
            raise MissingArgumentError(f"Missing configuration parameter: {e} in {kwargs} for file {url}")

        self._memmap: Any = MemMap(
            url,
            self._primary_header_length_bytes,
            self._ancillary_header_length_bytes,
            self._packet_length_start_position_bytes,
            self._packet_length_stop_position_bytes,
        )
        self.url = url
        self._target_type = None

    def open(self, mode: str = "r", **kwargs: Any) -> None:
        try:
            self._target_type = kwargs["target_type"]
        except KeyError as e:
            raise MissingArgumentError(f"Missing configuration parameter: {e}")

        if self._status == AccessorStatus.OPEN:
            return

        if mode == "r" and not os.path.isfile(self.url):
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), self.url)

        super().open(mode=mode)
        if mode == "r":
            self._memmap.load_buffer()
        elif mode == "w":
            self._memmap._tobesaved = True

    def close(self) -> None:
        if self._memmap._tobesaved is True:
            self._memmap.save_buffer()
        self._memmap.reset()
        return super().close()

    def set_config(self, conf: dict[str, Any]) -> None:
        super().set_config(conf)
        if "target_type" in conf:
            self._target_type = conf["target_type"]

    @staticmethod
    def strip_config(conf: dict[str, Any]) -> dict[str, Any]:
        new_conf = conf.copy()
        new_conf.pop("target_type", "")
        return new_conf

    def __getitem__(self, key: slice) -> "EOObject":  # type: ignore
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

        offset_in_bits = key.start
        length_in_bits = key.step

        ndarray = self._memmap.parse_key(offset_in_bits, length_in_bits, self._target_type)
        if len(ndarray.shape) == 0:
            raise KeyError(f"{self.url} don't have {slice} valid array")
        return EOVariable(data=ndarray)

    def __iter__(self) -> Iterator[str]:
        """Has no functionality within this store"""
        yield from ()

    def __len__(self) -> int:
        """Has no functionality within this accessor"""
        return 0

    def __setitem__(self, key: Any, value: Any) -> None:
        """Has no functionality within this store"""

        offset_in_bits = key.start
        length_in_bits = key.step

        self._memmap.build_buffer(self._reconversion_attrs)

        self._memmap.write_key(offset_in_bits, length_in_bits, np.asarray(value), self._target_type)

    def is_group(self, path: str) -> bool:
        return False

    def is_variable(self, path: str) -> bool:
        return True

    def iter(self, path: str) -> Iterator[str]:
        """Has no functionality within this store"""
        yield from ()

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        raise NotImplementedError()


@EOAccessorFactory.register_accessor("S2MemMap")
class MultipleFilesMemMapAccessor(EOAccessor):
    def __init__(self, url: str, **kwargs: Any) -> None:
        super().__init__(url)
        self._urls = sorted(glob.glob(url))
        try:
            self._primary_header_length_bytes = kwargs["primary_header_length_bytes"]
            self._ancillary_header_length_bytes = kwargs["ancillary_header_length_bytes"]
            self._packet_length_start_position_bytes = kwargs["packet_length_start_position_bytes"]
            self._packet_length_stop_position_bytes = kwargs["packet_length_stop_position_bytes"]
        except KeyError as e:
            raise MissingArgumentError(f"Missing configuration parameter: {e} in {kwargs} for regex {url}")
        if len(self._urls) == 0:
            self._memmap: MultipleFileMemMap = MultipleFileMemMap(
                [self.url],
                self._primary_header_length_bytes,
                self._ancillary_header_length_bytes,
                self._packet_length_start_position_bytes,
                self._packet_length_stop_position_bytes,
            )
        else:
            self._memmap = MultipleFileMemMap(
                self._urls,
                self._primary_header_length_bytes,
                self._ancillary_header_length_bytes,
                self._packet_length_start_position_bytes,
                self._packet_length_stop_position_bytes,
            )
        self._target_type = None

    def open(self, mode: str = "r", **kwargs: Any) -> None:
        try:
            self._target_type = kwargs["target_type"]
        except KeyError as e:
            raise MissingArgumentError(f"Missing configuration parameter: {e}")

        if self._status == AccessorStatus.OPEN:
            return
        if len(self._urls) == 0 and mode == "r":
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), self.url)

        for url in self._urls:
            if mode == "r" and not os.path.isfile(url):
                raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), url)
        super().open(mode=mode)
        if mode == "r":
            self._memmap.load_buffer()
        elif mode == "w":
            self._memmap._tobesaved = True

    def close(self) -> None:
        if self._memmap._tobesaved is True:
            self._memmap.save_buffer()
        self._memmap.reset()
        return super().close()

    def __getitem__(self, key: slice) -> "EOObject":  # type: ignore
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

        offset_in_bits = key.start
        length_in_bits = key.step

        ndarray = self._memmap.parse_key(offset_in_bits, length_in_bits, self._target_type)
        if len(ndarray.shape) == 0:
            raise KeyError(f"{self.url} don't have {slice} valid array")
        return EOVariable(data=ndarray)

    def __delitem__(self, key: str) -> None:
        pass

    def __iter__(self) -> Iterator[str]:
        """Has no functionality within this store"""
        yield from ()

    def __len__(self) -> int:
        """Has no functionality within this accessor"""
        return 0

    def __setitem__(self, key: Any, value: Any) -> None:
        """Has no functionality within this store"""

        offset_in_bits = key.start
        length_in_bits = key.step

        self._memmap.build_buffer(self._reconversion_attrs)
        self._memmap.write_key(offset_in_bits, length_in_bits, np.asarray(value), self._target_type)

    def is_group(self, path: str) -> bool:
        return False

    def is_variable(self, path: str) -> bool:
        return True

    def iter(self, path: str) -> Iterator[str]:
        """Has no functionality within this store"""
        yield from ()

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        raise NotImplementedError()

    @staticmethod
    def strip_config(conf: dict[str, Any]) -> dict[str, Any]:
        new_conf = conf.copy()
        new_conf.pop("target_type", "")
        return new_conf

    def set_config(self, conf: dict[str, Any]) -> None:
        super().set_config(conf)
        if "target_type" in conf:
            self._target_type = conf["target_type"]


@EOAccessorFactory.register_accessor("FixedMemMap")
class FixedMemMapAccessor(EOAccessor):
    """
    Accessor for fixed length binary packet files
    """

    def __init__(self, url: str, **kwargs: Any) -> None:
        super().__init__(url)
        url = next(glob.iglob(url), url)
        try:
            self._fixed_packet_length_bytes = kwargs["packet_length_bytes"]
        except KeyError as e:
            raise MissingArgumentError(f"Missing configuration parameter: {e} in {kwargs} for regex {url}")
        self._memmap: Any = FixedMemMap(url, fixed_packet_length_bytes=self._fixed_packet_length_bytes)
        self.url = url
        self._target_type = None

    def open(self, mode: str = "r", **kwargs: Any) -> None:
        try:
            self._target_type = kwargs["target_type"]
        except KeyError as e:
            raise MissingArgumentError(f"Missing configuration parameter: {e}")

        if self._status == AccessorStatus.OPEN:
            return

        if mode == "r" and not os.path.isfile(self.url):
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), self.url)

        super().open(mode=mode)
        if mode == "r":
            self._memmap.load_buffer()
        elif mode == "w":
            self._memmap._tobesaved = True

    def close(self) -> None:
        if self._memmap._tobesaved is True:
            self._memmap.save_buffer()
        self._memmap.reset()
        return super().close()

    def __getitem__(self, key: slice) -> "EOObject":  # type: ignore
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
        offset_in_bits = key.start
        length_in_bits = key.stop - offset_in_bits

        ndarray = self._memmap.parse_key(offset_in_bits, length_in_bits, self._target_type)
        if len(ndarray.shape) == 0:
            raise KeyError(f"{self.url} don't have {slice} valid array")
        return EOVariable(data=ndarray)

    def __iter__(self) -> Iterator[str]:
        """Has no functionality within this store"""
        yield from ()

    def __len__(self) -> int:
        """Has no functionality within this accessor"""
        return 0

    def __setitem__(self, key: Any, value: Any) -> None:
        """Has no functionality within this store"""

        offset_in_bits = key.start
        length_in_bits = key.stop - offset_in_bits

        self._memmap.build_buffer(self._reconversion_attrs.size)
        self._memmap.write_key(
            offset_in_bits,
            length_in_bits,
            np.asarray(value),
            self._target_type,
        )

    def is_group(self, path: str) -> bool:
        return False

    def is_variable(self, path: str) -> bool:
        return True

    def iter(self, path: str) -> Iterator[str]:
        """Has no functionality within this store"""
        yield from ()

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        raise NotImplementedError()

    @staticmethod
    def strip_config(conf: dict[str, Any]) -> dict[str, Any]:
        new_conf = conf.copy()
        new_conf.pop("target_type", "")
        return new_conf

    def set_config(self, conf: dict[str, Any]) -> None:
        super().set_config(conf)
        if "target_type" in conf:
            self._target_type = conf["target_type"]


@EOAccessorFactory.register_accessor("MemMapToAttrAccessor")
class MemMapToAttrAccessor(EOAccessor):

    DAT_FILE_IDENTIFIER = ".dat"
    MAPPING_PATH_DELIMITER = ":"
    PATCKET_LEN_ATTR = "packet_length_bytes"

    def __init__(self, url: str, **kwargs: Any) -> None:
        super().__init__(url)
        self.url = url  # path to the product dir

        self._log = EOLogging().get_logger()
        self._dat_attrs: Dict[str, Any] = {}

    def open(self, mode: str = "r", **kwargs: Any) -> None:

        # check mandatory config parameters
        mandatory_config_params = ["mapping", "types_mapping"]
        for p in mandatory_config_params:
            if p not in kwargs.keys():
                raise MissingArgumentError(f"Missing configuration parameter: {p}")

        # save kwargs for later user
        self.kwargs = kwargs

        # check the existence of the product when reading
        if mode == "r" and not Path(self.url).is_dir():
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), self.url)

        super().open(mode=mode)

    def close(self) -> None:
        return super().close()

    def parse_dat_attr(self, mapping_path: str, eop_path: str) -> Dict[str, Any]:
        from ast import literal_eval

        from eopf.formatting import EOFormatterFactory

        expanded_dat_attr = {}

        _, formatter, unformatted_mapping_path = EOFormatterFactory().get_formatter(mapping_path)

        file_regex, slice_tuple, dtype = unformatted_mapping_path.split(self.MAPPING_PATH_DELIMITER)
        file_path_regex = str(Path(self.url).joinpath(file_regex))
        expanded_dat_attr["formatter"] = formatter
        expanded_dat_attr["file_path"] = next(glob.iglob(file_path_regex), None)
        expanded_dat_attr["eop_path"] = eop_path
        expanded_dat_attr["slice"] = slice(*literal_eval(slice_tuple))
        expanded_dat_attr["dtype"] = self.kwargs["types_mapping"][dtype]
        return expanded_dat_attr

    def extract_dat_attrs(self, dict_attrs: Dict[str, Any], eop_path: Path) -> list[Dict[str, Any]]:

        list_dat_attrs = []
        for k in dict_attrs:
            if isinstance(dict_attrs[k], dict):
                # recursively parse sub dictionaries of attrs
                sub_dict_attrs = self.extract_dat_attrs(dict_attrs[k], eop_path.joinpath(k))
                if len(sub_dict_attrs) > 0:
                    # add subdicts only when the contain some relevant keys
                    list_dat_attrs.extend(sub_dict_attrs)
            elif isinstance(dict_attrs[k], str) and self.DAT_FILE_IDENTIFIER in dict_attrs[k]:
                list_dat_attrs.append(self.parse_dat_attr(dict_attrs[k], str(eop_path.joinpath(k))))

        return list_dat_attrs

    def dict_add(self, dict: Dict[str, Any], dict_path: list[str], value: Any) -> Dict[str, Any]:
        if len(dict_path) > 1:
            k = dict_path.pop(0)
            if k not in dict:
                dict[k] = {}
            dict[k] = self.dict_add(dict[k], dict_path, value)
        elif len(dict_path) == 1:
            k = dict_path.pop(0)
            dict[k] = value
        else:
            pass

        return dict

    def __getitem__(self, _: Any) -> "EOObject":
        """
        This method is used to return an EOGroup with attrs retrieved from .dat files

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
        from eopf.product.eo_group import EOGroup

        # get list of dat attrs
        list_dat_attrs = self.extract_dat_attrs(self.kwargs["mapping"], Path("/"))

        # index dat attrs by file
        file_indexed_dat_attrs: Dict[str, Any] = {}
        for attr in list_dat_attrs:
            attr_file_path = attr["file_path"]
            if attr_file_path in file_indexed_dat_attrs.keys():
                attr.pop("file_path")
                file_indexed_dat_attrs[attr_file_path].append(attr)
            else:
                attr.pop("file_path")
                file_indexed_dat_attrs[attr_file_path] = [attr]

        attrs: Dict[str, Any] = {}

        for file_path in file_indexed_dat_attrs.keys():
            if file_path is None:
                continue
            memmap = MemMap(
                url=file_path,
                primary_header_length_bytes=self.kwargs["primary_header_length_bytes"],
                ancillary_header_length_bytes=self.kwargs["ancillary_header_length_bytes"],
                packet_length_start_position_bytes=self.kwargs["packet_length_start_position_bytes"],
                packet_length_stop_position_bytes=self.kwargs["packet_length_stop_position_bytes"],
            )
            memmap.load_buffer()
            for dat_attr in file_indexed_dat_attrs[file_path]:
                retrieved_data = memmap.parse_key(
                    offset_in_bits=dat_attr["slice"].start,
                    length_in_bits=dat_attr["slice"].stop - dat_attr["slice"].start,
                    output_type=dat_attr["dtype"],
                ).compute()[0]
                if dat_attr["formatter"] is not None:
                    retrieved_data = dat_attr["formatter"].format(retrieved_data)
                eop_path_list = dat_attr["eop_path"].split("/")[1:]
                self.dict_add(attrs, eop_path_list, retrieved_data)

            memmap.reset()
            del memmap

        eog: EOGroup = EOGroup("product_metadata", attrs=attrs)

        return eog

    def __iter__(self) -> Iterator[str]:
        """Has no functionality within this store"""
        yield from ()

    def __len__(self) -> int:
        """Has no functionality within this accessor"""
        return 0

    def __setitem__(self, key: Any, value: Any) -> None:
        """Has no functionality within this store
        The writing of the .dat attrs is carried by each individual L0Writer
        """

        pass

    def is_group(self, path: str) -> bool:
        return False

    def is_variable(self, path: str) -> bool:
        return True

    def iter(self, path: str) -> Iterator[str]:
        """Has no functionality within this store"""
        yield from ()

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        pass
        # §raise NotImplementedError()
