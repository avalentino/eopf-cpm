import os

import numpy as np
import pytest
from numpy import uint16

from eopf.accessor.memmap_accessors import FixedMemMapAccessor, MemMapToAttrAccessor, MemMapAccessor, S2MemMapAccessor
from pytest_lazyfixture import lazy_fixture


@pytest.mark.unit
def test_fixed_memmap_open_uint16(EMBEDED_TEST_DATA_FOLDER: str):
    fixed_memmap_accesssor = FixedMemMapAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "FixedMemMap_s1a-ew-raw-s-hh-20230103t225516-20230103t225554-046625-059698-annot.dat",
        ),
        primary_header_length=0,
        ancillary_header_length=0,
        packet_length_start_position=0,
        packet_length_stop_position=0,
    )

    fixed_memmap_accesssor.open(target_type="uint16")
    numpy_array = fixed_memmap_accesssor[0:16:26].data.compute()
    assert numpy_array[0] == 8403
    assert numpy_array.shape[0] == 66808
    fixed_memmap_accesssor.close()


@pytest.mark.unit
def test_fixed_memmap_open_scalar(EMBEDED_TEST_DATA_FOLDER: str):
    fixed_memmap_accesssor = FixedMemMapAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "FixedMemMap_s1a-ew-raw-s-hh-20230103t225516-20230103t225554-046625-059698-annot.dat",
        )
    )

    fixed_memmap_accesssor.open(target_type="s_uint8")
    numpy_array = fixed_memmap_accesssor[192:194:26].data.compute()
    assert numpy_array[0] == 1
    assert numpy_array.shape[0] == 1  # scalar call
    fixed_memmap_accesssor.close()


@pytest.mark.unit
def test_fixed_memmap_open_bytearray(EMBEDED_TEST_DATA_FOLDER: str):
    fixed_memmap_accesssor = FixedMemMapAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "FixedMemMap_S3A_OL_0_EFR_ISPAnnotation.dat",
        )
    )

    fixed_memmap_accesssor.open(target_type="bytearray")
    numpy_array = fixed_memmap_accesssor[0:144:30].data.compute()
    print(numpy_array.shape)
    assert numpy_array.shape[1] == 18
    assert numpy_array.shape[0] == 13635
    assert np.allclose(numpy_array[0], [0, 0, 30, 170, 0, 0, 67, 251, 0, 3, 190, 187, 30, 170, 1, 83, 17, 122])
    fixed_memmap_accesssor.close()


@pytest.mark.unit
def test_memmap_to_attr(EMBEDED_TEST_DATA_FOLDER: str):
    memmap_to_att_accesssor = MemMapToAttrAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "FixedMemMap_s1a-ew-raw-s-hh-20230103t225516-20230103t225554-046625-059698-annot.dat",
        ),
        primary_header_length=6,
        ancillary_header_length=0,
        packet_length_start_position=4,
        packet_length_stop_position=6,
    )
    attr_mapping = {
        "hh_receive_channel_id": "FixedMemMap_s1a-ew-raw-s-hh-20230103t225516-20230103t225554-046625-059698-annot.dat:(172,176,4):scalar_uint8",
    }
    memmap_to_att_accesssor.open(types_mapping={"scalar_uint8": "s_uint8"}, mapping=attr_mapping)
    print(memmap_to_att_accesssor["/"].attrs)
    assert len(memmap_to_att_accesssor["/"].attrs) == 1
    assert memmap_to_att_accesssor["/"].attrs["hh_receive_channel_id"] == 0
    memmap_to_att_accesssor.close()


@pytest.mark.unit
def test_memmap_open_uint16(EMBEDED_TEST_DATA_FOLDER: str):
    memmap_accesssor = MemMapAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "MemMap_s1a-ew-raw-s-hh-20230103t225516-20230103t225554-046625-059698-index.dat",
        ),
        primary_header_length=6,
        ancillary_header_length=0,
        packet_length_start_position=4,
        packet_length_stop_position=6,
    )

    memmap_accesssor.open(target_type="uint16")
    numpy_array = memmap_accesssor[352:368:16].data.compute()
    print(numpy_array.shape)
    print(numpy_array[0])
    assert numpy_array[0] == 16355
    assert numpy_array.shape[0] == 2
    memmap_accesssor.close()


@pytest.mark.skip(reason="not working well, packet length are inconsistent")
@pytest.mark.unit
def test_memmap_open_var_bytearray(EMBEDED_TEST_DATA_FOLDER: str):
    memmap_accesssor = MemMapAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "MemMap_s1a-ew-raw-s-hv-20230103t225516-20230103t225554-046625-059698-index.dat",
        ),
        primary_header_length=6,
        ancillary_header_length=0,
        packet_length_start_position=4,
        packet_length_stop_position=6,
    )

    memmap_accesssor.open(target_type="var_bytearray")
    numpy_array = memmap_accesssor[544:None:-1].data.compute()
    print(numpy_array.shape)
    print(numpy_array[0])
    assert numpy_array.shape[1] == 6
    assert numpy_array.shape[0] == 2
    assert np.allclose(numpy_array[0], [0, 0, 30, 170, 0, 0, 67, 251, 0, 3, 190, 187, 30, 170, 1, 83, 17, 122])
    memmap_accesssor.close()


@pytest.mark.unit
def test_memmap_open_bytearray(EMBEDED_TEST_DATA_FOLDER: str):
    memmap_accesssor = MemMapAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "MemMap_s1a-ew-raw-s-hh-20230103t225516-20230103t225554-046625-059698-index.dat",
        ),
        primary_header_length=6,
        ancillary_header_length=0,
        packet_length_start_position=4,
        packet_length_stop_position=6,
    )

    memmap_accesssor.open(target_type="bytearray")
    numpy_array = memmap_accesssor[472:520:48].data.compute()
    print(numpy_array.shape)
    print(numpy_array[0])
    assert numpy_array.shape[1] == 6
    assert numpy_array.shape[0] == 2
    assert np.allclose(numpy_array[0], [101, 0, 0, 0, 0, 0])
    memmap_accesssor.close()


"""
S2 Mem Map Tests

"""


@pytest.mark.unit
def test_s2memmap_open_uint16(EMBEDED_TEST_DATA_FOLDER: str):
    memmap_accesssor = S2MemMapAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "S2MemMap_S2B_OPER_MSI_L0__GR_2BPS_20221223T230531_S20221223T220352_D01_B01.bin",
        ),
        primary_header_length=6,
        ancillary_header_length=20,
        packet_length_start_position=10,
        packet_length_stop_position=12,
    )

    memmap_accesssor.open(target_type="uint16")
    numpy_array = memmap_accesssor[178:192:14].data.compute()
    print(numpy_array.shape)
    print(numpy_array[0])
    # packet sequence count is from 0 to nb_packets
    assert numpy_array[0] == 0
    assert numpy_array[23] == 23
    assert numpy_array.shape[0] == 24
    memmap_accesssor.close()


@pytest.mark.unit
def test_s2memmap_open_var_bytearray(EMBEDED_TEST_DATA_FOLDER: str):
    memmap_accesssor = S2MemMapAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "S2MemMap_S2B_OPER_MSI_L0__GR_2BPS_20221223T230531_S20221223T220352_D01_B01.bin",
        ),
        primary_header_length=6,
        ancillary_header_length=20,
        packet_length_start_position=10,
        packet_length_stop_position=12,
    )

    memmap_accesssor.open(target_type="var_bytearray")
    numpy_array = memmap_accesssor[544:None:-1].data.compute()
    print(numpy_array.shape)
    print(numpy_array[0])
    assert numpy_array.shape[1] == 11784
    assert numpy_array.shape[0] == 24
    # testing the first 18 elements only
    assert np.allclose(numpy_array[0][:18], [113, 0, 134, 0, 0, 0, 197, 0, 102, 54, 105, 0, 113, 0, 134, 0, 0, 0])
    memmap_accesssor.close()


@pytest.mark.unit
def test_s2memmap_open_bytearray(EMBEDED_TEST_DATA_FOLDER: str):
    memmap_accesssor = S2MemMapAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "S2MemMap_S2B_OPER_MSI_L0__GR_2BPS_20221223T230531_S20221223T220352_D01_B01.bin",
        ),
        primary_header_length=6,
        ancillary_header_length=20,
        packet_length_start_position=10,
        packet_length_stop_position=12,
    )

    memmap_accesssor.open(target_type="bytearray")
    numpy_array = memmap_accesssor[472:520:48].data.compute()
    print(numpy_array.shape)
    print(numpy_array[0])
    assert numpy_array.shape[1] == 6
    assert numpy_array.shape[0] == 24
    assert np.allclose(numpy_array[0], [0, 0, 0, 197, 0, 102])
    memmap_accesssor.close()


@pytest.mark.unit
def test_s2memmap_open_scalar_uint16(EMBEDED_TEST_DATA_FOLDER: str):
    memmap_accesssor = S2MemMapAccessor(
        os.path.join(
            EMBEDED_TEST_DATA_FOLDER,
            "S2MemMap_S2B_OPER_MSI_L0__GR_2BPS_20221223T230531_S20221223T220352_D01_B01.bin",
        ),
        primary_header_length=6,
        ancillary_header_length=20,
        packet_length_start_position=10,
        packet_length_stop_position=12,
    )

    memmap_accesssor.open(target_type="s_uint16")
    numpy_array = memmap_accesssor[178:192:14].data.compute()
    print(numpy_array.shape)
    print(numpy_array[0])
    # packet sequence count is from 0 to nb_packets
    assert numpy_array[0] == 0
    assert numpy_array.shape[0] == 1
    memmap_accesssor.close()
