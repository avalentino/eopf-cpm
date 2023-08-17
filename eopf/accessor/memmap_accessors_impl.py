import ctypes
from pathlib import Path
from typing import Any, BinaryIO

import numpy as np

from eopf.config.conf import EOPFConfiguration, register_requested_parameter
from eopf.logging import EOLogging

PACKET_CACHE_SIZE_PARAM_NAME: str = "accessors_memmap_packet_cache_size"
PACKET_CACHE_SIZE_DEFAULT: int = 30000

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

    def load_packets(self, offset: int, count: int, type_out: Any = np.dtype("B")) -> Any:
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
        if output_type == "var_bytearray":
            start_byte = int(offset_in_bits // 8)
            parameter = np.zeros(
                (self._n_packets, int(np.max(self._packet_length) - start_byte)),
                dtype="uint8",
            )
            k = 0
            output_packets = int(self._n_packets)
            while k < output_packets:
                nb_packet_loaded = min(nb_packet_cache, int(self._n_packets) - k)
                buffer = self.load_packets(k, nb_packet_loaded, type_out=np.dtype("B"))
                offset_buffer = start_byte
                for p in range(nb_packet_loaded):
                    end_byte = int(self._packet_length[k + p])
                    count = end_byte - start_byte
                    parameter[k + p, 0:count] = buffer[offset_buffer : (offset_buffer + count)]
                    offset_buffer += int(self._packet_length[k + p])
                k += nb_packet_loaded
            return parameter

        elif output_type == "bytearray":
            start_byte = offset_in_bits // 8
            parameter = np.zeros((self._n_packets, length_in_bits // 8), dtype="uint8")
            end_byte = length_in_bits // 8 + start_byte
            count = end_byte - start_byte
            k = 0
            output_packets = int(self._n_packets)
            while k < output_packets:
                nb_packet_loaded = min(nb_packet_cache, output_packets - k)
                buffer = self.load_packets(k, nb_packet_loaded, type_out=np.dtype("B"))
                offset_buffer = start_byte
                for p in range(nb_packet_loaded):
                    parameter[
                        k + p,
                    ] = buffer[offset_buffer : (offset_buffer + count)]
                    offset_buffer += int(self._packet_length[k + p])
                k += nb_packet_loaded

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
            count = end_byte - start_byte

            k = 0
            while k < output_packets:
                nb_packet_loaded = min(nb_packet_cache, output_packets - k)
                buffer = self.load_packets(k, nb_packet_loaded)
                offset_buffer = start_byte
                for p in range(nb_packet_loaded):
                    new_data = buffer[offset_buffer : offset_buffer + count]
                    parameter[k + p] = (int.from_bytes(new_data, "big") >> shift) & mask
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

    def load_packets(self, f: BinaryIO, url: str, offset: int, count: int, type_out: Any = np.dtype("B")) -> Any:
        """
        load those packets
        """
        offset_in_file = self._packet_offset_per_file[url][offset]
        length_to_load = int(np.sum(self._packet_length_per_file[url][offset : (offset + count)]))
        return np.fromfile(f, dtype=type_out, count=length_to_load, offset=offset_in_file)

    def savebuffer(self) -> None:
        try:
            # FIXME : how to handle back conversion with multiple files
            with self._builtin_open(self.urls[0], "wb") as f:
                self._buffer.tofile(f)
        except IOError as e:
            raise IOError(f"Error While Opening {self.urls[0]}, {e}!")

    def parsekey(self, offset_in_bits: int, length_in_bits: int, output_type: Any) -> Any:
        nb_packet_cache: int = EOPFConfiguration().__getattr__(PACKET_CACHE_SIZE_PARAM_NAME)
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
                    k = 0
                    output_packets = int(self._n_packets_per_file[url])
                    while k < output_packets:
                        nb_packet_loaded = min(nb_packet_cache, output_packets - k)
                        buffer = self.load_packets(f, url, k, nb_packet_loaded, type_out=np.dtype("B"))
                        offset_buffer = start_byte
                        for p in range(nb_packet_loaded):
                            end_byte = int(self._packet_length_per_file[url][k + p])
                            count = end_byte - start_byte
                            parameter[k + k_global + p, 0:count] = buffer[offset_buffer : (offset_buffer + count)]
                            offset_buffer += int(self._packet_length_per_file[url][k + p])
                        k += nb_packet_loaded
                    k_global += int(self._n_packets_per_file[url])
            return parameter

        elif output_type == "bytearray":
            start_byte = offset_in_bits // 8
            parameter = np.zeros((self._n_packets, length_in_bits // 8), dtype="uint8")
            end_byte = length_in_bits // 8 + start_byte
            count = end_byte - start_byte

            k_global = 0
            for url in self.urls:
                with open(url, "rb") as f:
                    k = 0
                    output_packets = int(self._n_packets_per_file[url])
                    while k < output_packets:
                        nb_packet_loaded = min(nb_packet_cache, output_packets - k)
                        buffer = self.load_packets(f, url, k, nb_packet_loaded, type_out=np.dtype("B"))
                        offset_buffer = start_byte
                        for p in range(nb_packet_loaded):
                            parameter[
                                k + k_global + p,
                            ] = buffer[offset_buffer : (offset_buffer + count)]
                            offset_buffer += int(self._packet_length_per_file[url][k + p])
                        k += nb_packet_loaded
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
                    k = 0
                    output_packets = int(self._n_packets_per_file[url])
                    while k < output_packets:
                        nb_packet_loaded = min(nb_packet_cache, output_packets - k)
                        buffer = self.load_packets(f, url, k, nb_packet_loaded, type_out=np.dtype("B"))
                        offset_buffer = start_byte
                        for p in range(nb_packet_loaded):
                            data = buffer[offset_buffer : (offset_buffer + count)]
                            parameter[k + k_global + p] = (int.from_bytes(data, "big") >> shift) & mask
                            offset_buffer += int(self._packet_length_per_file[url][k + p])
                        k += nb_packet_loaded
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
        nb_packet_cache: int = EOPFConfiguration().__getattr__(PACKET_CACHE_SIZE_PARAM_NAME)
        n_packets = self._size // packet_len
        if output_type == "bytearray":
            start_byte = offset_in_bits // 8
            parameter = np.zeros((n_packets, length_in_bits // 8), dtype="uint8")
            end_byte = length_in_bits // 8 + start_byte
            offset = start_byte
            count = end_byte - start_byte

            with open(self.url, "rb") as f:
                k = 0
                output_packets = int(n_packets)
                while k < output_packets:
                    nb_packet_loaded = min(nb_packet_cache, output_packets - k)
                    buffer = self.load_packets(packet_len, k, nb_packet_loaded)
                    offset_buffer = start_byte
                    for p in range(nb_packet_loaded):
                        parameter[
                            k + p,
                        ] = buffer[offset_buffer : (offset_buffer + count)]
                        offset_buffer += packet_len
                    k += nb_packet_loaded

            return parameter

        else:
            output_packets = n_packets
            is_scalar: bool = False
            if output_type[:2] == "s_":
                output_packets = 1
                output_type = output_type[2:]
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
                    for p in range(nb_packet_loaded):
                        if is_scalar:
                            new_data = np.fromfile(f, dtype=np.dtype("B"), count=count, offset=offset)
                        else:
                            new_data = buffer[offset_buffer : offset_buffer + count]
                        parameter[k + p] = (int.from_bytes(new_data, "big") >> shift) & mask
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
