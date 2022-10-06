import errno
import glob
import os
from typing import TYPE_CHECKING, Any, Iterator, MutableMapping

import numpy as np

from eopf.product.store.abstract import EOProductStore, StorageStatus

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.core.eo_object import EOObject


class MemMap:
    _items: dict[str, Any] = {}

    def __new__(cls: type["MemMap"], url: str) -> "MemMap":

        if url not in cls._items:
            cls._items[url] = super().__new__(cls)
        return cls._items[url]

    def __init__(self, url: str):
        if hasattr(self, "url"):
            return
        self.url = url
        self._incr_step = 10000
        self._primary_header = 6
        self.reset()

    def reset(self) -> None:
        self._loaded: bool = False
        self._tobesaved: bool = False
        self._n_packets: int = 0
        self._buffer: Any = None
        self._packet_length: Any = None
        self._packet_offset: Any = None

    @property
    def loaded(self) -> bool:
        return self._loaded

    @property
    def need_save(self) -> bool:
        return self._tobesaved

    def loadbuffer(self) -> None:
        if self._loaded:
            return

        try:
            with open(self.url, "rb") as f:
                self._buffer = np.fromfile(f, np.dtype("B"))
        except IOError as e:
            raise IOError(f"Error While Opening {self.url}, {e}!")

        self._packet_length = np.zeros((self._incr_step), dtype="uint")
        self._packet_offset = np.zeros((self._incr_step), dtype="uint")

        k = 0
        while k < len(self._buffer):
            if self._buffer[k] != 12:
                raise ValueError(f"Buffered value {self._buffer[k]} != 12.")

            if self._n_packets == self._packet_length.shape[0]:
                self._packet_length.resize(self._n_packets + self._incr_step, refcheck=False)
                self._packet_offset.resize(self._n_packets + self._incr_step, refcheck=False)

            self._packet_offset[self._n_packets] = k
            self._packet_length[self._n_packets] = (
                int.from_bytes(self._buffer[k + 4 : k + self._primary_header], "big") + self._primary_header + 1  # noqa
            )

            k += int(self._packet_length[self._n_packets])
            self._n_packets += 1
        self._buffer = None
        self._loaded = True

    def savebuffer(self) -> None:
        try:
            with open(self.url, "wb") as f:
                self._buffer.tofile(f)
        except IOError as e:
            raise IOError(f"Error While Opening {self.url}, {e}!")

    def parsekey(self, offset_in_bits: int, length_in_bits: int, output_type: Any) -> Any:

        if output_type == "var_bytearray":
            start_byte = int(offset_in_bits // 8)
            parameter = np.zeros(
                (self._n_packets, int(np.max(self._packet_length) - start_byte)),
                dtype="uint8",
            )
            with open(self.url, "rb") as f:
                for k in range(int(self._n_packets)):
                    end_byte = int(self._packet_length[k])
                    offset = int(self._packet_offset[k]) + start_byte
                    count = end_byte - start_byte
                    f.seek(0)
                    parameter[k, 0:count] = np.fromfile(f, dtype=np.dtype("B"), count=count, offset=offset)
            return parameter

        elif output_type == "bytearray":
            start_byte = offset_in_bits // 8
            parameter = np.zeros((self._n_packets, length_in_bits // 8), dtype="uint8")
            end_byte = length_in_bits // 8 + start_byte
            offset = start_byte
            count = end_byte - start_byte

            with open(self.url, "rb") as f:
                for k in range(self._n_packets):
                    parameter[
                        k,
                    ] = np.fromfile(f, dtype=np.dtype("B"), count=count, offset=offset)
                    offset = int(self._packet_length[k]) - count
            return parameter

        else:
            output_packets = self._n_packets
            if output_type[:2] == "s_":
                output_packets = 1
                output_type = output_type[2:]
            parameter = np.zeros(output_packets, dtype=output_type)
            start_byte = offset_in_bits // 8
            end_byte = (offset_in_bits + length_in_bits - 1) // 8 + 1
            shift = end_byte * 8 - (offset_in_bits + length_in_bits)
            mask = np.sum(2 ** np.arange(length_in_bits))
            offset = start_byte
            count = end_byte - start_byte

            with open(self.url, "rb") as f:
                for k in range(output_packets):
                    data = np.fromfile(f, dtype=np.dtype("B"), count=count, offset=offset)
                    parameter[k] = (int.from_bytes(data, "big") >> shift) & mask
                    offset = int(self._packet_length[k]) - count

            return parameter

    def writekey(self, offset_in_bits: int, length_in_bits: int, parameter: Any, output_type: Any) -> None:

        if output_type == "var_bytearray":
            start_byte = int(offset_in_bits // 8)
            for k in range(int(self._n_packets)):
                end_byte = int(self._packet_length[k])
                offset = int(self._packet_offset[k]) + start_byte
                count = end_byte - start_byte
                self._buffer[offset : offset + count] = parameter[k, 0:count]  # noqa
            return

        elif output_type == "bytearray":
            start_byte = offset_in_bits // 8
            end_byte = length_in_bits // 8 + start_byte
            count = end_byte - start_byte
            for k in range(self._n_packets):
                offset = int(self._packet_offset[k]) + start_byte
                self._buffer[offset : offset + count] = parameter[k, 0:count]  # noqa
            return

        else:
            output_packets = self._n_packets
            if output_type[:2] == "s_":
                output_packets = 1
                output_type = output_type[2:]
            start_byte = offset_in_bits // 8
            end_byte = (offset_in_bits + length_in_bits - 1) // 8 + 1
            shift = end_byte * 8 - (offset_in_bits + length_in_bits)
            count = end_byte - start_byte

            if output_packets == 1:
                param = np.frombuffer(int(parameter[0] << shift).to_bytes(count, "big"), "uint8", count, 0)
                for k in range(self._n_packets):
                    offset = int(self._packet_offset[k]) + start_byte
                    self._buffer[offset : offset + count] |= param  # noqa
            else:
                for k in range(self._n_packets):
                    offset = int(self._packet_offset[k]) + start_byte
                    self._buffer[offset : offset + count] |= np.frombuffer(  # noqa
                        int(parameter[k] << shift).to_bytes(count, "big"),
                        "uint8",
                        count,
                        0,
                    )

            return parameter


class FixedMemMap:
    _items: dict[str, Any] = {}

    def __new__(cls: type["FixedMemMap"], url: str) -> "FixedMemMap":

        if url not in cls._items:
            cls._items[url] = super().__new__(cls)
        return cls._items[url]

    def __init__(self, url: str):
        if hasattr(self, "url"):
            return
        self.url = url
        self.reset()

    @property
    def loaded(self) -> bool:
        return self._loaded

    @property
    def need_save(self) -> bool:
        return self._tobesaved

    def reset(self) -> None:
        self._loaded: bool = False
        self._tobesaved: bool = False
        self._n_packets: int = 0
        self._size: Any = None
        self._buffer: Any = None

    def loadbuffer(self) -> None:
        if self._loaded:
            return
        try:
            with open(self.url, "rb") as f:
                self._size = np.fromfile(f, np.dtype("B")).size
        except IOError:
            raise IOError(f"Error While Opening {self.url}")
        self._loaded = True

    def savebuffer(self) -> None:
        try:
            with open(self.url, "wb") as f:
                self._buffer.tofile(f)
        except IOError as e:
            raise IOError(f"Error While Opening {self.url}, {e}!")

    def parsekey(self, offset_in_bits: int, length_in_bits: int, packet_len: int, output_type: Any) -> Any:
        n_packets = self._size // packet_len
        if output_type == "bytearray":
            start_byte = offset_in_bits // 8
            parameter = np.zeros((n_packets, length_in_bits // 8), dtype="uint8")
            end_byte = length_in_bits // 8 + start_byte
            offset = start_byte
            count = end_byte - start_byte

            with open(self.url, "rb") as f:
                for k in range(n_packets):
                    parameter[
                        k,
                    ] = np.fromfile(f, dtype=np.dtype("B"), count=count, offset=offset)
                    offset = packet_len - count

            return parameter

        else:
            output_packets = n_packets
            if output_type[:2] == "s_":
                output_packets = 1
                output_type = output_type[2:]
            parameter = np.zeros(output_packets, dtype=output_type)
            start_byte = offset_in_bits // 8
            end_byte = (offset_in_bits + length_in_bits - 1) // 8 + 1
            shift = end_byte * 8 - (offset_in_bits + length_in_bits)
            mask = np.sum(2 ** np.arange(length_in_bits))
            offset = start_byte
            count = end_byte - start_byte

            with open(self.url, "rb") as f:
                for k in range(output_packets):
                    data = np.fromfile(f, dtype=np.dtype("B"), count=count, offset=offset)
                    parameter[k] = (int.from_bytes(data, "big") >> shift) & mask
                    offset = packet_len - count

            return parameter

    def writekey(
        self,
        offset_in_bits: int,
        length_in_bits: int,
        packet_len: int,
        parameter: Any,
        output_type: Any,
    ) -> None:
        if output_type == "bytearray":
            start_byte = offset_in_bits // 8
            end_byte = length_in_bits // 8 + start_byte
            count = end_byte - start_byte
            for k in range(self._n_packets):
                offset = packet_len * k + start_byte
                self._buffer[offset : offset + count] = parameter[k, 0:count]  # noqa
            return

        else:
            output_packets = self._n_packets
            if output_type[:2] == "s_":
                output_packets = 1
                output_type = output_type[2:]
            start_byte = offset_in_bits // 8
            end_byte = (offset_in_bits + length_in_bits - 1) // 8 + 1
            shift = end_byte * 8 - (offset_in_bits + length_in_bits)
            count = end_byte - start_byte

            if output_packets == 1:
                param = np.frombuffer(int(parameter[0] << shift).to_bytes(count, "big"), "uint8", count, 0)
                for k in range(self._n_packets):
                    offset = packet_len * k + start_byte
                    self._buffer[offset : offset + count] |= param  # noqa
            else:
                for k in range(self._n_packets):
                    offset = packet_len * k + start_byte
                    self._buffer[offset : offset + count] |= np.frombuffer(  # noqa
                        int(parameter[k] << shift).to_bytes(count, "big"),
                        "uint8",
                        count,
                        0,
                    )
            return


class MemMapAccessor(EOProductStore):
    def __init__(self, url: str, **kwargs: Any) -> None:
        url = next(glob.iglob(url), url)

        self._memmap: Any = MemMap(url)
        self.url = url
        self._target_type = None
        super().__init__(url)

    def open(self, mode: str = "r", **kwargs: Any) -> None:

        try:
            self._target_type = kwargs["target_type"]
        except KeyError as e:
            raise TypeError(f"Missing configuration parameter: {e}")

        if self._status == StorageStatus.OPEN:
            return

        if self.url == "":
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), self.url)

        super().open(mode=mode)
        if mode == "r":
            self._memmap.loadbuffer()
        elif mode == "w":
            self._memmap._tobesaved = True

    def close(self) -> None:
        if self._memmap._tobesaved is True:
            self._memmap.savebuffer()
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
        from eopf.product.core import EOVariable

        offset_in_bits = key.start
        length_in_bits = key.step

        ndarray = self._memmap.parsekey(offset_in_bits, length_in_bits, self._target_type)
        if len(ndarray.shape) == 0:
            raise KeyError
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

        if self._memmap._buffer is None:
            self._memmap._packet_length = self._reconversion_attrs + self._memmap._primary_header + 1
            self._memmap._n_packets = self._reconversion_attrs.size
            self._memmap._size = np.sum(self._memmap._packet_length)
            self._memmap._packet_offset = np.insert(np.cumsum(self._memmap._packet_length[0:-1]), 0, 0, axis=0)
            self._memmap._buffer = np.zeros(self._memmap._size, dtype="uint8")

        self._memmap.writekey(offset_in_bits, length_in_bits, np.asarray(value), self._target_type)

    def is_group(self, path: str) -> bool:
        return False

    def is_variable(self, path: str) -> bool:
        return True

    def iter(self, path: str) -> Iterator[str]:
        """Has no functionality within this store"""
        yield from ()

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        raise NotImplementedError()


class FixedMemMapAccessor(EOProductStore):
    def __init__(self, url: str, **kwargs: Any) -> None:

        if hasattr(self, "url"):
            return
        url = next(glob.iglob(url), url)

        self._memmap: Any = FixedMemMap(url)
        self.url = url
        self._target_type = None
        super().__init__(url)

    def open(self, mode: str = "r", **kwargs: Any) -> None:

        try:
            self._target_type = kwargs["target_type"]
        except KeyError as e:
            raise TypeError(f"Missing configuration parameter: {e}")

        if self._status == StorageStatus.OPEN:
            return

        if self.url == "":
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), self.url)

        super().open(mode=mode)
        if mode == "r":
            self._memmap.loadbuffer()
        elif mode == "w":
            self._memmap._tobesaved = True

    def close(self) -> None:
        if self._memmap._tobesaved is True:
            self._memmap.savebuffer()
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
        from eopf.product.core import EOVariable

        offset_in_bits = key.start
        length_in_bits = key.stop - offset_in_bits
        packet_length = key.step

        ndarray = self._memmap.parsekey(offset_in_bits, length_in_bits, packet_length, self._target_type)
        if len(ndarray.shape) == 0:
            raise KeyError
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
        packet_length = key.step

        if self._memmap._buffer is None:
            self._memmap._packet_length = key.step
            self._memmap._n_packets = self._reconversion_attrs.size
            self._memmap._size = self._memmap._n_packets * self._memmap._packet_length
            self._memmap._buffer = np.zeros(self._memmap._size, dtype="byte")

        self._memmap.writekey(offset_in_bits, length_in_bits, packet_length, np.asarray(value), self._target_type)

    def is_group(self, path: str) -> bool:
        return False

    def is_variable(self, path: str) -> bool:
        return True

    def iter(self, path: str) -> Iterator[str]:
        """Has no functionality within this store"""
        yield from ()

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = {}) -> None:
        raise NotImplementedError()
