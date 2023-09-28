from pathlib import Path

import numpy as np
from jinja2 import Environment, FileSystemLoader

from eopf import EOProduct
from eopf.accessor.memmap_accessors_impl import FixedMemMap, MemMap, MultipleFileMemMap


class L0Writers:
    @staticmethod
    def S3L0Writer(source: EOProduct, url: str) -> None:
        filename = Path(url)
        filename.mkdir(parents=True, exist_ok=True)

        ispdat = MemMap(
            url + "/ISPData.dat",
            primary_header_length=6,
            ancillary_header_length=0,
            packet_length_start_position=4,
            packet_length_stop_position=6,
        )
        ispdat.build_buffer(np.asarray(source["conditions/hh/packet_data_length_hh"].data))

        ispdat.write_key(0, 3, np.asarray(source.attrs["packet_version"]), "s_uint8")
        ispdat.write_key(3, 1, np.asarray(source.attrs["packet_type"]), "s_uint8")
        ispdat.write_key(4, 1, np.asarray(source.attrs["header_flag"]), "s_bool")
        ispdat.write_key(5, 7, np.asarray(source["/conditions/pid"].data), "uint8")
        ispdat.write_key(12, 4, np.asarray(source["/conditions/pcat"].data), "uint8")
        ispdat.write_key(16, 2, np.asarray(source.attrs["sequence_flag"]), "s_uint8")
        ispdat.write_key(
            18,
            14,
            np.asarray(source["/conditions/packet_sequence_count"].data),
            "uint16",
        )
        ispdat.write_key(32, 16, np.asarray(source["/conditions/packet_data_length"].data), "uint8")
        ispdat.write_key(49, 7, np.asarray(source.attrs["packet_category"]), "s_uint8")
        ispdat.write_key(56, 8, np.asarray(source["/conditions/service_packet_type"].data), "uint8")
        ispdat.write_key(
            64,
            8,
            np.asarray(source["/conditions/service_packet_subtype"].data),
            "uint8",
        )
        ispdat.write_key(72, 8, np.asarray(source["/conditions/destination_id"].data), "uint8")
        ispdat.write_key(80, 32, np.asarray(source["/coordinates/coarse_time"].data), "uint32")
        ispdat.write_key(112, 24, np.asarray(source["/coordinates/fine_time"].data), "uint32")
        ispdat.write_key(136, 1, np.asarray(source["/conditions/time_status"].data), "bool")
        ispdat.write_key(144, -1, np.asarray(source["/measurements/user_data"].data), "var_bytearray")

        ispdat.save_buffer()
        ispdat.reset()

        ispann = FixedMemMap(url + "/ISPAnnotation.dat", fixed_packet_length=240)
        ispann.build_buffer(np.asarray(source["conditions/packet_data_length"].data).size)

        ispann.write_key(0, 144, np.asarray(source["/conditions/fep"].data), "bytearray")
        ispann.write_key(144, 32, np.asarray(source["/coordinates/gps_time_days"].data), "uint32")
        ispann.write_key(
            176,
            32,
            np.asarray(source["/coordinates/gps_time_seconds"].data),
            "uint32",
        )
        ispann.write_key(
            208,
            32,
            np.asarray(source["/coordinates/gps_time_microseconds"].data),
            "uint32",
        )

        ispann.save_buffer()
        ispann.reset()

        cur_file_path = Path(__file__).absolute()
        templates_folder_path = cur_file_path.parent.joinpath("templates")
        env = Environment(loader=FileSystemLoader(templates_folder_path), autoescape=True)
        templateS3L0 = env.get_template("S3_L0_manifest.xml")
        attrs = {"PRODUCT": source.attrs}
        output = templateS3L0.render(attrs)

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
            ispdat = MultipleFileMemMap(
                [str(out_dir.joinpath(file_name))],
                primary_header_length=6,
                ancillary_header_length=20,
                packet_length_start_position=10,
                packet_length_stop_position=12,
            )
            ispdat.build_buffer(np.asarray(source["/conditions/band" + name + "/dfep/packet_length"].data))

            ispdat.write_key(
                0,
                1,
                np.asarray(source["/conditions/band" + name + "/dpc/packet_to_be_ignored"].data),
                "bool",
            )
            ispdat.write_key(
                1,
                1,
                np.asarray(source["/conditions/band" + name + "/dpc/packet_completeness"].data),
                "bool",
            )
            ispdat.write_key(
                2,
                1,
                np.asarray(source["/conditions/band" + name + "/dpc/packet_validity"].data),
                "bool",
            )
            ispdat.write_key(
                16,
                16,
                np.asarray(source["/coordinates/band" + name + "/dfep/downlink_time/days"].data),
                "uint16",
            )
            ispdat.write_key(
                32,
                32,
                np.asarray(source["/coordinates/band" + name + "/dfep/downlink_time/millisecs"].data),
                "uint32",
            )
            ispdat.write_key(
                64,
                16,
                np.asarray(source["/coordinates/band" + name + "/dfep/downlink_time/microsecs"].data),
                "uint16",
            )
            ispdat.write_key(
                80,
                16,
                np.asarray(source["/conditions/band" + name + "/dfep/packet_length"].data),
                "uint16",
            )
            ispdat.write_key(
                96,
                16,
                np.asarray(source["/conditions/band" + name + "/dfep/VCDU_number"].data),
                "uint16",
            )
            ispdat.write_key(
                112,
                16,
                np.asarray(source["/conditions/band" + name + "/dfep/VCDU_missing"].data),
                "uint16",
            )
            ispdat.write_key(
                135,
                1,
                np.asarray(source["/conditions/band" + name + "/dfep/crc_error_flag"].data),
                "bool",
            )
            ispdat.write_key(
                136,
                1,
                np.asarray(source["/conditions/band" + name + "/dfep/vcid_flag"].data),
                "bool",
            )
            ispdat.write_key(
                138,
                6,
                np.asarray(source["/conditions/band" + name + "/dfep/vcid"].data),
                "uint8",
            )
            ispdat.write_key(
                144,
                2,
                np.asarray(source["/conditions/band" + name + "/dfep/channel"].data),
                "uint8",
            )
            ispdat.write_key(160, 3, np.asarray(source["/conditions/packet_version_number"].data), "s_uint8")
            ispdat.write_key(163, 1, np.asarray(source["/conditions/packet_type"].data), "s_bool")
            ispdat.write_key(
                164,
                1,
                np.asarray(source["/conditions/secondary_header_flag"].data),
                "s_bool",
            )
            ispdat.write_key(
                167,
                1,
                np.asarray(source["/conditions/band" + name + "/vmc_board"].data),
                "bool",
            )
            ispdat.write_key(
                169,
                2,
                np.asarray(source["/conditions/band" + name + "/wicom_number"].data),
                "uint8",
            )
            ispdat.write_key(
                171,
                1,
                np.asarray(source["/conditions/band" + name + "/detector"].data),
                "bool",
            )
            ispdat.write_key(
                172,
                4,
                np.asarray(source["/conditions/band" + name + "/band"].data),
                "uint8",
            )
            ispdat.write_key(176, 2, np.asarray(source["/conditions/sequence_flag"].data), "s_uint8")
            ispdat.write_key(
                178,
                14,
                np.asarray(source["/conditions/band" + name + "/packet_sequence_count"].data),
                "uint16",
            )
            ispdat.write_key(
                192,
                16,
                np.asarray(source["/conditions/band" + name + "/packet_length"].data),
                "uint16",
            )
            ispdat.write_key(
                208,
                80,
                np.asarray(source["/conditions/band" + name + "/system"].data),
                "bytearray",
            )
            ispdat.write_key(
                208,
                80,
                np.asarray(source["/conditions/band" + name + "/system"].data),
                "bytearray",
            )
            ispdat.write_key(
                288,
                16,
                np.asarray(source["/conditions/band" + name + "/compression_status"].data),
                "uint16",
            )
            ispdat.write_key(
                304,
                768,
                np.asarray(source["/conditions/band" + name + "/instrument"].data),
                "bytearray",
            )
            ispdat.write_key(
                1072,
                -1,
                np.asarray(source["/measurements/band" + name + "/user_data"].data),
                "var_bytearray",
            )
            ispdat.save_buffer()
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
            ispdat_hh = MemMap(
                str(out_dir.joinpath(file_name)),
                primary_header_length=6,
                ancillary_header_length=0,
                packet_length_start_position=4,
                packet_length_stop_position=6,
            )
            ispdat_hh.build_buffer(np.asarray(source["/conditions/hh/packet_data_length_hh"].data))

            ispdat_hh.write_key(0, 3, np.asarray(source.attrs["packet_version"]), "s_uint8")
            ispdat_hh.write_key(3, 1, np.asarray(source.attrs["packet_type"]), "s_bool")
            ispdat_hh.write_key(
                4,
                1,
                np.asarray(source.attrs["header_flag"]),
                "s_bool",
            )
            ispdat_hh.write_key(5, 7, np.asarray(source.attrs["application_process_identifer"]), "s_uint8")
            ispdat_hh.write_key(12, 4, np.asarray(source.attrs["packet_category"]), "s_uint8")
            ispdat_hh.write_key(16, 2, np.asarray(source.attrs["sequence_flag"]), "s_uint8")
            ispdat_hh.write_key(
                18,
                14,
                np.asarray(source["/conditions/hh/packet_sequence_count_hh"].data),
                "uint16",
            )
            ispdat_hh.write_key(
                32,
                16,
                np.asarray(source["/conditions/hh/packet_data_length_hh"].data),
                "uint8",
            )
            ispdat_hh.write_key(48, 32, np.asarray(source["/coordinates/coarse_time_hh"].data), "uint32")
            ispdat_hh.write_key(80, 16, np.asarray(source["/coordinates/fine_time_hh"].data), "uint16")
            ispdat_hh.write_key(96, 32, np.asarray(source.attrs["synchronisation_marker"]), "s_uint32")
            ispdat_hh.write_key(128, 32, np.asarray(source.attrs["properties"]["eopf:data_take_id"]), "s_uint32")
            ispdat_hh.write_key(160, 8, np.asarray(source.attrs["event_control_code"]), "s_uint8")
            ispdat_hh.write_key(169, 3, np.asarray(source.attrs["test_mode"]), "s_uint8")
            ispdat_hh.write_key(172, 4, np.asarray(source.attrs["hh_receive_channel_id"]), "s_uint8")
            ispdat_hh.write_key(
                176,
                32,
                np.asarray(source.attrs["instrument_configuration_id"]),
                "s_uint32",
            )
            ispdat_hh.write_key(
                208,
                8,
                np.asarray(source["/coordinates/dataword_index_hh"].data),
                "uint8",
            )
            ispdat_hh.write_key(
                232,
                32,
                np.asarray(source["/conditions/hh/space_packet_count_hh"].data),
                "uint32",
            )
            ispdat_hh.write_key(264, 32, np.asarray(source["/conditions/hh/pri_count_hh"].data), "uint32")
            ispdat_hh.write_key(296, 1, np.asarray(source["/quality/error_flag_hh"].data), "bool")
            ispdat_hh.write_key(299, 5, np.asarray(source["/conditions/hh/baq_mode"].data), "uint8")
            ispdat_hh.write_key(304, 8, np.asarray(source["/conditions/hh/baq_length"].data), "uint8")
            ispdat_hh.write_key(
                320,
                8,
                np.asarray(source["/conditions/hh/range_decimation"].data),
                "uint8",
            )
            ispdat_hh.write_key(328, 8, np.asarray(source["/conditions/hh/rx_gain"].data), "uint8")
            ispdat_hh.write_key(
                336,
                16,
                np.asarray(source["/conditions/hh/tx_ramp_rate"].data),
                "uint16",
            )
            ispdat_hh.write_key(
                352,
                16,
                np.asarray(source["/conditions/hh/tx_pulse_start_freq"].data),
                "uint16",
            )
            ispdat_hh.write_key(
                368,
                24,
                np.asarray(source["/conditions/hh/tx_pulse_length"].data),
                "uint32",
            )
            ispdat_hh.write_key(395, 5, np.asarray(source["/conditions/hh/rank"].data), "uint8")
            ispdat_hh.write_key(400, 24, np.asarray(source["/conditions/hh/pri"].data), "uint32")
            ispdat_hh.write_key(424, 24, np.asarray(source["/conditions/hh/swst"].data), "uint32")
            ispdat_hh.write_key(448, 24, np.asarray(source["/conditions/hh/swl"].data), "uint32")
            ispdat_hh.write_key(
                472,
                48,
                np.asarray(source["/conditions/hh/ssb_message"].data),
                "bytearray",
            )
            ispdat_hh.write_key(
                520,
                16,
                np.asarray(source["/conditions/hh/number_of_quads"].data),
                "uint16",
            )
            ispdat_hh.write_key(
                544,
                -1,
                np.asarray(source["/measurements/user_data_hh"].data),
                "var_bytearray",
            )

            ispdat_hh.save_buffer()
            ispdat_hh.reset()

            file_name = file_name_pattern.replace("{polarisation}", "hh") + "-annot.dat"
            ispann_hh = FixedMemMap(str(out_dir.joinpath(file_name)), fixed_packet_length=208)
            ispann_hh.build_buffer(np.asarray(source["/conditions/hh/packet_data_length_hh"].data).size)

            ispann_hh.write_key(
                0,
                16,
                np.asarray(source["/coordinates/sensing_time_days_hh"].data),
                "uint16",
            )
            ispann_hh.write_key(
                16,
                32,
                np.asarray(source["/coordinates/sensing_time_millisec_hh"].data),
                "uint32",
            )
            ispann_hh.write_key(
                48,
                16,
                np.asarray(source["/coordinates/sensing_time_microsec_hh"].data),
                "uint16",
            )
            ispann_hh.write_key(
                48,
                16,
                np.asarray(source["/coordinates/sensing_time_microsec_hh"].data),
                "uint16",
            )
            ispann_hh.write_key(
                64,
                16,
                np.asarray(source["/coordinates/downlink_time_days_hh"].data),
                "uint16",
            )
            ispann_hh.write_key(
                80,
                32,
                np.asarray(source["/coordinates/downlink_time_millisec_hh"].data),
                "uint32",
            )
            ispann_hh.write_key(
                112,
                16,
                np.asarray(source["/coordinates/downlink_time_microsec_hh"].data),
                "uint16",
            )
            ispann_hh.write_key(
                128,
                16,
                np.asarray(source["/conditions/hh/packet_data_length_hh"].data),
                "uint16",
            )
            ispann_hh.write_key(144, 16, np.asarray(source["/conditions/hh/frames"].data), "uint16")
            ispann_hh.write_key(
                160,
                16,
                np.asarray(source["/conditions/hh/missing_frames"].data),
                "uint16",
            )
            ispann_hh.write_key(176, 8, np.asarray(source["/quality/crc_flag_hh"].data), "bool")
            ispann_hh.write_key(
                184,
                1,
                np.asarray(source["/conditions/hh/vcid_present_flag"].data),
                "bool",
            )
            ispann_hh.write_key(186, 6, np.asarray(source["/conditions/hh/vcid"].data), "uint8")
            ispann_hh.write_key(192, 2, np.asarray(source["/conditions/hh/channel"].data), "s_uint8")

            ispann_hh.save_buffer()
            ispann_hh.reset()

            file_name = file_name_pattern.replace("{polarisation}", "hh") + "-index.dat"
            ispidx_hh = FixedMemMap(str(out_dir.joinpath(file_name)), fixed_packet_length=288)
            ispidx_hh.build_buffer(np.asarray(source["/conditions/index/hh/date_time"].data).size)

            ispidx_hh.write_key(
                0,
                64,
                np.asarray(source["/conditions/index/hh/date_time"].data),
                "uint64",
            )
            ispidx_hh.write_key(
                64,
                64,
                np.asarray(source["/conditions/index/hh/delta_time"].data),
                "uint64",
            )
            ispidx_hh.write_key(
                128,
                32,
                np.asarray(source["/conditions/index/hh/delta_size"].data),
                "uint32",
            )
            ispidx_hh.write_key(
                160,
                32,
                np.asarray(source["/conditions/index/hh/data_offset"].data),
                "uint32",
            )
            ispidx_hh.write_key(
                192,
                64,
                np.asarray(source["/conditions/index/hh/byte_offset"].data),
                "uint64",
            )
            ispidx_hh.write_key(
                256,
                8,
                np.asarray(source["/conditions/index/hh/var_size_flag"].data),
                "bool",
            )

            ispidx_hh.save_buffer()
            ispidx_hh.reset()

        if L0Writers.exists(source, "/conditions/hv/packet_sequence_count_hv"):
            file_name = file_name_pattern.replace("{polarisation}", "hv") + ".dat"
            ispdat_hv = MemMap(
                str(out_dir.joinpath(file_name)),
                primary_header_length=6,
                ancillary_header_length=0,
                packet_length_start_position=4,
                packet_length_stop_position=6,
            )
            ispdat_hv.build_buffer(np.asarray(source["/conditions/hv/packet_data_length_hv"].data))

            ispdat_hv.write_key(0, 3, np.asarray(source.attrs["packet_version"]), "s_uint8")
            ispdat_hv.write_key(3, 1, np.asarray(source.attrs["packet_type"]), "s_bool")
            ispdat_hv.write_key(
                4,
                1,
                np.asarray(source.attrs["header_flag"]),
                "s_bool",
            )
            ispdat_hv.write_key(5, 7, np.asarray(source.attrs["application_process_identifer"]), "s_uint8")
            ispdat_hv.write_key(12, 4, np.asarray(source.attrs["packet_category"]), "s_uint8")
            ispdat_hv.write_key(16, 2, np.asarray(source.attrs["sequence_flag"]), "s_uint8")
            ispdat_hv.write_key(
                18,
                14,
                np.asarray(source["/conditions/hv/packet_sequence_count_hv"].data),
                "uint16",
            )
            ispdat_hv.write_key(
                32,
                16,
                np.asarray(source["/conditions/hv/packet_data_length_hv"].data),
                "uint8",
            )
            ispdat_hv.write_key(48, 32, np.asarray(source["/coordinates/coarse_time_hv"].data), "uint32")
            ispdat_hv.write_key(80, 16, np.asarray(source["/coordinates/fine_time_hv"].data), "uint16")
            ispdat_hv.write_key(96, 32, np.asarray(source.attrs["synchronisation_marker"]), "s_uint32")
            ispdat_hv.write_key(128, 32, np.asarray(source.attrs["properties"]["eopf:data_take_id"]), "s_uint32")
            ispdat_hv.write_key(160, 8, np.asarray(source.attrs["event_control_code"]), "s_uint8")
            ispdat_hv.write_key(169, 3, np.asarray(source.attrs["test_mode"]), "s_uint8")
            ispdat_hv.write_key(172, 4, np.asarray(source.attrs["hv_receive_channel_id"]), "s_uint8")
            ispdat_hv.write_key(
                176,
                32,
                np.asarray(source.attrs["instrument_configuration_id"]),
                "s_uint32",
            )
            ispdat_hv.write_key(
                208,
                8,
                np.asarray(source["/coordinates/dataword_index_hv"].data),
                "uint8",
            )
            ispdat_hv.write_key(216, 16, np.asarray(source["/coordinates/dataword_hv"].data), "uint16")
            ispdat_hv.write_key(
                232,
                32,
                np.asarray(source["/conditions/hv/space_packet_count_hv"].data),
                "uint32",
            )
            ispdat_hv.write_key(264, 32, np.asarray(source["/conditions/hv/pri_count_hv"].data), "uint32")
            ispdat_hv.write_key(296, 1, np.asarray(source["/quality/error_flag_hv"].data), "bool")
            ispdat_hv.write_key(299, 5, np.asarray(source["/conditions/hv/baq_mode"].data), "uint8")
            ispdat_hv.write_key(304, 8, np.asarray(source["/conditions/hv/baq_length"].data), "uint8")
            ispdat_hv.write_key(
                320,
                8,
                np.asarray(source["/conditions/hv/range_decimation"].data),
                "uint8",
            )
            ispdat_hv.write_key(328, 8, np.asarray(source["/conditions/hv/rx_gain"].data), "uint8")
            ispdat_hv.write_key(
                336,
                16,
                np.asarray(source["/conditions/hv/tx_ramp_rate"].data),
                "uint16",
            )
            ispdat_hv.write_key(
                352,
                16,
                np.asarray(source["/conditions/hv/tx_pulse_start_freq"].data),
                "uint16",
            )
            ispdat_hv.write_key(
                368,
                24,
                np.asarray(source["/conditions/hv/tx_pulse_length"].data),
                "uint32",
            )
            ispdat_hv.write_key(395, 5, np.asarray(source["/conditions/hv/rank"].data), "uint8")
            ispdat_hv.write_key(400, 24, np.asarray(source["/conditions/hv/pri"].data), "uint32")
            ispdat_hv.write_key(424, 24, np.asarray(source["/conditions/hv/swst"].data), "uint32")
            ispdat_hv.write_key(448, 24, np.asarray(source["/conditions/hv/swl"].data), "uint32")
            ispdat_hv.write_key(
                472,
                48,
                np.asarray(source["/conditions/hv/ssb_message"].data),
                "bytearray",
            )
            ispdat_hv.write_key(
                520,
                16,
                np.asarray(source["/conditions/hv/number_of_quads"].data),
                "uint16",
            )
            ispdat_hv.write_key(
                544,
                -1,
                np.asarray(source["/measurements/user_data_hv"].data),
                "var_bytearray",
            )

            ispdat_hv.save_buffer()
            ispdat_hv.reset()

            file_name = file_name_pattern.replace("{polarisation}", "hv") + "-annot.dat"
            ispann_hv = FixedMemMap(str(out_dir.joinpath(file_name)), fixed_packet_length=208)
            ispann_hv.build_buffer(np.asarray(source["/conditions/hv/packet_data_length_hv"].data).size)

            ispann_hv.write_key(
                0,
                16,
                np.asarray(source["/coordinates/sensing_time_days_hv"].data),
                "uint16",
            )
            ispann_hv.write_key(
                16,
                32,
                np.asarray(source["/coordinates/sensing_time_millisec_hv"].data),
                "uint32",
            )
            ispann_hv.write_key(
                48,
                16,
                np.asarray(source["/coordinates/sensing_time_microsec_hv"].data),
                "uint16",
            )
            ispann_hv.write_key(
                48,
                16,
                np.asarray(source["/coordinates/sensing_time_microsec_hv"].data),
                "uint16",
            )
            ispann_hv.write_key(
                64,
                16,
                np.asarray(source["/coordinates/downlink_time_days_hv"].data),
                "uint16",
            )
            ispann_hv.write_key(
                80,
                32,
                np.asarray(source["/coordinates/downlink_time_millisec_hv"].data),
                "uint32",
            )
            ispann_hv.write_key(
                112,
                16,
                np.asarray(source["/coordinates/downlink_time_microsec_hv"].data),
                "uint16",
            )
            ispann_hv.write_key(
                128,
                16,
                np.asarray(source["/conditions/hv/packet_data_length_hv"].data),
                "uint16",
            )
            ispann_hv.write_key(144, 16, np.asarray(source["/conditions/hv/frames"].data), "uint16")
            ispann_hv.write_key(
                160,
                16,
                np.asarray(source["/conditions/hv/missing_frames"].data),
                "uint16",
            )
            ispann_hv.write_key(176, 8, np.asarray(source["/quality/crc_flag_hv"].data), "bool")
            ispann_hv.write_key(
                184,
                1,
                np.asarray(source["/conditions/hv/vcid_present_flag"].data),
                "bool",
            )
            ispann_hv.write_key(186, 6, np.asarray(source["/conditions/hv/vcid"].data), "unit8")
            ispann_hv.write_key(192, 2, np.asarray(source["/conditions/hv/channel"].data), "s_unit8")

            ispann_hv.save_buffer()
            ispann_hv.reset()

            file_name = file_name_pattern.replace("{polarisation}", "hv") + "-index.dat"
            ispidx_hv = FixedMemMap(str(out_dir.joinpath(file_name)), fixed_packet_length=288)
            ispidx_hv.build_buffer(np.asarray(source["/conditions/index/hv/date_time"].data).size)

            ispidx_hv.write_key(
                0,
                64,
                np.asarray(source["/conditions/index/hv/date_time"].data),
                "uint64",
            )
            ispidx_hv.write_key(
                64,
                64,
                np.asarray(source["/conditions/index/hv/delta_time"].data),
                "uint64",
            )
            ispidx_hv.write_key(
                128,
                32,
                np.asarray(source["/conditions/index/hv/delta_size"].data),
                "uint32",
            )
            ispidx_hv.write_key(
                160,
                32,
                np.asarray(source["/conditions/index/hv/data_offset"].data),
                "uint32",
            )
            ispidx_hv.write_key(
                192,
                64,
                np.asarray(source["/conditions/index/hv/byte_offset"].data),
                "uint64",
            )
            ispidx_hv.write_key(
                256,
                8,
                np.asarray(source["/conditions/index/hv/var_size_flag"].data),
                "bool",
            )

            ispidx_hv.save_buffer()
            ispidx_hv.reset()

        if L0Writers.exists(source, "/conditions/vv/packet_sequence_count_vv"):
            file_name = file_name_pattern.replace("{polarisation}", "vv") + ".dat"
            ispdat_vv = MemMap(
                str(out_dir.joinpath(file_name)),
                primary_header_length=6,
                ancillary_header_length=0,
                packet_length_start_position=4,
                packet_length_stop_position=6,
            )
            ispdat_vv.build_buffer(np.asarray(source["/conditions/vv/packet_data_length_vv"].data))

            ispdat_vv.write_key(0, 3, np.asarray(source.attrs["packet_version"]), "s_uint8")
            ispdat_vv.write_key(3, 1, np.asarray(source.attrs["packet_type"]), "s_bool")
            ispdat_vv.write_key(
                4,
                1,
                np.asarray(source.attrs["header_flag"]),
                "s_bool",
            )
            ispdat_vv.write_key(5, 7, np.asarray(source.attrs["application_process_identifer"]), "s_uint8")
            ispdat_vv.write_key(12, 4, np.asarray(source.attrs["packet_category"]), "s_uint8")
            ispdat_vv.write_key(16, 2, np.asarray(source.attrs["sequence_flag"]), "s_uint8")
            ispdat_vv.write_key(
                18,
                14,
                np.asarray(source["/conditions/vv/packet_sequence_count_vv"].data),
                "uint16",
            )
            ispdat_vv.write_key(
                32,
                16,
                np.asarray(source["/conditions/vv/packet_data_length_vv"].data),
                "uint8",
            )
            ispdat_vv.write_key(48, 32, np.asarray(source["/coordinates/coarse_time_vv"].data), "uint32")
            ispdat_vv.write_key(80, 16, np.asarray(source["/coordinates/fine_time_vv"].data), "uint16")
            ispdat_vv.write_key(96, 32, np.asarray(source.attrs["synchronisation_marker"]), "s_uint32")
            ispdat_vv.write_key(128, 32, np.asarray(source.attrs["properties"]["eopf:data_take_id"]), "s_uint32")
            ispdat_vv.write_key(160, 8, np.asarray(source.attrs["event_control_code"]), "s_uint8")
            ispdat_vv.write_key(169, 3, np.asarray(source.attrs["test_mode"]), "s_uint8")
            ispdat_vv.write_key(172, 4, np.asarray(source.attrs["vv_receive_channel_id"]), "s_uint8")
            ispdat_vv.write_key(
                176,
                32,
                np.asarray(source.attrs["instrument_configuration_id"]),
                "s_uint32",
            )
            ispdat_vv.write_key(
                208,
                8,
                np.asarray(source["/coordinates/dataword_index_vv"].data),
                "uint8",
            )
            ispdat_vv.write_key(216, 16, np.asarray(source["/coordinates/dataword_vv"].data), "uint16")
            ispdat_vv.write_key(
                232,
                32,
                np.asarray(source["/conditions/vv/space_packet_count_vv"].data),
                "uint32",
            )
            ispdat_vv.write_key(264, 32, np.asarray(source["/conditions/vv/pri_count_vv"].data), "uint32")
            ispdat_vv.write_key(296, 1, np.asarray(source["/quality/error_flag_vv"].data), "bool")
            ispdat_vv.write_key(299, 5, np.asarray(source["/conditions/vv/baq_mode"].data), "uint8")
            ispdat_vv.write_key(304, 8, np.asarray(source["/conditions/vv/baq_length"].data), "uint8")
            ispdat_vv.write_key(
                320,
                8,
                np.asarray(source["/conditions/vv/range_decimation"].data),
                "uint8",
            )
            ispdat_vv.write_key(328, 8, np.asarray(source["/conditions/vv/rx_gain"].data), "uint8")
            ispdat_vv.write_key(
                336,
                16,
                np.asarray(source["/conditions/vv/tx_ramp_rate"].data),
                "uint16",
            )
            ispdat_vv.write_key(
                352,
                16,
                np.asarray(source["/conditions/vv/tx_pulse_start_freq"].data),
                "uint16",
            )
            ispdat_vv.write_key(
                368,
                24,
                np.asarray(source["/conditions/vv/tx_pulse_length"].data),
                "uint32",
            )
            ispdat_vv.write_key(395, 5, np.asarray(source["/conditions/vv/rank"].data), "uint8")
            ispdat_vv.write_key(400, 24, np.asarray(source["/conditions/vv/pri"].data), "uint32")
            ispdat_vv.write_key(424, 24, np.asarray(source["/conditions/vv/swst"].data), "uint32")
            ispdat_vv.write_key(448, 24, np.asarray(source["/conditions/vv/swl"].data), "uint32")
            ispdat_vv.write_key(
                472,
                48,
                np.asarray(source["/conditions/vv/ssb_message"].data),
                "bytearray",
            )
            ispdat_vv.write_key(
                520,
                16,
                np.asarray(source["/conditions/vv/number_of_quads"].data),
                "uint16",
            )
            ispdat_vv.write_key(
                544,
                -1,
                np.asarray(source["/measurements/user_data_vv"].data),
                "var_bytearray",
            )

            ispdat_vv.save_buffer()
            ispdat_vv.reset()

            file_name = file_name_pattern.replace("{polarisation}", "vv") + "-annot.dat"
            ispann_vv = FixedMemMap(str(out_dir.joinpath(file_name)), fixed_packet_length=208)
            ispann_vv.build_buffer(np.asarray(source["/conditions/vv/packet_data_length_vv"].data).size)

            ispann_vv.write_key(
                0,
                16,
                np.asarray(source["/coordinates/sensing_time_days_vv"].data),
                "uint16",
            )
            ispann_vv.write_key(
                16,
                32,
                np.asarray(source["/coordinates/sensing_time_millisec_vv"].data),
                "uint32",
            )
            ispann_vv.write_key(
                48,
                16,
                np.asarray(source["/coordinates/sensing_time_microsec_vv"].data),
                "uint16",
            )
            ispann_vv.write_key(
                48,
                16,
                np.asarray(source["/coordinates/sensing_time_microsec_vv"].data),
                "uint16",
            )
            ispann_vv.write_key(
                64,
                16,
                np.asarray(source["/coordinates/downlink_time_days_vv"].data),
                "uint16",
            )
            ispann_vv.write_key(
                80,
                32,
                np.asarray(source["/coordinates/downlink_time_millisec_vv"].data),
                "uint32",
            )
            ispann_vv.write_key(
                112,
                16,
                np.asarray(source["/coordinates/downlink_time_microsec_vv"].data),
                "uint16",
            )
            ispann_vv.write_key(
                128,
                16,
                np.asarray(source["/conditions/vv/packet_data_length_vv"].data),
                "uint16",
            )
            ispann_vv.write_key(144, 16, np.asarray(source["/conditions/vv/frames"].data), "uint16")
            ispann_vv.write_key(
                160,
                16,
                np.asarray(source["/conditions/vv/missing_frames"].data),
                "uint16",
            )
            ispann_vv.write_key(176, 8, np.asarray(source["/quality/crc_flag_vv"].data), "bool")
            ispann_vv.write_key(
                184,
                1,
                np.asarray(source["/conditions/vv/vcid_present_flag"].data),
                "bool",
            )
            ispann_vv.write_key(186, 6, np.asarray(source["/conditions/vv/vcid"].data), "unit8")
            ispann_vv.write_key(192, 2, np.asarray(source["/conditions/vv/channel"].data), "s_unit8")

            ispann_vv.save_buffer()
            ispann_vv.reset()

            file_name = file_name_pattern.replace("{polarisation}", "vv") + "-index.dat"
            ispidx_vv = FixedMemMap(str(out_dir.joinpath(file_name)), fixed_packet_length=288)
            ispidx_vv.build_buffer(np.asarray(source["/conditions/index/vv/date_time"].data).size)

            ispidx_vv.write_key(
                0,
                64,
                np.asarray(source["/conditions/index/vv/date_time"].data),
                "uint64",
            )
            ispidx_vv.write_key(
                64,
                64,
                np.asarray(source["/conditions/index/vv/delta_time"].data),
                "uint64",
            )
            ispidx_vv.write_key(
                128,
                32,
                np.asarray(source["/conditions/index/vv/delta_size"].data),
                "uint32",
            )
            ispidx_vv.write_key(
                160,
                32,
                np.asarray(source["/conditions/index/vv/data_offset"].data),
                "uint32",
            )
            ispidx_vv.write_key(
                192,
                64,
                np.asarray(source["/conditions/index/vv/byte_offset"].data),
                "uint64",
            )
            ispidx_vv.write_key(
                256,
                8,
                np.asarray(source["/conditions/index/vv/var_size_flag"].data),
                "bool",
            )

            ispidx_vv.save_buffer()
            ispidx_vv.reset()

        if L0Writers.exists(source, "/conditions/vh/packet_sequence_count_vh"):
            file_name = file_name_pattern.replace("{polarisation}", "vh") + ".dat"
            ispdat_vh = MemMap(
                str(out_dir.joinpath(file_name)),
                primary_header_length=6,
                ancillary_header_length=0,
                packet_length_start_position=4,
                packet_length_stop_position=6,
            )
            ispdat_vh.build_buffer(np.asarray(source["/conditions/vh/packet_data_length_vh"].data))

            ispdat_vh.write_key(0, 3, np.asarray(source.attrs["packet_version"]), "s_uint8")
            ispdat_vh.write_key(3, 1, np.asarray(source.attrs["packet_type"]), "s_bool")
            ispdat_vh.write_key(
                4,
                1,
                np.asarray(source.attrs["header_flag"]),
                "s_bool",
            )
            ispdat_vh.write_key(5, 7, np.asarray(source.attrs["application_process_identifer"]), "s_uint8")
            ispdat_vh.write_key(12, 4, np.asarray(source.attrs["packet_category"]), "s_uint8")
            ispdat_vh.write_key(16, 2, np.asarray(source.attrs["sequence_flag"]), "s_uint8")
            ispdat_vh.write_key(
                18,
                14,
                np.asarray(source["/conditions/vh/packet_sequence_count_vh"].data),
                "uint16",
            )
            ispdat_vh.write_key(
                32,
                16,
                np.asarray(source["/conditions/vh/packet_data_length_vh"].data),
                "uint8",
            )
            ispdat_vh.write_key(48, 32, np.asarray(source["/coordinates/coarse_time_vh"].data), "uint32")
            ispdat_vh.write_key(80, 16, np.asarray(source["/coordinates/fine_time_vh"].data), "uint16")
            ispdat_vh.write_key(96, 32, np.asarray(source.attrs["synchronisation_marker"]), "s_uint32")
            ispdat_vh.write_key(128, 32, np.asarray(source.attrs["properties"]["eopf:data_take_id"]), "s_uint32")
            ispdat_vh.write_key(160, 8, np.asarray(source.attrs["event_control_code"]), "s_uint8")
            ispdat_vh.write_key(169, 3, np.asarray(source.attrs["test_mode"]), "s_uint8")
            ispdat_vh.write_key(172, 4, np.asarray(source.attrs["vh_receive_channel_id"]), "s_uint8")
            ispdat_vh.write_key(
                176,
                32,
                np.asarray(source.attrs["instrument_configuration_id"]),
                "s_uint32",
            )
            ispdat_vh.write_key(
                208,
                8,
                np.asarray(source["/coordinates/dataword_index_vh"].data),
                "uint8",
            )
            ispdat_vh.write_key(216, 16, np.asarray(source["/coordinates/dataword_vh"].data), "uint16")
            ispdat_vh.write_key(
                232,
                32,
                np.asarray(source["/conditions/vh/space_packet_count_vh"].data),
                "uint32",
            )
            ispdat_vh.write_key(264, 32, np.asarray(source["/conditions/vh/pri_count_vh"].data), "uint32")
            ispdat_vh.write_key(296, 1, np.asarray(source["/quality/error_flag_vh"].data), "bool")
            ispdat_vh.write_key(299, 5, np.asarray(source["/conditions/vh/baq_mode"].data), "uint8")
            ispdat_vh.write_key(304, 8, np.asarray(source["/conditions/vh/baq_length"].data), "uint8")
            ispdat_vh.write_key(
                320,
                8,
                np.asarray(source["/conditions/vh/range_decimation"].data),
                "uint8",
            )
            ispdat_vh.write_key(328, 8, np.asarray(source["/conditions/vh/rx_gain"].data), "uint8")
            ispdat_vh.write_key(
                336,
                16,
                np.asarray(source["/conditions/vh/tx_ramp_rate"].data),
                "uint16",
            )
            ispdat_vh.write_key(
                352,
                16,
                np.asarray(source["/conditions/vh/tx_pulse_start_freq"].data),
                "uint16",
            )
            ispdat_vh.write_key(
                368,
                24,
                np.asarray(source["/conditions/vh/tx_pulse_length"].data),
                "uint32",
            )
            ispdat_vh.write_key(395, 5, np.asarray(source["/conditions/vh/rank"].data), "uint8")
            ispdat_vh.write_key(400, 24, np.asarray(source["/conditions/vh/pri"].data), "uint32")
            ispdat_vh.write_key(424, 24, np.asarray(source["/conditions/vh/swst"].data), "uint32")
            ispdat_vh.write_key(448, 24, np.asarray(source["/conditions/vh/swl"].data), "uint32")
            ispdat_vh.write_key(
                472,
                48,
                np.asarray(source["/conditions/vh/ssb_message"].data),
                "bytearray",
            )
            ispdat_vh.write_key(
                520,
                16,
                np.asarray(source["/conditions/vh/number_of_quads"].data),
                "uint16",
            )
            ispdat_vh.write_key(
                544,
                -1,
                np.asarray(source["/measurements/user_data_vh"].data),
                "var_bytearray",
            )

            ispdat_vh.save_buffer()
            ispdat_vh.reset()

            file_name = file_name_pattern.replace("{polarisation}", "vh") + "-annot.dat"
            ispann_vh = FixedMemMap(str(out_dir.joinpath(file_name)), fixed_packet_length=208)
            ispann_vh.build_buffer(np.asarray(source["/conditions/vh/packet_data_length_vh"].data).size)

            ispann_vh.write_key(
                0,
                16,
                np.asarray(source["/coordinates/sensing_time_days_vh"].data),
                "uint16",
            )
            ispann_vh.write_key(
                16,
                32,
                np.asarray(source["/coordinates/sensing_time_millisec_vh"].data),
                "uint32",
            )
            ispann_vh.write_key(
                48,
                16,
                np.asarray(source["/coordinates/sensing_time_microsec_vh"].data),
                "uint16",
            )
            ispann_vh.write_key(
                48,
                16,
                np.asarray(source["/coordinates/sensing_time_microsec_vh"].data),
                "uint16",
            )
            ispann_vh.write_key(
                64,
                16,
                np.asarray(source["/coordinates/downlink_time_days_vh"].data),
                "uint16",
            )
            ispann_vh.write_key(
                80,
                32,
                np.asarray(source["/coordinates/downlink_time_millisec_vh"].data),
                "uint32",
            )
            ispann_vh.write_key(
                112,
                16,
                np.asarray(source["/coordinates/downlink_time_microsec_vh"].data),
                "uint16",
            )
            ispann_vh.write_key(
                128,
                16,
                np.asarray(source["/conditions/vh/packet_data_length_vh"].data),
                "uint16",
            )
            ispann_vh.write_key(144, 16, np.asarray(source["/conditions/vh/frames"].data), "uint16")
            ispann_vh.write_key(
                160,
                16,
                np.asarray(source["/conditions/vh/missing_frames"].data),
                "uint16",
            )
            ispann_vh.write_key(176, 8, np.asarray(source["/quality/crc_flag_vh"].data), "bool")
            ispann_vh.write_key(
                184,
                1,
                np.asarray(source["/conditions/vh/vcid_present_flag"].data),
                "bool",
            )
            ispann_vh.write_key(186, 6, np.asarray(source["/conditions/vh/vcid"].data), "unit8")
            ispann_vh.write_key(192, 2, np.asarray(source["/conditions/vh/channel"].data), "s_unit8")

            ispann_vh.save_buffer()
            ispann_vh.reset()

            file_name = file_name_pattern.replace("{polarisation}", "vh") + "-index.dat"
            ispidx_vh = FixedMemMap(str(out_dir.joinpath(file_name)), fixed_packet_length=288)
            ispidx_vh.build_buffer(np.asarray(source["/conditions/index/vh/date_time"].data).size)

            ispidx_vh.write_key(
                0,
                64,
                np.asarray(source["/conditions/index/vh/date_time"].data),
                "uint64",
            )
            ispidx_vh.write_key(
                64,
                64,
                np.asarray(source["/conditions/index/vh/delta_time"].data),
                "uint64",
            )
            ispidx_vh.write_key(
                128,
                32,
                np.asarray(source["/conditions/index/vh/delta_size"].data),
                "uint32",
            )
            ispidx_vh.write_key(
                160,
                32,
                np.asarray(source["/conditions/index/vh/data_offset"].data),
                "uint32",
            )
            ispidx_vh.write_key(
                192,
                64,
                np.asarray(source["/conditions/index/vh/byte_offset"].data),
                "uint64",
            )
            ispidx_vh.write_key(
                256,
                8,
                np.asarray(source["/conditions/index/vh/var_size_flag"].data),
                "bool",
            )

            ispidx_vh.save_buffer()
            ispidx_vh.reset()

        cur_file_path = Path(__file__).absolute()
        templates_folder_path = cur_file_path.parent.parent / "store" / "templates"
        env = Environment(loader=FileSystemLoader(templates_folder_path), autoescape=True)
        attrs = {"PRODUCT": source.attrs, "conditions": source["conditions"].attrs}
        if attrs["PRODUCT"]["properties"]["eopf:instrument_mode"] == "SM":
            templateS1L0 = env.get_template("S1SSMRAW_manifest.xml")
        else:
            templateS1L0 = env.get_template("S1_L0_manifest.xml")
        output = templateS1L0.render(attrs)

        with open(str(out_dir.joinpath("manifest.safe")), "w") as f:
            f.write(output)

    # TODO move to EOProduct directly !!!
    @staticmethod
    def exists(product: EOProduct, the_path: str) -> bool:
        try:
            product[the_path]
            return True
        except KeyError:
            return False
