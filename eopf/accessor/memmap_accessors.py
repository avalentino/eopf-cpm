import copy
import ctypes
import errno
import glob
import os
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, Iterator, MutableMapping

import numpy as np
from jinja2 import Environment, FileSystemLoader
from numpy import dtype

from eopf.accessor import EOAccessorFactory
from eopf.accessor.abstract import AccessorStatus, EOAccessor
from eopf.logging.log import EOLogging
from eopf.product import EOProduct, EOVariable
from eopf.config.conf import register_requested_parameter, EOPFConfiguration

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.eo_object import EOObject

PACKET_CACHE_SIZE_PARAM_NAME: str = "accessors_memmap_packet_cache_size"
PACKET_CACHE_SIZE_DEFAULT: int = 5000

register_requested_parameter(PACKET_CACHE_SIZE_PARAM_NAME, PACKET_CACHE_SIZE_DEFAULT, True)


class MemMap:
    _items: dict[str, Any] = {}

    def __new__(cls: type["MemMap"], url: str) -> "MemMap":
        if url not in cls._items:
            cls._items[url] = super().__new__(cls)
        return cls._items[url]

    def __init__(self, url: str):
        self._builtin_open = open
        self._loaded: bool = False
        self._tobesaved: bool = False
        self._n_packets: int = 0
        self._buffer: Any = None
        self._packet_length: Any = None
        self._packet_offset: Any = None
        if hasattr(self, "url"):
            return
        self.url = url
        self._incr_step = 10000
        self._primary_header = 6
        self.reset()

    def reset(self) -> None:
        self._loaded = False
        self._tobesaved = False
        self._n_packets = 0
        self._buffer = None
        self._packet_length = None
        self._packet_offset = None

    @property
    def loaded(self) -> bool:
        return self._loaded

    @property
    def need_save(self) -> bool:
        return self._tobesaved

    def buildbuffer(self, packet_len: Any) -> None:
        if self._buffer is None:
            self._packet_length = packet_len + self._primary_header + 1
            self._n_packets = packet_len.size
            self._size = np.sum(self._packet_length)
            self._packet_offset = np.insert(np.cumsum(self._packet_length[0:-1]), 0, 0, axis=0)
            self._buffer = np.zeros(self._size, dtype="uint8")

    def loadbuffer(self) -> None:
        if self._loaded:
            return

        buffer_len: int = Path(self.url).stat().st_size
        self._packet_length = np.zeros((self._incr_step), dtype="uint")
        self._packet_offset = np.zeros((self._incr_step), dtype="uint")

        k = 0
        try:
            with open(self.url, "rb") as f:
                while k < buffer_len:
                    if self._n_packets == self._packet_length.shape[0]:
                        self._packet_length.resize(self._n_packets + self._incr_step, refcheck=False)
                        self._packet_offset.resize(self._n_packets + self._incr_step, refcheck=False)

                    self._packet_offset[self._n_packets] = k
                    f.seek(0)
                    new_packet_length = (
                        int.from_bytes(
                            np.fromfile(f, np.dtype("B"), count=self._primary_header - 4, offset=k + 4),
                            byteorder="big",
                        )
                        + self._primary_header
                        + 1
                    )  # noqa
                    self._packet_length[self._n_packets] = new_packet_length

                    k += int(self._packet_length[self._n_packets])
                    self._n_packets += 1
        except IOError as e:
            raise IOError(f"Error While Opening {self.url}, {e}!")
        self._buffer = None
        self._loaded = True

    def load_packets(self, offset: int, count: int, type_out: dtype = np.dtype("B")) -> Any:
        """
        load those packets
        """
        offset_in_file = self._packet_offset[offset]
        length_to_load = int(np.sum(self._packet_length[offset : (offset + count)]))
        with open(self.url, "rb") as f:
            return np.fromfile(f, dtype=type_out, count=length_to_load, offset=offset_in_file)

    def savebuffer(self) -> None:
        try:
            with self._builtin_open(self.url, "wb") as f:
                self._buffer.tofile(f)
        except IOError as e:
            raise IOError(f"Error While Opening {self.url}, {e}!")

    def parsekey(self, offset_in_bits: int, length_in_bits: int, output_type: Any) -> Any:
        nb_packet_cache: int = EOPFConfiguration().__getattr__(PACKET_CACHE_SIZE_PARAM_NAME)
        print(f"parse : {offset_in_bits} {length_in_bits} {output_type}")
        if output_type == "var_bytearray":
            start_byte = int(offset_in_bits // 8)
            parameter = np.zeros(
                (self._n_packets, int(np.max(self._packet_length) - start_byte)),
                dtype="uint8",
            )
            with open(self.url, "rb") as f:
                k = 0
                output_packets = int(self._n_packets)
                while k < output_packets:
                    nb_packet_loaded = min(nb_packet_cache, int(self._n_packets) - k)
                    buffer = self.load_packets(k, nb_packet_loaded, type_out=np.dtype("uint8"))
                    offset_buffer = start_byte
                    for p in range(nb_packet_loaded):
                        end_byte = int(self._packet_length[k + p])
                        count = end_byte - start_byte
                        parameter[k + p, 0:count] = copy.deepcopy(buffer[offset_buffer : (offset_buffer + count)])
                        offset_buffer += int(self._packet_length[k + p])
                    k += nb_packet_loaded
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
            offset_buffer = start_byte
            count = end_byte - start_byte

            with open(self.url, "rb") as f:
                k = 0
                while k < output_packets:
                    nb_packet_loaded = min(nb_packet_cache, output_packets - k)
                    buffer = self.load_packets(k, nb_packet_loaded)
                    offset_buffer = start_byte
                    print(f"Packet loaded : {nb_packet_loaded} / {k} / {output_packets}")
                    for p in range(nb_packet_loaded):
                        # data = np.fromfile(f, dtype=np.dtype("B"), count=count, offset=offset)
                        new_data = buffer[offset_buffer : offset_buffer + count]
                        # print(f"data: {data} , new_data : {new_data}")
                        parameter[k + p] = (int.from_bytes(new_data, "big") >> shift) & mask
                        offset = int(self._packet_length[k + p]) - count
                        offset_buffer += int(self._packet_length[k + p])
                    k += nb_packet_loaded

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


class S2MemMap:
    _items: dict[str, Any] = {}

    def __init__(self, urls: list[str]):
        self._builtin_open = open
        # Init logger
        self._log = EOLogging().get_logger(name="eopf.accessor.memmap_accessor")
        self._loaded: bool = False
        self._tobesaved: bool = False
        self._n_packets: int = 0
        self._n_packets_per_file: dict[str, int] = {}
        self._buffer: Any = None
        self._packet_length_per_file: Any = None
        self._packet_offset_per_file: Any = None
        if hasattr(self, "urls"):
            return
        self.urls = urls
        self._incr_step = 10000
        self._ancillary_header = 20
        self._primary_header = 6
        self.reset()

    def reset(self) -> None:
        self._loaded = False
        self._tobesaved = False
        self._n_packets = 0
        self._n_packets_per_file = {}
        self._buffer = None
        self._packet_length_per_file = {}
        self._packet_offset_per_file = {}

    @property
    def loaded(self) -> bool:
        return self._loaded

    @property
    def need_save(self) -> bool:
        return self._tobesaved

    def buildbuffer(self, packet_len: Any) -> None:
        if self._buffer is None:
            self._packet_length = packet_len + self._primary_header + self._ancillary_header + 1
            self._n_packets = packet_len.size
            self._size = np.sum(self._packet_length)
            # FIXME : how to handle back conversion with multiple files
            self._packet_offset = np.insert(np.cumsum(self._packet_length[0:-1]), 0, 0, axis=0)
            self._buffer = np.zeros(self._size, dtype="uint8")

    def loadbuffer(self) -> None:
        if self._loaded:
            return

        for url in self.urls:
            try:
                with self._builtin_open(url, "rb") as f:
                    self._buffer = np.fromfile(f, np.dtype("B"))
            except IOError as e:
                raise IOError(f"Error While Opening {url}, {e}!")

            self._n_packets_per_file[url] = 0
            self._packet_length_per_file[url] = np.zeros(self._incr_step, dtype="uint")
            self._packet_offset_per_file[url] = np.zeros(self._incr_step, dtype="uint")

            k = 0
            while k < len(self._buffer):
                if self._n_packets_per_file[url] == self._packet_length_per_file[url].shape[0]:
                    self._packet_length_per_file[url].resize(
                        self._n_packets_per_file[url] + self._incr_step,
                        refcheck=False,
                    )
                    self._packet_offset_per_file[url].resize(
                        self._n_packets_per_file[url] + self._incr_step,
                        refcheck=False,
                    )
                self._packet_offset_per_file[url][self._n_packets_per_file[url]] = k
                self._packet_length_per_file[url][self._n_packets_per_file[url]] = (
                    int.from_bytes(self._buffer[k + 10 : k + 12], "big")  # noqa
                    + +self._ancillary_header
                    + self._primary_header
                    + 1  # noqa
                )
                k += int(self._packet_length_per_file[url][self._n_packets_per_file[url]])
                self._n_packets_per_file[url] += 1
                self._n_packets += 1
        # End for each url
        # Clear buffer
        self._buffer = None
        # Mark as loaded
        self._loaded = True

    def savebuffer(self) -> None:
        try:
            # FIXME : how to handle back conversion with multiple files
            with self._builtin_open(self.urls[0], "wb") as f:
                self._buffer.tofile(f)
        except IOError as e:
            raise IOError(f"Error While Opening {self.urls[0]}, {e}!")

    def parsekey(self, offset_in_bits: int, length_in_bits: int, output_type: Any) -> Any:
        if output_type == "var_bytearray":
            start_byte = int(offset_in_bits // 8)
            # compute max packet size for output size
            max_packet_length = 0
            for pl in self._packet_length_per_file:
                if np.max(self._packet_length_per_file[pl]) > max_packet_length:
                    max_packet_length = np.max(self._packet_length_per_file[pl])
            parameter = np.zeros(
                (self._n_packets, int(max_packet_length - start_byte)),
                dtype="uint8",
            )
            k_global: int = 0
            for url in self.urls:
                with open(url, "rb") as f:
                    for k in range(int(self._n_packets_per_file[url])):
                        end_byte = int(self._packet_length_per_file[url][k])
                        offset = int(self._packet_offset_per_file[url][k]) + start_byte
                        count = end_byte - start_byte
                        f.seek(0)
                        parameter[k + k_global, 0:count] = np.fromfile(
                            f,
                            dtype=np.dtype("B"),
                            count=count,
                            offset=offset,
                        )
                    k_global += int(self._n_packets_per_file[url])
            return parameter

        elif output_type == "bytearray":
            start_byte = offset_in_bits // 8
            parameter = np.zeros((self._n_packets, length_in_bits // 8), dtype="uint8")
            end_byte = length_in_bits // 8 + start_byte
            count = end_byte - start_byte

            k_global = 0
            for url in self.urls:
                offset = start_byte
                with open(url, "rb") as f:
                    for k in range(self._n_packets_per_file[url]):
                        parameter[
                            k + k_global,
                        ] = np.fromfile(f, dtype=np.dtype("B"), count=count, offset=offset)
                        offset = int(self._packet_length_per_file[url][k]) - count
                    k_global += self._n_packets_per_file[url]
            return parameter

        else:
            # Special case when we want a single value
            if output_type[:2] == "s_":
                output_type = output_type[2:]
                parameter = np.zeros(1, dtype=output_type)
                start_byte = offset_in_bits // 8
                end_byte = (offset_in_bits + length_in_bits - 1) // 8 + 1
                shift = end_byte * 8 - (offset_in_bits + length_in_bits)
                mask = np.sum(2 ** np.arange(length_in_bits))
                offset = start_byte
                count = end_byte - start_byte

                with open(self.urls[0], "rb") as f:
                    data = np.fromfile(f, dtype=np.dtype("B"), count=count, offset=offset)
                    parameter[0] = (int.from_bytes(data, "big") >> shift) & mask
                return parameter
            # General case
            output_packets = self._n_packets
            parameter = np.zeros(output_packets, dtype=output_type)
            start_byte = offset_in_bits // 8
            end_byte = (offset_in_bits + length_in_bits - 1) // 8 + 1
            shift = end_byte * 8 - (offset_in_bits + length_in_bits)
            mask = np.sum(2 ** np.arange(length_in_bits))
            count = end_byte - start_byte

            k_global = 0
            for url in self.urls:
                offset = start_byte
                with open(url, "rb") as f:
                    for k in range(self._n_packets_per_file[url]):
                        data = np.fromfile(f, dtype=np.dtype("B"), count=count, offset=offset)
                        parameter[k + k_global] = (int.from_bytes(data, "big") >> shift) & mask
                        offset = int(self._packet_length_per_file[url][k]) - count
                    k_global += self._n_packets_per_file[url]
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
        self._packet_length: int = 0
        if hasattr(self, "url"):
            return
        self._loaded: bool = False
        self._tobesaved: bool = False
        self._n_packets: int = 0
        self._size: Any = None
        self._buffer: Any = None
        self._builtin_open = open
        self.url = url
        self.reset()

    @property
    def loaded(self) -> bool:
        return self._loaded

    @property
    def need_save(self) -> bool:
        return self._tobesaved

    def reset(self) -> None:
        self._loaded = False
        self._tobesaved = False
        self._n_packets = 0
        self._size = None
        self._buffer = None

    def buildbuffer(self, packet_len: int, packet_number: int) -> None:
        if self._buffer is None:
            self._packet_length = packet_len
            self._n_packets = packet_number
            self._size = self._packet_length * self._n_packets
            self._buffer = np.zeros(self._size, dtype="uint8")

    def loadbuffer(self) -> None:
        if self._loaded:
            return
        try:
            self._size = Path(self.url).stat().st_size
        except IOError:
            raise IOError(f"Error While Opening {self.url}")
        self._loaded = True

    def load_packets(self, packet_len: int, offset: int, count: int) -> Any:
        """
        load those packets
        """
        offset_in_file = packet_len * offset
        length_to_load = packet_len * count
        with open(self.url, "rb") as f:
            return np.fromfile(f, dtype=np.dtype("B"), count=length_to_load, offset=offset_in_file)

    def savebuffer(self) -> None:
        try:
            with self._builtin_open(self.url, "wb") as f:
                self._buffer.tofile(f)
        except IOError as e:
            raise IOError(f"Error While Opening {self.url}, {e}!")

    def parsekey(
        self,
        offset_in_bits: int,
        length_in_bits: int,
        packet_len: int,
        output_type: Any,
    ) -> Any:
        print(f"parse fixed : {packet_len} {offset_in_bits} {length_in_bits} {output_type}")
        nb_packet_cache: int = EOPFConfiguration().__getattr__(PACKET_CACHE_SIZE_PARAM_NAME)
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
            is_scalar: bool = False
            if output_type[:2] == "s_":
                output_packets = 1
                output_type = output_type[2:]
                print("scalar !!!!")
                is_scalar = True
            parameter = np.zeros(output_packets, dtype=output_type)
            start_byte = offset_in_bits // 8
            end_byte = (offset_in_bits + length_in_bits - 1) // 8 + 1
            shift = end_byte * 8 - (offset_in_bits + length_in_bits)
            mask = np.sum(2 ** np.arange(length_in_bits))
            offset = start_byte
            count = end_byte - start_byte

            with open(self.url, "rb") as f:
                k = 0
                while k < output_packets:
                    nb_packet_loaded = min(nb_packet_cache, output_packets - k)
                    buffer = self.load_packets(packet_len, k, nb_packet_loaded)
                    offset_buffer = start_byte
                    print(f"Packet loaded : {nb_packet_loaded} / {k} / {output_packets}")
                    for p in range(nb_packet_loaded):
                        if is_scalar:
                            new_data = np.fromfile(f, dtype=np.dtype("B"), count=count, offset=offset)
                        else:
                            new_data = buffer[offset_buffer : offset_buffer + count]
                        parameter[k + p] = (int.from_bytes(new_data, "big") >> shift) & mask
                        if is_scalar:
                            print(f"scalar : {parameter[k + p]}")
                        offset = packet_len - count
                        offset_buffer += packet_len
                    k += nb_packet_loaded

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
                if output_type == "float":
                    param = np.frombuffer(
                        int(np.frombuffer(ctypes.c_float(parameter[0]), "uint32") << shift).to_bytes(  # type: ignore
                            count,
                            "big",
                        ),
                        "uint8",
                        count,
                        0,
                    )
                elif output_type == "double":
                    param = np.frombuffer(
                        int(np.frombuffer(ctypes.c_double(parameter[0]), "uint64") << shift).to_bytes(count, "big"),  # type: ignore # noqa
                        "uint8",
                        count,
                        0,
                    )
                elif output_type == "uint64":
                    param = np.frombuffer(
                        int(np.frombuffer(ctypes.c_uint64(parameter[0]), "uint64") << shift).to_bytes(count, "big"),  # type: ignore # noqa
                        "uint8",
                        count,
                        0,
                    )
                else:
                    param = np.frombuffer(
                        int(parameter[0] << shift).to_bytes(count, "big"),
                        "uint8",
                        count,
                        0,
                    )

                for k in range(self._n_packets):
                    offset = packet_len * k + start_byte
                    self._buffer[offset : offset + count] |= param  # noqa
            else:
                for k in range(self._n_packets):
                    offset = packet_len * k + start_byte
                    if output_type == "float":
                        self._buffer[offset : offset + count] |= np.frombuffer(  # noqa
                            int(np.frombuffer(ctypes.c_float(parameter[k]), "uint32") << shift).to_bytes(count, "big"),  # type: ignore # noqa
                            "uint8",
                            count,
                            0,
                        )
                    elif output_type == "double":
                        self._buffer[offset : offset + count] |= np.frombuffer(  # noqa
                            int(np.frombuffer(ctypes.c_double(parameter[k]), "uint64") << shift).to_bytes(count, "big"),  # type: ignore # noqa
                            "uint8",
                            count,
                            0,
                        )
                    elif output_type == "uint64":
                        self._buffer[offset : offset + count] |= np.frombuffer(  # noqa
                            int(np.frombuffer(ctypes.c_uint64(parameter[k]), "uint64") << shift).to_bytes(count, "big"),  # type: ignore # noqa
                            "uint8",
                            count,
                            0,
                        )
                    else:
                        self._buffer[offset : offset + count] |= np.frombuffer(  # noqa
                            int(parameter[k] << shift).to_bytes(count, "big"),
                            "uint8",
                            count,
                            0,
                        )

            return


@EOAccessorFactory.register_accessor("L0packetlist")
class MemMapAccessor(EOAccessor):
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

        if self._status == AccessorStatus.OPEN:
            return

        if mode == "r" and not os.path.isfile(self.url):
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


@EOAccessorFactory.register_accessor("S2L0packetlist")
class S2MemMapAccessor(EOAccessor):
    def __init__(self, url: str, **kwargs: Any) -> None:
        urls = sorted(glob.glob(url))

        self._memmap: Any = S2MemMap(urls)
        self.urls = urls
        self._target_type = None
        super().__init__(urls[0])

    def open(self, mode: str = "r", **kwargs: Any) -> None:
        try:
            self._target_type = kwargs["target_type"]
        except KeyError as e:
            raise TypeError(f"Missing configuration parameter: {e}")

        if self._status == AccessorStatus.OPEN:
            return

        if mode == "r" and not os.path.isfile(self.url):
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), self.url)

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
            self._memmap._packet_length = (
                self._reconversion_attrs + self._memmap._primary_header + self._memmap._ancillary_header + 1
            )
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


@EOAccessorFactory.register_accessor("L0annotationlist")
class FixedMemMapAccessor(EOAccessor):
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

        if self._status == AccessorStatus.OPEN:
            return

        if mode == "r" and not os.path.isfile(self.url):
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

        self._memmap.writekey(
            offset_in_bits,
            length_in_bits,
            packet_length,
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


class L0Writers:
    @staticmethod
    def S3L0Writer(source: EOProduct, url: str) -> None:
        filename = Path(url)
        filename.mkdir(parents=True, exist_ok=True)

        ispdat = MemMap(url + "/ISPData.dat")
        ispdat.buildbuffer(np.asarray(source["conditions/hh/packet_data_length_hh"].data))

        ispdat.writekey(0, 3, np.asarray(source["/conditions/packet_version"].data), "s_uint8")
        ispdat.writekey(3, 1, np.asarray(source["/conditions/packet_type"].data), "s_bool")
        ispdat.writekey(4, 1, np.asarray(source["/conditions/datafield_header_flag"].data), "s_bool")
        ispdat.writekey(5, 7, np.asarray(source["/conditions/PID"].data), "uint8")
        ispdat.writekey(12, 4, np.asarray(source["/conditions/pcat"].data), "uint8")
        ispdat.writekey(16, 2, np.asarray(source["/conditions/grouping_flags"].data), "s_uint8")
        ispdat.writekey(
            18,
            14,
            np.asarray(source["/conditions/packet_sequence_count"].data),
            "uint16",
        )
        ispdat.writekey(32, 16, np.asarray(source["/conditions/hh/packet_data_length_hh"].data), "uint8")
        ispdat.writekey(49, 3, np.asarray(source["/conditions/pus_version"].data), "s_uint8")
        ispdat.writekey(56, 8, np.asarray(source["/conditions/service_packet_type"].data), "uint8")
        ispdat.writekey(
            64,
            8,
            np.asarray(source["/conditions/service_packet_subtype"].data),
            "uint8",
        )
        ispdat.writekey(72, 8, np.asarray(source["/conditions/destination_id"].data), "uint8")
        ispdat.writekey(80, 32, np.asarray(source["/coordinates/coarse_time"].data), "uint32")
        ispdat.writekey(112, 24, np.asarray(source["/coordinates/fine_time"].data), "uint32")
        ispdat.writekey(136, 1, np.asarray(source["/conditions/time_status"].data), "bool")
        ispdat.writekey(144, -1, np.asarray(source["/measurements/user_data"].data), "var_bytearray")

        ispdat.savebuffer()
        ispdat.reset()

        ispann = FixedMemMap(url + "/ISPAnnotation.dat")
        ispann.buildbuffer(30, np.asarray(source["conditions/hh/packet_data_length_hh"].data).size)

        ispann.writekey(0, 144, 30, np.asarray(source["/conditions/fep"].data), "bytearray")
        ispann.writekey(144, 32, 30, np.asarray(source["/coordinates/gps_time/days"].data), "uint32")
        ispann.writekey(
            176,
            32,
            30,
            np.asarray(source["/coordinates/gps_time/seconds"].data),
            "uint32",
        )
        ispann.writekey(
            208,
            32,
            30,
            np.asarray(source["/coordinates/gps_time/microseconds"].data),
            "uint32",
        )

        ispann.savebuffer()
        ispann.reset()

        cur_file_path = Path(__file__).absolute()
        templates_folder_path = cur_file_path.parent.joinpath("templates")
        env = Environment(loader=FileSystemLoader(templates_folder_path), autoescape=True)
        templateS3L0 = env.get_template("S3_L0_manifest.xml")
        output = templateS3L0.render(source.product.attributes)

        with open(url + "/xfdumanifest.xml", "w") as f:
            f.write(output)

    @staticmethod
    def S2L0Writer(source: EOProduct, url: str) -> None:
        import re

        bandNames = [
            "01",
            "02",
            "03",
            "04",
            "05",
            "06",
            "07",
            "08",
            "8A",
            "09",
            "10",
            "11",
            "12",
        ]

        if "granule" in source.attrs:
            granule_name = source.attrs["granule"]
            file_name_pattern = re.sub(r"_N[0-9][0-9]\.[0-9][0-9]", "_B{idx}", granule_name)
        else:
            granule_name = "unknown_granule"
            file_name_pattern = "ISP_B{idx}"

        out_dir = Path(url)
        out_dir = out_dir.joinpath("GRANULE", granule_name, "IMG_DATA")
        out_dir.mkdir(parents=True, exist_ok=True)

        for name in bandNames:
            file_name = file_name_pattern.replace("{idx}", name) + ".bin"
            ispdat = S2MemMap([str(out_dir.joinpath(file_name))])
            ispdat.buildbuffer(np.asarray(source["/conditions/band" + name + "/dfep/packet_length"].data))

            ispdat.writekey(
                0,
                1,
                np.asarray(source["/conditions/band" + name + "/dpc/packet_to_be_ignored"].data),
                "bool",
            )
            ispdat.writekey(
                1,
                1,
                np.asarray(source["/conditions/band" + name + "/dpc/packet_completeness"].data),
                "bool",
            )
            ispdat.writekey(
                2,
                1,
                np.asarray(source["/conditions/band" + name + "/dpc/packet_validity"].data),
                "bool",
            )
            ispdat.writekey(
                16,
                16,
                np.asarray(source["/coordinates/band" + name + "/dfep/downlink_time/days"].data),
                "uint16",
            )
            ispdat.writekey(
                32,
                32,
                np.asarray(source["/coordinates/band" + name + "/dfep/downlink_time/millisecs"].data),
                "uint32",
            )
            ispdat.writekey(
                64,
                16,
                np.asarray(source["/coordinates/band" + name + "/dfep/downlink_time/microsecs"].data),
                "uint16",
            )
            ispdat.writekey(
                80,
                16,
                np.asarray(source["/conditions/band" + name + "/dfep/packet_length"].data),
                "uint16",
            )
            ispdat.writekey(
                96,
                16,
                np.asarray(source["/conditions/band" + name + "/dfep/VCDU_number"].data),
                "uint16",
            )
            ispdat.writekey(
                112,
                16,
                np.asarray(source["/conditions/band" + name + "/dfep/VCDU_missing"].data),
                "uint16",
            )
            ispdat.writekey(
                135,
                1,
                np.asarray(source["/conditions/band" + name + "/dfep/crc_error_flag"].data),
                "bool",
            )
            ispdat.writekey(
                136,
                1,
                np.asarray(source["/conditions/band" + name + "/dfep/vcid_flag"].data),
                "bool",
            )
            ispdat.writekey(
                138,
                6,
                np.asarray(source["/conditions/band" + name + "/dfep/vcid"].data),
                "uint8",
            )
            ispdat.writekey(
                144,
                2,
                np.asarray(source["/conditions/band" + name + "/dfep/channel"].data),
                "uint8",
            )
            ispdat.writekey(160, 3, np.asarray(source["/conditions/packet_version_number"].data), "s_uint8")
            ispdat.writekey(163, 1, np.asarray(source["/conditions/packet_type"].data), "s_bool")
            ispdat.writekey(
                164,
                1,
                np.asarray(source["/conditions/secondary_header_flag"].data),
                "s_bool",
            )
            ispdat.writekey(
                167,
                1,
                np.asarray(source["/conditions/band" + name + "/vmc_board"].data),
                "bool",
            )
            ispdat.writekey(
                169,
                2,
                np.asarray(source["/conditions/band" + name + "/wicom_number"].data),
                "uint8",
            )
            ispdat.writekey(
                171,
                1,
                np.asarray(source["/conditions/band" + name + "/detector"].data),
                "bool",
            )
            ispdat.writekey(
                172,
                4,
                np.asarray(source["/conditions/band" + name + "/band"].data),
                "uint8",
            )
            ispdat.writekey(176, 2, np.asarray(source["/conditions/sequence_flag"].data), "s_uint8")
            ispdat.writekey(
                178,
                14,
                np.asarray(source["/conditions/band" + name + "/packet_sequence_count"].data),
                "uint16",
            )
            ispdat.writekey(
                192,
                16,
                np.asarray(source["/conditions/band" + name + "/packet_length"].data),
                "uint16",
            )
            ispdat.writekey(
                208,
                80,
                np.asarray(source["/conditions/band" + name + "/system"].data),
                "bytearray",
            )
            ispdat.writekey(
                208,
                80,
                np.asarray(source["/conditions/band" + name + "/system"].data),
                "bytearray",
            )
            ispdat.writekey(
                288,
                16,
                np.asarray(source["/conditions/band" + name + "/compression_status"].data),
                "uint16",
            )
            ispdat.writekey(
                304,
                768,
                np.asarray(source["/conditions/band" + name + "/instrument"].data),
                "bytearray",
            )
            ispdat.writekey(
                1072,
                -1,
                np.asarray(source["/measurements/band" + name + "/user_data"].data),
                "var_bytearray",
            )
            ispdat.savebuffer()
            ispdat.reset()

    @staticmethod
    def S1L0Writer(source: EOProduct, url: str) -> None:
        out_dir = Path(url)
        out_dir.mkdir(parents=True, exist_ok=True)

        # file name reconstruction based on the name of the output file
        import re

        match = re.search(
            r"(S1[ABCD])_(..)_RAW__0S.._(\d{8}T\d{6})_(\d{8}T\d{6})_(\d{6})_(\w{6})",
            url,
        )
        if match:
            file_name_pattern = (
                match[1].lower()
                + "-"  # mission
                + match[2].lower()
                + "-"  # mode
                + "raw"
                + "-"
                + "s-{polarisation}"
                + "-"
                + match[3]
                + "-"  # start time
                + match[4]
                + "-"  # stop time
                + match[5]
                + "-"  # abs orbit number
                + match[6].lower()  # data take
            )
        else:
            file_name_pattern = "ISP-{polarisation}"

        if L0Writers.exists(source, "/conditions/hh/packet_sequence_count_hh"):
            file_name = file_name_pattern.replace("{polarisation}", "hh") + ".dat"
            ispdat_hh = MemMap(str(out_dir.joinpath(file_name)))
            ispdat_hh.buildbuffer(np.asarray(source["/conditions/hh/packet_data_length_hh"].data))

            ispdat_hh.writekey(0, 3, np.asarray(source.attrs["packet_version_number"]), "s_uint8")
            ispdat_hh.writekey(3, 1, np.asarray(source.attrs["packet_type"]), "s_bool")
            ispdat_hh.writekey(
                4,
                1,
                np.asarray(source.attrs["header_flag"]),
                "s_bool",
            )
            ispdat_hh.writekey(5, 7, np.asarray(source.attrs["application_process_identifer"]), "s_uint8")
            ispdat_hh.writekey(12, 4, np.asarray(source.attrs["packet_category"]), "s_uint8")
            ispdat_hh.writekey(16, 2, np.asarray(source.attrs["sequence_flag"]), "s_uint8")
            ispdat_hh.writekey(
                18,
                14,
                np.asarray(source["/conditions/hh/packet_sequence_count_hh"].data),
                "uint16",
            )
            ispdat_hh.writekey(
                32,
                16,
                np.asarray(source["/conditions/hh/packet_data_length_hh"].data),
                "uint8",
            )
            ispdat_hh.writekey(48, 32, np.asarray(source["/coordinates/coarse_time_hh"].data), "uint32")
            ispdat_hh.writekey(80, 16, np.asarray(source["/coordinates/fine_time_hh"].data), "uint16")
            ispdat_hh.writekey(96, 32, np.asarray(source.attrs["synchronisation_marker"]), "s_uint32")
            ispdat_hh.writekey(128, 32, np.asarray(source.attrs["eopf:data_take_id"]), "s_uint32")
            ispdat_hh.writekey(160, 8, np.asarray(source.attrs["event_control_code"]), "s_uint8")
            ispdat_hh.writekey(169, 3, np.asarray(source.attrs["test_mode"]), "s_uint8")
            ispdat_hh.writekey(172, 4, np.asarray(source.attrs["hh_receive_channel_id"]), "s_uint8")
            ispdat_hh.writekey(
                176,
                32,
                np.asarray(source.attrs["instrument_configuration_id"]),
                "s_uint32",
            )
            ispdat_hh.writekey(
                208,
                8,
                np.asarray(source["/coordinates/dataword_index_hh"].data),
                "uint8",
            )
            ispdat_hh.writekey(
                232,
                32,
                np.asarray(source["/conditions/hh/space_packet_count_hh"].data),
                "uint32",
            )
            ispdat_hh.writekey(264, 32, np.asarray(source["/conditions/hh/pri_count_hh"].data), "uint32")
            ispdat_hh.writekey(296, 1, np.asarray(source["/quality/error_flag_hh"].data), "bool")
            ispdat_hh.writekey(299, 5, np.asarray(source["/conditions/hh/baq_mode"].data), "uint8")
            ispdat_hh.writekey(304, 8, np.asarray(source["/conditions/hh/baq_length"].data), "uint8")
            ispdat_hh.writekey(
                320,
                8,
                np.asarray(source["/conditions/hh/range_decimation"].data),
                "uint8",
            )
            ispdat_hh.writekey(328, 8, np.asarray(source["/conditions/hh/rx_gain"].data), "uint8")
            ispdat_hh.writekey(
                336,
                16,
                np.asarray(source["/conditions/hh/tx_ramp_rate"].data),
                "uint16",
            )
            ispdat_hh.writekey(
                352,
                16,
                np.asarray(source["/conditions/hh/tx_pulse_start_freq"].data),
                "uint16",
            )
            ispdat_hh.writekey(
                368,
                24,
                np.asarray(source["/conditions/hh/tx_pulse_length"].data),
                "uint32",
            )
            ispdat_hh.writekey(395, 5, np.asarray(source["/conditions/hh/rank"].data), "uint8")
            ispdat_hh.writekey(400, 24, np.asarray(source["/conditions/hh/pri"].data), "uint32")
            ispdat_hh.writekey(424, 24, np.asarray(source["/conditions/hh/swst"].data), "uint32")
            ispdat_hh.writekey(448, 24, np.asarray(source["/conditions/hh/swl"].data), "uint32")
            ispdat_hh.writekey(
                472,
                48,
                np.asarray(source["/conditions/hh/ssb_message"].data),
                "bytearray",
            )
            ispdat_hh.writekey(
                520,
                16,
                np.asarray(source["/conditions/hh/number_of_quads"].data),
                "uint16",
            )
            ispdat_hh.writekey(
                544,
                -1,
                np.asarray(source["/measurements/user_data_hh"].data),
                "var_bytearray",
            )

            ispdat_hh.savebuffer()
            ispdat_hh.reset()

            file_name = file_name_pattern.replace("{polarisation}", "hh") + "-annot.dat"
            ispann_hh = FixedMemMap(str(out_dir.joinpath(file_name)))
            ispann_hh.buildbuffer(26, np.asarray(source["/conditions/hh/packet_data_length_hh"].data).size)

            ispann_hh.writekey(
                0,
                16,
                26,
                np.asarray(source["/coordinates/sensing_time_days_hh"].data),
                "uint16",
            )
            ispann_hh.writekey(
                16,
                32,
                26,
                np.asarray(source["/coordinates/sensing_time_millisec_hh"].data),
                "uint32",
            )
            ispann_hh.writekey(
                48,
                16,
                26,
                np.asarray(source["/coordinates/sensing_time_microsec_hh"].data),
                "uint16",
            )
            ispann_hh.writekey(
                48,
                16,
                26,
                np.asarray(source["/coordinates/sensing_time_microsec_hh"].data),
                "uint16",
            )
            ispann_hh.writekey(
                64,
                16,
                26,
                np.asarray(source["/coordinates/downlink_time_days_hh"].data),
                "uint16",
            )
            ispann_hh.writekey(
                80,
                32,
                26,
                np.asarray(source["/coordinates/downlink_time_millisec_hh"].data),
                "uint32",
            )
            ispann_hh.writekey(
                112,
                16,
                26,
                np.asarray(source["/coordinates/downlink_time_microsec_hh"].data),
                "uint16",
            )
            ispann_hh.writekey(
                128,
                16,
                26,
                np.asarray(source["/conditions/hh/packet_data_length_hh"].data),
                "uint16",
            )
            ispann_hh.writekey(144, 16, 26, np.asarray(source["/conditions/hh/frames"].data), "uint16")
            ispann_hh.writekey(
                160,
                16,
                26,
                np.asarray(source["/conditions/hh/missing_frames"].data),
                "uint16",
            )
            ispann_hh.writekey(176, 8, 26, np.asarray(source["/quality/crc_flag_hh"].data), "bool")
            ispann_hh.writekey(
                184,
                1,
                26,
                np.asarray(source["/conditions/hh/vcid_present_flag"].data),
                "bool",
            )
            ispann_hh.writekey(186, 6, 26, np.asarray(source["/conditions/hh/vcid"].data), "uint8")
            ispann_hh.writekey(192, 2, 26, np.asarray(source["/conditions/hh/channel"].data), "s_uint8")

            ispann_hh.savebuffer()
            ispann_hh.reset()

            file_name = file_name_pattern.replace("{polarisation}", "hh") + "-index.dat"
            ispidx_hh = FixedMemMap(str(out_dir.joinpath(file_name)))
            ispidx_hh.buildbuffer(36, np.asarray(source["/conditions/index/hh/date_time"].data).size)

            ispidx_hh.writekey(
                0,
                64,
                36,
                np.asarray(source["/conditions/index/hh/date_time"].data),
                "uint64",
            )
            ispidx_hh.writekey(
                64,
                64,
                36,
                np.asarray(source["/conditions/index/hh/delta_time"].data),
                "uint64",
            )
            ispidx_hh.writekey(
                128,
                32,
                36,
                np.asarray(source["/conditions/index/hh/delta_size"].data),
                "uint32",
            )
            ispidx_hh.writekey(
                160,
                32,
                36,
                np.asarray(source["/conditions/index/hh/data_offset"].data),
                "uint32",
            )
            ispidx_hh.writekey(
                192,
                64,
                36,
                np.asarray(source["/conditions/index/hh/byte_offset"].data),
                "uint64",
            )
            ispidx_hh.writekey(
                256,
                8,
                36,
                np.asarray(source["/conditions/index/hh/var_size_flag"].data),
                "bool",
            )

            ispidx_hh.savebuffer()
            ispidx_hh.reset()

        if L0Writers.exists(source, "/conditions/hv/packet_sequence_count_hv"):
            file_name = file_name_pattern.replace("{polarisation}", "hv") + ".dat"
            ispdat_hv = MemMap(str(out_dir.joinpath(file_name)))
            ispdat_hv.buildbuffer(np.asarray(source["/conditions/hv/packet_data_length_hv"].data))

            ispdat_hv.writekey(0, 3, np.asarray(source.attrs["packet_version_number"]), "s_uint8")
            ispdat_hv.writekey(3, 1, np.asarray(source.attrs["packet_type"]), "s_bool")
            ispdat_hv.writekey(
                4,
                1,
                np.asarray(source.attrs["header_flag"]),
                "s_bool",
            )
            ispdat_hv.writekey(5, 7, np.asarray(source.attrs["application_process_identifer"]), "s_uint8")
            ispdat_hv.writekey(12, 4, np.asarray(source.attrs["packet_category"]), "s_uint8")
            ispdat_hv.writekey(16, 2, np.asarray(source.attrs["sequence_flag"]), "s_uint8")
            ispdat_hv.writekey(
                18,
                14,
                np.asarray(source["/conditions/hv/packet_sequence_count_hv"].data),
                "uint16",
            )
            ispdat_hv.writekey(
                32,
                16,
                np.asarray(source["/conditions/hv/packet_data_length_hv"].data),
                "uint8",
            )
            ispdat_hv.writekey(48, 32, np.asarray(source["/coordinates/coarse_time_hv"].data), "uint32")
            ispdat_hv.writekey(80, 16, np.asarray(source["/coordinates/fine_time_hv"].data), "uint16")
            ispdat_hv.writekey(96, 32, np.asarray(source.attrs["synchronisation_marker"]), "s_uint32")
            ispdat_hv.writekey(128, 32, np.asarray(source.attrs["eopf:data_take_id"]), "s_uint32")
            ispdat_hv.writekey(160, 8, np.asarray(source.attrs["event_control_code"]), "s_uint8")
            ispdat_hv.writekey(169, 3, np.asarray(source.attrs["test_mode"]), "s_uint8")
            ispdat_hv.writekey(172, 4, np.asarray(source.attrs["hv_receive_channel_id"]), "s_uint8")
            ispdat_hv.writekey(
                176,
                32,
                np.asarray(source.attrs["instrument_configuration_id"]),
                "s_uint32",
            )
            ispdat_hv.writekey(
                208,
                8,
                np.asarray(source["/coordinates/dataword_index_hv"].data),
                "uint8",
            )
            ispdat_hv.writekey(216, 16, np.asarray(source["/coordinates/dataword_hv"].data), "uint16")
            ispdat_hv.writekey(
                232,
                32,
                np.asarray(source["/conditions/hv/space_packet_count_hv"].data),
                "uint32",
            )
            ispdat_hv.writekey(264, 32, np.asarray(source["/conditions/hv/pri_count_hv"].data), "uint32")
            ispdat_hv.writekey(296, 1, np.asarray(source["/quality/error_flag_hv"].data), "bool")
            ispdat_hv.writekey(299, 5, np.asarray(source["/conditions/hv/baq_mode"].data), "uint8")
            ispdat_hv.writekey(304, 8, np.asarray(source["/conditions/hv/baq_length"].data), "uint8")
            ispdat_hv.writekey(
                320,
                8,
                np.asarray(source["/conditions/hv/range_decimation"].data),
                "uint8",
            )
            ispdat_hv.writekey(328, 8, np.asarray(source["/conditions/hv/rx_gain"].data), "uint8")
            ispdat_hv.writekey(
                336,
                16,
                np.asarray(source["/conditions/hv/tx_ramp_rate"].data),
                "uint16",
            )
            ispdat_hv.writekey(
                352,
                16,
                np.asarray(source["/conditions/hv/tx_pulse_start_freq"].data),
                "uint16",
            )
            ispdat_hv.writekey(
                368,
                24,
                np.asarray(source["/conditions/hv/tx_pulse_length"].data),
                "uint32",
            )
            ispdat_hv.writekey(395, 5, np.asarray(source["/conditions/hv/rank"].data), "uint8")
            ispdat_hv.writekey(400, 24, np.asarray(source["/conditions/hv/pri"].data), "uint32")
            ispdat_hv.writekey(424, 24, np.asarray(source["/conditions/hv/swst"].data), "uint32")
            ispdat_hv.writekey(448, 24, np.asarray(source["/conditions/hv/swl"].data), "uint32")
            ispdat_hv.writekey(
                472,
                48,
                np.asarray(source["/conditions/hv/ssb_message"].data),
                "bytearray",
            )
            ispdat_hv.writekey(
                520,
                16,
                np.asarray(source["/conditions/hv/number_of_quads"].data),
                "uint16",
            )
            ispdat_hv.writekey(
                544,
                -1,
                np.asarray(source["/measurements/user_data_hv"].data),
                "var_bytearray",
            )

            ispdat_hv.savebuffer()
            ispdat_hv.reset()

            file_name = file_name_pattern.replace("{polarisation}", "hv") + "-annot.dat"
            ispann_hv = FixedMemMap(str(out_dir.joinpath(file_name)))
            ispann_hv.buildbuffer(26, np.asarray(source["/conditions/hv/packet_data_length_hv"].data).size)

            ispann_hv.writekey(
                0,
                16,
                26,
                np.asarray(source["/coordinates/sensing_time_days_hv"].data),
                "uint16",
            )
            ispann_hv.writekey(
                16,
                32,
                26,
                np.asarray(source["/coordinates/sensing_time_millisec_hv"].data),
                "uint32",
            )
            ispann_hv.writekey(
                48,
                16,
                26,
                np.asarray(source["/coordinates/sensing_time_microsec_hv"].data),
                "uint16",
            )
            ispann_hv.writekey(
                48,
                16,
                26,
                np.asarray(source["/coordinates/sensing_time_microsec_hv"].data),
                "uint16",
            )
            ispann_hv.writekey(
                64,
                16,
                26,
                np.asarray(source["/coordinates/downlink_time_days_hv"].data),
                "uint16",
            )
            ispann_hv.writekey(
                80,
                32,
                26,
                np.asarray(source["/coordinates/downlink_time_millisec_hv"].data),
                "uint32",
            )
            ispann_hv.writekey(
                112,
                16,
                26,
                np.asarray(source["/coordinates/downlink_time_microsec_hv"].data),
                "uint16",
            )
            ispann_hv.writekey(
                128,
                16,
                26,
                np.asarray(source["/conditions/hv/packet_data_length_hv"].data),
                "uint16",
            )
            ispann_hv.writekey(144, 16, 26, np.asarray(source["/conditions/hv/frames"].data), "uint16")
            ispann_hv.writekey(
                160,
                16,
                26,
                np.asarray(source["/conditions/hv/missing_frames"].data),
                "uint16",
            )
            ispann_hv.writekey(176, 8, 26, np.asarray(source["/quality/crc_flag_hv"].data), "bool")
            ispann_hv.writekey(
                184,
                1,
                26,
                np.asarray(source["/conditions/hv/vcid_present_flag"].data),
                "bool",
            )
            ispann_hv.writekey(186, 6, 26, np.asarray(source["/conditions/hv/vcid"].data), "unit8")
            ispann_hv.writekey(192, 2, 26, np.asarray(source["/conditions/hv/channel"].data), "s_unit8")

            ispann_hv.savebuffer()
            ispann_hv.reset()

            file_name = file_name_pattern.replace("{polarisation}", "hv") + "-index.dat"
            ispidx_hv = FixedMemMap(str(out_dir.joinpath(file_name)))
            ispidx_hv.buildbuffer(36, np.asarray(source["/conditions/index/hv/date_time"].data).size)

            ispidx_hv.writekey(
                0,
                64,
                36,
                np.asarray(source["/conditions/index/hv/date_time"].data),
                "uint64",
            )
            ispidx_hv.writekey(
                64,
                64,
                36,
                np.asarray(source["/conditions/index/hv/delta_time"].data),
                "uint64",
            )
            ispidx_hv.writekey(
                128,
                32,
                36,
                np.asarray(source["/conditions/index/hv/delta_size"].data),
                "uint32",
            )
            ispidx_hv.writekey(
                160,
                32,
                36,
                np.asarray(source["/conditions/index/hv/data_offset"].data),
                "uint32",
            )
            ispidx_hv.writekey(
                192,
                64,
                36,
                np.asarray(source["/conditions/index/hv/byte_offset"].data),
                "uint64",
            )
            ispidx_hv.writekey(
                256,
                8,
                36,
                np.asarray(source["/conditions/index/hv/var_size_flag"].data),
                "bool",
            )

            ispidx_hv.savebuffer()
            ispidx_hv.reset()

        if L0Writers.exists(source, "/conditions/vv/packet_sequence_count_vv"):
            file_name = file_name_pattern.replace("{polarisation}", "vv") + ".dat"
            ispdat_vv = MemMap(str(out_dir.joinpath(file_name)))
            ispdat_vv.buildbuffer(np.asarray(source["/conditions/vv/packet_data_length_vv"].data))

            ispdat_vv.writekey(0, 3, np.asarray(source.attrs["packet_version_number"]), "s_uint8")
            ispdat_vv.writekey(3, 1, np.asarray(source.attrs["packet_type"]), "s_bool")
            ispdat_vv.writekey(
                4,
                1,
                np.asarray(source.attrs["header_flag"]),
                "s_bool",
            )
            ispdat_vv.writekey(5, 7, np.asarray(source.attrs["application_process_identifer"]), "s_uint8")
            ispdat_vv.writekey(12, 4, np.asarray(source.attrs["packet_category"]), "s_uint8")
            ispdat_vv.writekey(16, 2, np.asarray(source.attrs["sequence_flag"]), "s_uint8")
            ispdat_vv.writekey(
                18,
                14,
                np.asarray(source["/conditions/vv/packet_sequence_count_vv"].data),
                "uint16",
            )
            ispdat_vv.writekey(
                32,
                16,
                np.asarray(source["/conditions/vv/packet_data_length_vv"].data),
                "uint8",
            )
            ispdat_vv.writekey(48, 32, np.asarray(source["/coordinates/coarse_time_vv"].data), "uint32")
            ispdat_vv.writekey(80, 16, np.asarray(source["/coordinates/fine_time_vv"].data), "uint16")
            ispdat_vv.writekey(96, 32, np.asarray(source.attrs["synchronisation_marker"]), "s_uint32")
            ispdat_vv.writekey(128, 32, np.asarray(source.attrs["eopf:data_take_id"]), "s_uint32")
            ispdat_vv.writekey(160, 8, np.asarray(source.attrs["event_control_code"]), "s_uint8")
            ispdat_vv.writekey(169, 3, np.asarray(source.attrs["test_mode"]), "s_uint8")
            ispdat_vv.writekey(172, 4, np.asarray(source.attrs["vv_receive_channel_id"]), "s_uint8")
            ispdat_vv.writekey(
                176,
                32,
                np.asarray(source.attrs["instrument_configuration_id"]),
                "s_uint32",
            )
            ispdat_vv.writekey(
                208,
                8,
                np.asarray(source["/coordinates/dataword_index_vv"].data),
                "uint8",
            )
            ispdat_vv.writekey(216, 16, np.asarray(source["/coordinates/dataword_vv"].data), "uint16")
            ispdat_vv.writekey(
                232,
                32,
                np.asarray(source["/conditions/vv/space_packet_count_vv"].data),
                "uint32",
            )
            ispdat_vv.writekey(264, 32, np.asarray(source["/conditions/vv/pri_count_vv"].data), "uint32")
            ispdat_vv.writekey(296, 1, np.asarray(source["/quality/error_flag_vv"].data), "bool")
            ispdat_vv.writekey(299, 5, np.asarray(source["/conditions/vv/baq_mode"].data), "uint8")
            ispdat_vv.writekey(304, 8, np.asarray(source["/conditions/vv/baq_length"].data), "uint8")
            ispdat_vv.writekey(
                320,
                8,
                np.asarray(source["/conditions/vv/range_decimation"].data),
                "uint8",
            )
            ispdat_vv.writekey(328, 8, np.asarray(source["/conditions/vv/rx_gain"].data), "uint8")
            ispdat_vv.writekey(
                336,
                16,
                np.asarray(source["/conditions/vv/tx_ramp_rate"].data),
                "uint16",
            )
            ispdat_vv.writekey(
                352,
                16,
                np.asarray(source["/conditions/vv/tx_pulse_start_freq"].data),
                "uint16",
            )
            ispdat_vv.writekey(
                368,
                24,
                np.asarray(source["/conditions/vv/tx_pulse_length"].data),
                "uint32",
            )
            ispdat_vv.writekey(395, 5, np.asarray(source["/conditions/vv/rank"].data), "uint8")
            ispdat_vv.writekey(400, 24, np.asarray(source["/conditions/vv/pri"].data), "uint32")
            ispdat_vv.writekey(424, 24, np.asarray(source["/conditions/vv/swst"].data), "uint32")
            ispdat_vv.writekey(448, 24, np.asarray(source["/conditions/vv/swl"].data), "uint32")
            ispdat_vv.writekey(
                472,
                48,
                np.asarray(source["/conditions/vv/ssb_message"].data),
                "bytearray",
            )
            ispdat_vv.writekey(
                520,
                16,
                np.asarray(source["/conditions/vv/number_of_quads"].data),
                "uint16",
            )
            ispdat_vv.writekey(
                544,
                -1,
                np.asarray(source["/measurements/user_data_vv"].data),
                "var_bytearray",
            )

            ispdat_vv.savebuffer()
            ispdat_vv.reset()

            file_name = file_name_pattern.replace("{polarisation}", "vv") + "-annot.dat"
            ispann_vv = FixedMemMap(str(out_dir.joinpath(file_name)))
            ispann_vv.buildbuffer(26, np.asarray(source["/conditions/vv/packet_data_length_vv"].data).size)

            ispann_vv.writekey(
                0,
                16,
                26,
                np.asarray(source["/coordinates/sensing_time_days_vv"].data),
                "uint16",
            )
            ispann_vv.writekey(
                16,
                32,
                26,
                np.asarray(source["/coordinates/sensing_time_millisec_vv"].data),
                "uint32",
            )
            ispann_vv.writekey(
                48,
                16,
                26,
                np.asarray(source["/coordinates/sensing_time_microsec_vv"].data),
                "uint16",
            )
            ispann_vv.writekey(
                48,
                16,
                26,
                np.asarray(source["/coordinates/sensing_time_microsec_vv"].data),
                "uint16",
            )
            ispann_vv.writekey(
                64,
                16,
                26,
                np.asarray(source["/coordinates/downlink_time_days_vv"].data),
                "uint16",
            )
            ispann_vv.writekey(
                80,
                32,
                26,
                np.asarray(source["/coordinates/downlink_time_millisec_vv"].data),
                "uint32",
            )
            ispann_vv.writekey(
                112,
                16,
                26,
                np.asarray(source["/coordinates/downlink_time_microsec_vv"].data),
                "uint16",
            )
            ispann_vv.writekey(
                128,
                16,
                26,
                np.asarray(source["/conditions/vv/packet_data_length_vv"].data),
                "uint16",
            )
            ispann_vv.writekey(144, 16, 26, np.asarray(source["/conditions/vv/frames"].data), "uint16")
            ispann_vv.writekey(
                160,
                16,
                26,
                np.asarray(source["/conditions/vv/missing_frames"].data),
                "uint16",
            )
            ispann_vv.writekey(176, 8, 26, np.asarray(source["/quality/crc_flag_vv"].data), "bool")
            ispann_vv.writekey(
                184,
                1,
                26,
                np.asarray(source["/conditions/vv/vcid_present_flag"].data),
                "bool",
            )
            ispann_vv.writekey(186, 6, 26, np.asarray(source["/conditions/vv/vcid"].data), "unit8")
            ispann_vv.writekey(192, 2, 26, np.asarray(source["/conditions/vv/channel"].data), "s_unit8")

            ispann_vv.savebuffer()
            ispann_vv.reset()

            file_name = file_name_pattern.replace("{polarisation}", "vv") + "-index.dat"
            ispidx_vv = FixedMemMap(str(out_dir.joinpath(file_name)))
            ispidx_vv.buildbuffer(36, np.asarray(source["/conditions/index/vv/date_time"].data).size)

            ispidx_vv.writekey(
                0,
                64,
                36,
                np.asarray(source["/conditions/index/vv/date_time"].data),
                "uint64",
            )
            ispidx_vv.writekey(
                64,
                64,
                36,
                np.asarray(source["/conditions/index/vv/delta_time"].data),
                "uint64",
            )
            ispidx_vv.writekey(
                128,
                32,
                36,
                np.asarray(source["/conditions/index/vv/delta_size"].data),
                "uint32",
            )
            ispidx_vv.writekey(
                160,
                32,
                36,
                np.asarray(source["/conditions/index/vv/data_offset"].data),
                "uint32",
            )
            ispidx_vv.writekey(
                192,
                64,
                36,
                np.asarray(source["/conditions/index/vv/byte_offset"].data),
                "uint64",
            )
            ispidx_vv.writekey(
                256,
                8,
                36,
                np.asarray(source["/conditions/index/vv/var_size_flag"].data),
                "bool",
            )

            ispidx_vv.savebuffer()
            ispidx_vv.reset()

        if L0Writers.exists(source, "/conditions/vh/packet_sequence_count_vh"):
            file_name = file_name_pattern.replace("{polarisation}", "vh") + ".dat"
            ispdat_vh = MemMap(str(out_dir.joinpath(file_name)))
            ispdat_vh.buildbuffer(np.asarray(source["/conditions/vh/packet_data_length_vh"].data))

            ispdat_vh.writekey(0, 3, np.asarray(source.attrs["packet_version_number"]), "s_uint8")
            ispdat_vh.writekey(3, 1, np.asarray(source.attrs["packet_type"]), "s_bool")
            ispdat_vh.writekey(
                4,
                1,
                np.asarray(source.attrs["header_flag"]),
                "s_bool",
            )
            ispdat_vh.writekey(5, 7, np.asarray(source.attrs["application_process_identifer"]), "s_uint8")
            ispdat_vh.writekey(12, 4, np.asarray(source.attrs["packet_category"]), "s_uint8")
            ispdat_vh.writekey(16, 2, np.asarray(source.attrs["sequence_flag"]), "s_uint8")
            ispdat_vh.writekey(
                18,
                14,
                np.asarray(source["/conditions/vh/packet_sequence_count_vh"].data),
                "uint16",
            )
            ispdat_vh.writekey(
                32,
                16,
                np.asarray(source["/conditions/vh/packet_data_length_vh"].data),
                "uint8",
            )
            ispdat_vh.writekey(48, 32, np.asarray(source["/coordinates/coarse_time_vh"].data), "uint32")
            ispdat_vh.writekey(80, 16, np.asarray(source["/coordinates/fine_time_vh"].data), "uint16")
            ispdat_vh.writekey(96, 32, np.asarray(source.attrs["synchronisation_marker"]), "s_uint32")
            ispdat_vh.writekey(128, 32, np.asarray(source.attrs["eopf:data_take_id"]), "s_uint32")
            ispdat_vh.writekey(160, 8, np.asarray(source.attrs["event_control_code"]), "s_uint8")
            ispdat_vh.writekey(169, 3, np.asarray(source.attrs["test_mode"]), "s_uint8")
            ispdat_vh.writekey(172, 4, np.asarray(source.attrs["vh_receive_channel_id"]), "s_uint8")
            ispdat_vh.writekey(
                176,
                32,
                np.asarray(source.attrs["instrument_configuration_id"]),
                "s_uint32",
            )
            ispdat_vh.writekey(
                208,
                8,
                np.asarray(source["/coordinates/dataword_index_vh"].data),
                "uint8",
            )
            ispdat_vh.writekey(216, 16, np.asarray(source["/coordinates/dataword_vh"].data), "uint16")
            ispdat_vh.writekey(
                232,
                32,
                np.asarray(source["/conditions/vh/space_packet_count_vh"].data),
                "uint32",
            )
            ispdat_vh.writekey(264, 32, np.asarray(source["/conditions/vh/pri_count_vh"].data), "uint32")
            ispdat_vh.writekey(296, 1, np.asarray(source["/quality/error_flag_vh"].data), "bool")
            ispdat_vh.writekey(299, 5, np.asarray(source["/conditions/vh/baq_mode"].data), "uint8")
            ispdat_vh.writekey(304, 8, np.asarray(source["/conditions/vh/baq_length"].data), "uint8")
            ispdat_vh.writekey(
                320,
                8,
                np.asarray(source["/conditions/vh/range_decimation"].data),
                "uint8",
            )
            ispdat_vh.writekey(328, 8, np.asarray(source["/conditions/vh/rx_gain"].data), "uint8")
            ispdat_vh.writekey(
                336,
                16,
                np.asarray(source["/conditions/vh/tx_ramp_rate"].data),
                "uint16",
            )
            ispdat_vh.writekey(
                352,
                16,
                np.asarray(source["/conditions/vh/tx_pulse_start_freq"].data),
                "uint16",
            )
            ispdat_vh.writekey(
                368,
                24,
                np.asarray(source["/conditions/vh/tx_pulse_length"].data),
                "uint32",
            )
            ispdat_vh.writekey(395, 5, np.asarray(source["/conditions/vh/rank"].data), "uint8")
            ispdat_vh.writekey(400, 24, np.asarray(source["/conditions/vh/pri"].data), "uint32")
            ispdat_vh.writekey(424, 24, np.asarray(source["/conditions/vh/swst"].data), "uint32")
            ispdat_vh.writekey(448, 24, np.asarray(source["/conditions/vh/swl"].data), "uint32")
            ispdat_vh.writekey(
                472,
                48,
                np.asarray(source["/conditions/vh/ssb_message"].data),
                "bytearray",
            )
            ispdat_vh.writekey(
                520,
                16,
                np.asarray(source["/conditions/vh/number_of_quads"].data),
                "uint16",
            )
            ispdat_vh.writekey(
                544,
                -1,
                np.asarray(source["/measurements/user_data_vh"].data),
                "var_bytearray",
            )

            ispdat_vh.savebuffer()
            ispdat_vh.reset()

            file_name = file_name_pattern.replace("{polarisation}", "vh") + "-annot.dat"
            ispann_vh = FixedMemMap(str(out_dir.joinpath(file_name)))
            ispann_vh.buildbuffer(26, np.asarray(source["/conditions/vh/packet_data_length_vh"].data).size)

            ispann_vh.writekey(
                0,
                16,
                26,
                np.asarray(source["/coordinates/sensing_time_days_vh"].data),
                "uint16",
            )
            ispann_vh.writekey(
                16,
                32,
                26,
                np.asarray(source["/coordinates/sensing_time_millisec_vh"].data),
                "uint32",
            )
            ispann_vh.writekey(
                48,
                16,
                26,
                np.asarray(source["/coordinates/sensing_time_microsec_vh"].data),
                "uint16",
            )
            ispann_vh.writekey(
                48,
                16,
                26,
                np.asarray(source["/coordinates/sensing_time_microsec_vh"].data),
                "uint16",
            )
            ispann_vh.writekey(
                64,
                16,
                26,
                np.asarray(source["/coordinates/downlink_time_days_vh"].data),
                "uint16",
            )
            ispann_vh.writekey(
                80,
                32,
                26,
                np.asarray(source["/coordinates/downlink_time_millisec_vh"].data),
                "uint32",
            )
            ispann_vh.writekey(
                112,
                16,
                26,
                np.asarray(source["/coordinates/downlink_time_microsec_vh"].data),
                "uint16",
            )
            ispann_vh.writekey(
                128,
                16,
                26,
                np.asarray(source["/conditions/vh/packet_data_length_vh"].data),
                "uint16",
            )
            ispann_vh.writekey(144, 16, 26, np.asarray(source["/conditions/vh/frames"].data), "uint16")
            ispann_vh.writekey(
                160,
                16,
                26,
                np.asarray(source["/conditions/vh/missing_frames"].data),
                "uint16",
            )
            ispann_vh.writekey(176, 8, 26, np.asarray(source["/quality/crc_flag_vh"].data), "bool")
            ispann_vh.writekey(
                184,
                1,
                26,
                np.asarray(source["/conditions/vh/vcid_present_flag"].data),
                "bool",
            )
            ispann_vh.writekey(186, 6, 26, np.asarray(source["/conditions/vh/vcid"].data), "unit8")
            ispann_vh.writekey(192, 2, 26, np.asarray(source["/conditions/vh/channel"].data), "s_unit8")

            ispann_vh.savebuffer()
            ispann_vh.reset()

            file_name = file_name_pattern.replace("{polarisation}", "vh") + "-index.dat"
            ispidx_vh = FixedMemMap(str(out_dir.joinpath(file_name)))
            ispidx_vh.buildbuffer(36, np.asarray(source["/conditions/index/vh/date_time"].data).size)

            ispidx_vh.writekey(
                0,
                64,
                36,
                np.asarray(source["/conditions/index/vh/date_time"].data),
                "uint64",
            )
            ispidx_vh.writekey(
                64,
                64,
                36,
                np.asarray(source["/conditions/index/vh/delta_time"].data),
                "uint64",
            )
            ispidx_vh.writekey(
                128,
                32,
                36,
                np.asarray(source["/conditions/index/vh/delta_size"].data),
                "uint32",
            )
            ispidx_vh.writekey(
                160,
                32,
                36,
                np.asarray(source["/conditions/index/vh/data_offset"].data),
                "uint32",
            )
            ispidx_vh.writekey(
                192,
                64,
                36,
                np.asarray(source["/conditions/index/vh/byte_offset"].data),
                "uint64",
            )
            ispidx_vh.writekey(
                256,
                8,
                36,
                np.asarray(source["/conditions/index/vh/var_size_flag"].data),
                "bool",
            )

            ispidx_vh.savebuffer()
            ispidx_vh.reset()

        cur_file_path = Path(__file__).absolute()
        templates_folder_path = cur_file_path.parent.parent / "store" / "templates"
        env = Environment(loader=FileSystemLoader(templates_folder_path), autoescape=True)
        templateS1L0 = env.get_template("S1_L0_manifest.xml")
        attrs = {"PRODUCT": source.attrs, "conditions": source["conditions"].attrs}
        output = templateS1L0.render(attrs)

        with open(str(out_dir.joinpath("manifest.safe")), "w") as f:
            f.write(output)

    @staticmethod
    def exists(product: EOProduct, the_path: str) -> bool:
        try:
            product[the_path]
            return True
        except KeyError:
            return False


@EOAccessorFactory.register_accessor("MemMapToAttrAccessor")
class MemMapToAttrAccessor(EOAccessor):

    DAT_FILE_IDENTIFIER = ".dat"
    MAPPING_PATH_DELIMITER = ":"

    def __init__(self, url: str, **kwargs: Any) -> None:
        if hasattr(self, "url"):
            return

        url = next(glob.iglob(url), url)
        self.url = url
        self._log = EOLogging().get_logger()
        self._dat_attrs: Dict[str, Any] = {}
        super().__init__(url)

    def open(self, mode: str = "r", **kwargs: Any) -> None:
        try:
            self._attrs_mapping = kwargs["mapping"]
            self._types_mapping = kwargs["types_mapping"]
        except KeyError as e:
            raise TypeError(f"Missing configuration parameter: {e}")

        # check the existence of the product when reading
        if mode == "r" and not Path(self.url).parent.is_dir():
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), self.url)

        super().open(mode=mode)

    def close(self) -> None:
        return super().close()

    def _parse_attr_dict(self, attrs_mapping: Dict[str, Any]) -> None:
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

        # loop over each attr in the attrs_mapping
        for k in attrs_mapping:
            if isinstance(attrs_mapping[k], dict):
                # recursively parse sub dictionaries of attrs
                self._parse_attr_dict(attrs_mapping[k])
            if isinstance(attrs_mapping[k], str) and self.DAT_FILE_IDENTIFIER in attrs_mapping[k]:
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
                    memmap = FixedMemMap(file_path)
                    memmap.loadbuffer()
                    retrieved_data = memmap.parsekey(
                        offset_in_bits=slice_key.start,
                        length_in_bits=slice_key.stop - slice_key.start,
                        packet_len=slice_key.step,
                        output_type=output_type,
                    )
                    memmap.reset()
                    del memmap

                    if formatter is not None:
                        # apply formatters if specified
                        self._dat_attrs[k] = formatter.format(retrieved_data)
                    else:
                        self._dat_attrs[k] = retrieved_data
                else:
                    # if the file does not exist do not populate the attr value
                    self._dat_attrs[k] = None
            else:
                # do nothing as this type of data can not be processed by current accessor
                pass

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

        self._parse_attr_dict(self._attrs_mapping)
        eog: EOGroup = EOGroup("product_metadata", attrs=self._dat_attrs)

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
        raise NotImplementedError()
