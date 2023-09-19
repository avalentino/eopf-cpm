import warnings
from pathlib import Path
from typing import Any, List, Optional

import dask
import numpy as np

from eopf.config.conf import EOPFConfiguration, register_requested_parameter
from eopf.logging import EOLogging

PACKET_CACHE_SIZE_PARAM_NAME: str = "accessors_memmap_packet_cache_size"
PACKET_CACHE_SIZE_DEFAULT: int = 30000

register_requested_parameter(PACKET_CACHE_SIZE_PARAM_NAME, PACKET_CACHE_SIZE_DEFAULT, True)


class MultipleFileMemMap:
    def __init__(
        self,
        urls: list[str],
        primary_header_length: int,
        ancillary_header_length: int,
        packet_length_start_position: int,
        packet_length_stop_position: int,
    ):
        """

        Parameters
        ----------
        urls
        primary_header_length : length in bytes of the primary header of the file
        ancillary_header_length : length in bytes of the ancillary header of the file
        packet_length_start_position : start position of the packet length information
        packet_length_stop_position : stop position of the packet length information
        """
        # packet length for writing only
        self._packet_offset: Any = None
        self._packet_length: Any = 0
        self._builtin_open = open
        # Init logger
        self._log = EOLogging().get_logger(name="eopf.accessor.memmap_accessor")
        self._loaded: bool = False
        self._tobesaved: bool = False
        self._n_packets: int = 0
        self._n_packets_per_file: dict[str, int] = {}
        self._buffer: Any = None
        self._packet_length_per_file: dict[str, Any] = {}
        self._packet_offset_per_file: dict[str, Any] = {}
        self.urls = urls
        self._incr_step: int = 10000
        self._ancillary_header = ancillary_header_length
        self._primary_header = primary_header_length
        self._packet_length_start_position: int = packet_length_start_position
        self._packet_length_stop_position: int = packet_length_stop_position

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

    def build_buffer(self, packet_len: Any) -> None:
        if self._buffer is None:
            self._packet_length = packet_len + self._primary_header + self._ancillary_header + 1
            self._n_packets = packet_len.size
            self._size = np.sum(self._packet_length)
            # FIXME : how to handle back conversion with multiple files
            self._packet_offset = np.insert(np.cumsum(self._packet_length[0:-1]), 0, 0, axis=0)
            self._buffer = np.zeros(self._size, dtype="uint8")

    def load_buffer(self) -> None:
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
                    int.from_bytes(
                        self._buffer[k + self._packet_length_start_position : k + self._packet_length_stop_position],
                        "big",
                    )  # noqa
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

    def load_packets(self, url: str, sl: slice, dtype: Any = np.dtype("B")) -> Any:
        """
        load those packets
        """
        with open(url, "rb") as f:
            offset_in_file = self._packet_offset_per_file[url][sl.start]
            length_to_load = int(np.sum(self._packet_length_per_file[url][sl.start : sl.stop]))
            return np.fromfile(f, dtype=dtype, count=length_to_load, offset=offset_in_file)

    def load_chunk(
        self,
        url: str,
        start_byte: int,
        count: int,
        sl: slice,
        shape: tuple[int],
        output_type: Any,
        mask: Optional[Any],
        shift: Optional[Any],
    ) -> Any:
        nb_packets = sl.stop - sl.start
        if len(shape) > 1:
            parameter = np.zeros(
                (nb_packets, shape[1]),
                dtype=output_type,
            )
        else:
            parameter = np.zeros(
                nb_packets,
                dtype=output_type,
            )
        buffer = self.load_packets(url, sl, dtype=np.dtype("B"))
        offset_buffer = start_byte
        if count < 0:
            for p in range(sl.start, sl.stop):
                end_byte = int(self._packet_length_per_file[url][p])
                count = end_byte - start_byte
                parameter[p - sl.start, 0:count] = buffer[offset_buffer : (offset_buffer + count)]
                offset_buffer += int(self._packet_length_per_file[url][p])
        elif mask is None:
            for p in range(sl.start, sl.stop):
                parameter[
                    p - sl.start,
                ] = buffer[offset_buffer : (offset_buffer + count)]
                offset_buffer += int(self._packet_length_per_file[url][p])
        elif shift is not None:
            for p in range(sl.start, sl.stop):
                data = buffer[offset_buffer : (offset_buffer + count)]
                parameter[p] = (int.from_bytes(data, "big") >> shift) & mask
                offset_buffer += int(self._packet_length_per_file[url][p])
        return parameter

    def save_buffer(self) -> None:
        try:
            # FIXME : how to handle back conversion with multiple files
            with self._builtin_open(self.urls[0], "wb") as f:
                self._buffer.tofile(f)
        except IOError as e:
            raise IOError(f"Error While Opening {self.urls[0]}, {e}!")

    def parse_key(self, offset_in_bits: int, length_in_bits: int, output_type: Any) -> Any:
        if not self._loaded:
            raise IOError(f"Files are not loaded {self.urls[0]}!")
        chunks: List[Any] = []
        loader = dask.delayed(self.load_chunk)
        nb_packet_cache: int = EOPFConfiguration().__getattr__(PACKET_CACHE_SIZE_PARAM_NAME)
        if output_type == "var_bytearray":

            start_byte = int(offset_in_bits // 8)
            # compute max packet size for output size
            max_packet_length = 0
            for pl in self._packet_length_per_file:
                if np.max(self._packet_length_per_file[pl]) > max_packet_length:
                    max_packet_length = np.max(self._packet_length_per_file[pl])
            shape = (self._n_packets, int(max_packet_length - start_byte))
            dtype = np.uint8
            k_global: int = 0
            for url in self.urls:
                k = 0
                output_packets = int(self._n_packets_per_file[url])
                while k < output_packets:
                    nb_packet_loaded = min(nb_packet_cache, output_packets - k)
                    chunk = dask.array.from_delayed(
                        loader(
                            url,
                            start_byte,
                            -1,
                            slice(k, k + nb_packet_loaded),
                            shape,
                            dtype,
                            None,
                            None,
                        ),
                        shape=(nb_packet_loaded,) + shape[1:],
                        dtype=dtype,
                    )
                    chunks.append(chunk)
                    k += nb_packet_loaded
                k_global += int(self._n_packets_per_file[url])
            return dask.array.concatenate(chunks, axis=0)

        elif output_type == "bytearray":
            start_byte = offset_in_bits // 8
            end_byte = length_in_bits // 8 + start_byte
            count = end_byte - start_byte
            shape = (self._n_packets, length_in_bits // 8)
            dtype = np.uint8
            k_global = 0
            for url in self.urls:
                k = 0
                output_packets = int(self._n_packets_per_file[url])
                while k < output_packets:
                    nb_packet_loaded = min(nb_packet_cache, output_packets - k)
                    chunk = dask.array.from_delayed(
                        loader(
                            url,
                            start_byte,
                            count,
                            slice(k, k + nb_packet_loaded),
                            shape,
                            dtype,
                            None,
                            None,
                        ),
                        shape=(nb_packet_loaded,) + shape[1:],
                        dtype=dtype,
                    )
                    chunks.append(chunk)
                    k += nb_packet_loaded
                k_global += self._n_packets_per_file[url]
            return dask.array.concatenate(chunks, axis=0)

        else:
            # Special case when we want a single value, we take the first file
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
                return dask.array.from_array(parameter)
            # General case
            output_packets = self._n_packets
            parameter = np.zeros(output_packets, dtype=output_type)
            shape_one = (output_packets,)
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
                        chunk = dask.array.from_delayed(
                            loader(
                                url,
                                start_byte,
                                count,
                                slice(k, k + nb_packet_loaded),
                                shape_one,
                                output_type,
                                mask,
                                shift,
                            ),
                            shape=(nb_packet_loaded,),
                            dtype=output_type,
                        )
                        chunks.append(chunk)
                        k += nb_packet_loaded
                    k_global += self._n_packets_per_file[url]
            return dask.array.concatenate(chunks, axis=0)

    def write_key(self, offset_in_bits: int, length_in_bits: int, parameter: Any, output_type: Any) -> None:
        if self._buffer is None:
            raise IOError("Buffer is not initialized !")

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


class MemMap(MultipleFileMemMap):
    _items: dict[str, Any] = {}

    def __new__(
        cls: type["MemMap"],
        url: str,
        primary_header_length: int,
        ancillary_header_length: int,
        packet_length_start_position: int,
        packet_length_stop_position: int,
    ) -> "MemMap":
        if url not in cls._items:
            cls._items[url] = super().__new__(cls)
        return cls._items[url]

    def __init__(
        self,
        url: str,
        primary_header_length: int,
        ancillary_header_length: int,
        packet_length_start_position: int,
        packet_length_stop_position: int,
    ):
        super().__init__(
            [url],
            primary_header_length,
            ancillary_header_length,
            packet_length_start_position,
            packet_length_stop_position,
        )
        if hasattr(self, "url"):
            return
        self.url = url


class FixedMemMap(MultipleFileMemMap):
    _items: dict[str, Any] = {}

    def __new__(
        cls: type["FixedMemMap"],
        url: str,
        fixed_packet_length: int,
    ) -> "FixedMemMap":
        if url not in cls._items:
            cls._items[url] = super().__new__(cls)
        return cls._items[url]

    def __init__(
        self,
        url: str,
        fixed_packet_length: int,
    ):
        super().__init__(
            [url],
            0,
            0,
            0,
            0,
        )
        self._size: Optional[int] = None
        if hasattr(self, "url"):
            return
        self.url = url
        self.fixed_packet_length: int = fixed_packet_length

    def build_buffer(self, packet_number: int) -> None:
        if self._buffer is None:
            self._n_packets = packet_number
            self._size = self.fixed_packet_length * self._n_packets
            self._packet_length = np.full(self._n_packets, dtype="uint", fill_value=self.fixed_packet_length)
            self._packet_offset = np.zeros(self._n_packets, dtype="uint")
            for i in range(self._n_packets):
                self._packet_offset[i] = i * self.fixed_packet_length
            self._buffer = np.zeros(self._size, dtype="uint8")

    def load_buffer(self) -> None:
        if self._loaded:
            return

        try:
            self._size = Path(self.url).stat().st_size
        except IOError as e:
            raise IOError(f"Error While Opening {self.url}, {e}!")

        if self._size % self.fixed_packet_length != 0:
            warnings.warn(
                f"Packet length doesn't match with the file: {self._size} / {self.fixed_packet_length} on {self.url}",
            )
        self._n_packets_per_file[self.url] = int(self._size / self.fixed_packet_length)
        self._n_packets = self._n_packets_per_file[self.url]
        self._packet_length_per_file[self.url] = np.full(
            self._n_packets_per_file[self.url],
            dtype="uint",
            fill_value=self.fixed_packet_length,
        )
        self._packet_offset_per_file[self.url] = np.zeros(self._n_packets_per_file[self.url], dtype="uint")
        for i in range(self._n_packets):
            self._packet_offset_per_file[self.url][i] = i * self.fixed_packet_length

        # End for each url
        # Clear buffer
        self._buffer = None
        # Mark as loaded
        self._loaded = True
