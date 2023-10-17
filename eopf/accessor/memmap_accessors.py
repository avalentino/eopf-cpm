import errno
import glob
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, Iterator, MutableMapping

import numpy as np

from eopf.accessor import EOAccessorFactory
from eopf.accessor.abstract import AccessorStatus, EOAccessor
from eopf.accessor.memmap_accessors_impl import FixedMemMap, MemMap, MultipleFileMemMap
from eopf.common.constants import OpeningMode
from eopf.exceptions.errors import (
    AccessorError,
    AccessorInvalidRequestError,
    MissingArgumentError,
)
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

    def open(self, mode: OpeningMode = OpeningMode.OPEN, **kwargs: Any) -> None:
        try:
            self._target_type = kwargs["target_type"]
        except KeyError as e:
            raise MissingArgumentError(f"Missing configuration parameter: {e}")

        if self._status == AccessorStatus.OPEN:
            return

        if mode == "r" and not os.path.isfile(self.url):
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), self.url)

        super().open(mode=mode)
        if mode == OpeningMode.OPEN:
            self._memmap.load_buffer()
        elif mode == OpeningMode.CREATE:
            self._memmap._tobesaved = True
        else:
            raise AccessorError(f"Unsupported mode : {mode}")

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

    def open(self, mode: OpeningMode = OpeningMode.OPEN, **kwargs: Any) -> None:
        try:
            self._target_type = kwargs["target_type"]
        except KeyError as e:
            raise MissingArgumentError(f"Missing configuration parameter: {e}")

        if self._status == AccessorStatus.OPEN:
            return
        if len(self._urls) == 0 and mode == OpeningMode.OPEN:
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), self.url)

        for url in self._urls:
            if mode == OpeningMode.OPEN and not os.path.isfile(url):
                raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), url)
        super().open(mode=mode)
        if mode == OpeningMode.OPEN:
            self._memmap.load_buffer()
        elif mode == OpeningMode.CREATE:
            self._memmap._tobesaved = True
        else:
            raise AccessorError(f"Unsupported mode : {mode}")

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

    def open(self, mode: OpeningMode = OpeningMode.OPEN, **kwargs: Any) -> None:
        try:
            self._target_type = kwargs["target_type"]
        except KeyError as e:
            raise MissingArgumentError(f"Missing configuration parameter: {e}")

        if self._status == AccessorStatus.OPEN:
            return

        if mode == OpeningMode.OPEN and not os.path.isfile(self.url):
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), self.url)

        super().open(mode=mode)
        if mode == OpeningMode.OPEN:
            self._memmap.load_buffer()
        elif mode == OpeningMode.CREATE:
            self._memmap._tobesaved = True
        else:
            raise AccessorError(f"Unsupported mode : {mode}")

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

    def __init__(self, url: str, **kwargs: Any) -> None:
        super().__init__(url)

        url = next(glob.iglob(url), url)
        self.url = url
        try:
            self._fixed_packet_length_bytes = kwargs["packet_length_bytes"]
        except KeyError as e:
            raise MissingArgumentError(f"Missing configuration parameter: {e} in {kwargs} for regex {url}")
        self._log = EOLogging().get_logger()
        self._dat_attrs: Dict[str, Any] = {}

    def open(self, mode: OpeningMode = OpeningMode.OPEN, **kwargs: Any) -> None:
        try:
            self._attrs_mapping = kwargs["mapping"]
            self._types_mapping = kwargs["types_mapping"]
        except KeyError as e:
            raise MissingArgumentError(f"Missing configuration parameter: {e}")

        # check the existence of the product when reading
        if mode == OpeningMode.OPEN and not Path(self.url).parent.is_dir():
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), self.url)
        super().open(mode=mode)

    def close(self) -> None:
        return super().close()

    def _parse_attr_dict(self, attrs_mapping: Dict[str, Any]) -> Dict[str, Any]:
        """
        This method is used to parse the attrs mapping for discovering EOP attrs
        that are coming for .dat files

        Parameters
        ----------
        attrs_mapping:
            Dict[str, Any]

        Raise
        ----------
        IOError, when the given slice can not be found in the .dat

        Return
        ----------
        None
        """
        from eopf.formatting import EOFormatterFactory

        attrs_recovered: Dict[str, Any] = {}
        # loop over each attr in the attrs_mapping
        for k in attrs_mapping:
            if isinstance(attrs_mapping[k], dict):
                # recursively parse sub dictionaries of attrs
                sub_dict_attrs = self._parse_attr_dict(attrs_mapping[k])
                if len(sub_dict_attrs) > 0:
                    # add subdicts only when the contain some relevant keys
                    attrs_recovered[k] = sub_dict_attrs
            elif isinstance(attrs_mapping[k], str) and self.DAT_FILE_IDENTIFIER in attrs_mapping[k]:
                # .dat retrieval case
                # check if any formatter is applied
                _, formatter, mapping_path = EOFormatterFactory().get_formatter(attrs_mapping[k])

                # parse the mapping path
                file_regex, key, mapping_type = mapping_path.split(self.MAPPING_PATH_DELIMITER)
                product_path = Path(self.url).parent
                file_regex_path = str(product_path.joinpath(file_regex))

                # determine the appropiate type to be used in code based on the
                # typing annotation defined in the mapping
                output_type = self._types_mapping[mapping_type]

                # search for files that match the file_regex_path in current product
                file_path = next(glob.iglob(file_regex_path), file_regex_path)

                # if at least one file exists as per the file_regex_path
                if Path(file_path).is_file():
                    from ast import literal_eval

                    # create the slice from the key
                    try:
                        slice_key = slice(*literal_eval(key))
                    except Exception as e:
                        raise IOError(f"Can not read slice {key} due to {e}")

                    # read data
                    print(file_path)
                    print(f"loading {self._fixed_packet_length_bytes}")
                    memmap = FixedMemMap(file_path, self._fixed_packet_length_bytes)
                    memmap.load_buffer()
                    print("loaded")
                    retrieved_data = memmap.parse_key(
                        offset_in_bits=slice_key.start,
                        length_in_bits=slice_key.stop - slice_key.start,
                        output_type=output_type,
                    ).compute()
                    if len(retrieved_data) != 1:
                        raise AccessorInvalidRequestError("MemMapToAttr can only get a single value in attrs !!!")
                    memmap.reset()
                    del memmap

                    if formatter is not None:
                        # apply formatters if specified
                        attrs_recovered[k] = formatter.format(retrieved_data[0])
                    else:
                        attrs_recovered[k] = retrieved_data[0]
                else:
                    # if the file does not exist do not populate with the attr
                    pass
            else:
                # do nothing as this type of data can not be processed by current accessor
                pass

        return attrs_recovered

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

        dat_attrs = self._parse_attr_dict(self._attrs_mapping)
        eog: EOGroup = EOGroup("product_metadata", attrs=dat_attrs)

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
