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
import os.path
from unittest import mock

import numpy
import pytest
from numpy import uint8, uint32

from eopf import EOProduct
from eopf.product.eo_variable import EOVariable
from eopf.store.l0_writers import L0Writers


@pytest.mark.unit
def test_s3_l0_writers(OUTPUT_DIR):
    def create_fake_data(key: str):
        if key == "/conditions/packet_data_length":
            return EOVariable(data=numpy.full(1, fill_value=30, dtype=uint32))
        if key == "/measurements/isp":

            data = numpy.full((39477, 58), fill_value=1, dtype=numpy.uint8)
            isp = EOVariable(
                data=data,
                dims=("packet_number", "max_data_length"),
                attrs={
                    "long_name": "instrument source packet",
                    "short_name": "isp",
                    "coordinates": ("gps_time_days", "gps_time_seconds", "gps_time_microseconds"),
                    "dimensions": ("packet_number", "max_data_length"),
                },
            )

            gps_time_days = numpy.random.randint(0, 5, size=39477, dtype=uint8)
            gps_time_seconds = numpy.random.randint(0, 5, size=39477, dtype=uint8)
            gps_time_microseconds = numpy.random.randint(0, 5, size=39477, dtype=uint8)
            isp.assign_coords(
                {
                    "gps_time_days": ("packet_number", gps_time_days),
                    "gps_time_seconds": ("packet_number", gps_time_seconds),
                    "gps_time_microseconds": ("packet_number", gps_time_microseconds),
                },
            )
            return isp
        if key == "/conditions/annot":
            data = numpy.full((39477, 30), fill_value=1, dtype=numpy.uint8)
            return EOVariable(data=data)

        return EOVariable(data=numpy.full(1, fill_value=1, dtype=uint8))

    with (
        mock.patch.object(EOProduct, "__getitem__", side_effect=create_fake_data),
        mock.patch.object(
            EOProduct,
            "attrs",
            {
                "granule": [1],
                "stac_discovery": {
                    "properties": {
                        "providers": [{"name": "CS"}, {"name": "CS"}],
                        "sat:platform_international_designator": "S2B",
                        "platform": "S2B",
                        "created": "20241021",
                        "eopf:data_take_id": 255,
                        "processing:software": {"IPF-0": "6.14"},
                    },
                    "geometry": {"coordinates": "1 1 1 1"},
                    "id": "product_id",
                },
                "other_metadata": {
                    "hh_receive_channel_id": 1,
                    "hv_receive_channel_id": 1,
                    "vv_receive_channel_id": 1,
                    "packet_version": 1,
                    "packet_type": 1,
                    "header_flag": 1,
                    "application_process_identifer": 1,
                    "packet_category": 1,
                    "sequence_flag": 1,
                    "synchronisation_marker": 1,
                    "event_control_code": 1,
                    "test_mode": 1,
                    "vh_receive_channel_id": 1,
                    "instrument_configuration_id": 1,
                    "PRODUCT": {"properties": {"providers": [{"name": "CS"}, {"name": "CS"}]}},
                    "product_unit": {"type": "L1C"},
                    "absolute_pass_number": 128,
                    "ephemeris": {
                        "start": {
                            "UTC": "2021-08-08T01:01:01.888Z",
                            "position": {"x": 1, "y": 1},
                            "velocity": {"x": 1, "y": 1},
                        },
                        "stop": {
                            "UTC": "2021-08-08T01:01:01.888Z",
                            "position": {"x": 1, "y": 1},
                            "velocity": {"x": 1, "y": 1},
                        },
                    },
                },
            },
        ),
    ):
        breakpoint()
        product = EOProduct(name="")
        L0Writers.S3L0Writer(product, os.path.join(OUTPUT_DIR, "S3_L0.SAFE"))


@pytest.mark.unit
def test_s1_l0_writers(OUTPUT_DIR):
    def create_fake_data(key: str):
        if key == "/conditions/hh/packet_data_length_hh":
            return EOVariable(data=numpy.full(1, fill_value=78 - 6 - 1, dtype=uint32))
        if key == "/conditions/hv/packet_data_length_hv":
            return EOVariable(data=numpy.full(1, fill_value=78 - 6 - 1, dtype=uint32))
        if key == "/conditions/vv/packet_data_length_vv":
            return EOVariable(data=numpy.full(1, fill_value=78 - 6 - 1, dtype=uint32))
        if key == "/conditions/vh/packet_data_length_vh":
            return EOVariable(data=numpy.full(1, fill_value=78 - 6 - 1, dtype=uint32))

        if key == "/conditions/packet_data_length":
            return EOVariable(data=numpy.full(1, fill_value=30, dtype=uint32))
        if key == "/conditions/hh/packet_data_length_hh":
            return EOVariable(data=numpy.full(1, fill_value=26, dtype=uint32))
        if key == "/conditions/hv/packet_data_length_hv":
            return EOVariable(data=numpy.full(1, fill_value=26, dtype=uint32))
        if key == "/conditions/vv/packet_data_length_vv":
            return EOVariable(data=numpy.full(1, fill_value=26, dtype=uint32))
        if key == "/conditions/vh/packet_data_length_vh":
            return EOVariable(data=numpy.full(1, fill_value=26, dtype=uint32))

        if key == "/measurements/user_data":
            return EOVariable(data=numpy.full((1, int((240 - 144) / 8)), fill_value=1, dtype=uint8))
        if key == "/measurements/user_data_hh":
            return EOVariable(data=numpy.full((1, 10), fill_value=1, dtype=uint8))
        if key == "/measurements/user_data_hv":
            return EOVariable(data=numpy.full((1, 10), fill_value=1, dtype=uint8))
        if key == "/measurements/user_data_vv":
            return EOVariable(data=numpy.full((1, 10), fill_value=1, dtype=uint8))
        if key == "/measurements/user_data_vh":
            return EOVariable(data=numpy.full((1, 10), fill_value=1, dtype=uint8))
        if key == "/conditions/fep":
            return EOVariable(data=numpy.full((1, int(144 / 8)), fill_value=1, dtype=uint8))
        if key == "/conditions/hh/ssb_message":
            return EOVariable(data=numpy.full((1, 6), fill_value=1, dtype=uint8))
        if key == "/conditions/hv/ssb_message":
            return EOVariable(data=numpy.full((1, 6), fill_value=1, dtype=uint8))
        if key == "/conditions/vh/ssb_message":
            return EOVariable(data=numpy.full((1, 6), fill_value=1, dtype=uint8))
        if key == "/conditions/vv/ssb_message":
            return EOVariable(data=numpy.full((1, 6), fill_value=1, dtype=uint8))

        return EOVariable(data=numpy.full(1, fill_value=1, dtype=uint8))

    with (
        mock.patch.object(EOProduct, "__getitem__", side_effect=create_fake_data),
        mock.patch.object(
            EOProduct,
            "attrs",
            {
                "granule": [1],
                "stac_discovery": {
                    "properties": {
                        "providers": [{"name": "CS"}, {"name": "CS"}],
                        "sat:platform_international_designator": "S2B",
                        "processing:facility": "2BPS",
                        "created": "20241021",
                        "eopf:data_take_id": [255],
                        "eopf:instrument_mode": "SM",
                        "platform": "S2B",
                    },
                    "geometry": {"coordinates": "1 1 1 1"},
                },
                "other_metadata": {
                    "hh_receive_channel_id": [1],
                    "hv_receive_channel_id": [1],
                    "vv_receive_channel_id": [1],
                    "packet_version": [1],
                    "packet_type": [1],
                    "header_flag": [1],
                    "application_process_identifer": [1],
                    "packet_category": [1],
                    "sequence_flag": [1],
                    "synchronisation_marker": [1],
                    "history": [{"processingTime": "2021-08-08T01:01:01.888Z"}],
                    "event_control_code": [1],
                    "test_mode": [1],
                    "vh_receive_channel_id": [1],
                    "instrument_configuration_id": [1],
                    "product_unit": {"type": "L1C"},
                    "orbit_reference": {
                        "absolute_pass_number": 128,
                        "ephemeris": {
                            "start": {
                                "UTC": "2021-08-08T01:01:01.888Z",
                                "position": {"x": 1, "y": 1},
                                "velocity": {"x": 1, "y": 1},
                            },
                            "stop": {
                                "UTC": "2021-08-08T01:01:01.888Z",
                                "position": {"x": 1, "y": 1},
                                "velocity": {"x": 1, "y": 1},
                            },
                        },
                    },
                },
            },
        ),
    ):
        product = EOProduct(name="")
        L0Writers.S1L0Writer(product, os.path.join(OUTPUT_DIR, "S1_L0.SAFE"))
