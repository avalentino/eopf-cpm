import json
import os
from typing import Any

import pytest
from pytest_lazyfixture import lazy_fixture

from eopf.product.conveniences import open_store
from eopf.product.core import EOProduct
from eopf.product.core.eo_object import EOObject
from eopf.product.store import EOCogStore, EONetCDFStore, EOProductStore, EOZarrStore
from eopf.product.store.conveniences import convert
from eopf.product.store.mapping_factory import EOMappingFactory
from eopf.product.store.safe import EOSafeStore
from tests.utils import assert_eoobject_equal


##########################################################################################
# run specific test using keyword search feature of pytest, with logical expresions, ex:
# python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping -k "S2 and zarr"
##########################################################################################
@pytest.mark.need_files
@pytest.mark.unit
@pytest.mark.parametrize(
    "input_path, key_path",
    [
        # fmt: off
        # At least One test per each product type and accessor used in the mapping file

        # "item_format": "xmlmultisource",
        (lazy_fixture("S1_L1"), "/coordinates/images/polarisation"),
        # (lazy_fixture("S1_L1_ZIP"), "/coordinates/images/polarisation"),
        # "item_format": "folded_multi_source_raster",
        (lazy_fixture("S1_L1"), "/measurements/s1_iw/slc_iw1"),
        # (lazy_fixture("S1_L1"), "/measurements/s1_iw/slc_iw1"),
        # "item_format": "filename_to_subswath",

        # "item_format": "netcdf"
        (lazy_fixture("S1_IW_OCN_ZIP"), "/measurements/osw/ambiguity_factor"),
        # "item_format": "attribute_element_to_flag_variable",
        (lazy_fixture("S1_IW_OCN_ZIP"), "/conditions/osw/polarisation"),

        # "item_format": "attribute_element_to_flag_variable", "netcdf"
        (lazy_fixture("S1_SM_OCN_ZIP"), "/coordinates/owi/longitude"),
        (lazy_fixture("S1_SM_OCN_ZIP"), "/conditions/osw/polarisation"),
        (lazy_fixture("S1_WV_OCN_ZIP"), "/coordinates/owi/longitude"),
        (lazy_fixture("S1_WV_OCN_ZIP"), "/conditions/osw/polarisation"),

        # "item_format": "xmlangles",
        (lazy_fixture("S2_MSIL1C_ZIP"), "/conditions/geometry/saa"),
        # # "item_format": "jp2",
        (lazy_fixture("S2_MSIL1C_ZIP"), "/conditions/msk_detfoo_b11"),
        # # "item_format": "xmltp",
        (lazy_fixture("S2_MSIL1C_ZIP"), "/coordinates/angles_grid/x_a"),
        # # "item_format": "grib",
        (lazy_fixture("S2_MSIL1C_ZIP"), "/coordinates/meteo_grid/latitude_meteo"),


        # "item_format": "xmlangles",
        (lazy_fixture("S2_MSIL2A_ZIP"), "/conditions/geometry/saa"),
        # # "item_format": "jp2",
        (lazy_fixture("S2_MSIL2A_ZIP"), "/conditions/msk_detfoo_b11"),
        # # "item_format": "xmltp",
        (lazy_fixture("S2_MSIL2A_ZIP"), "/coordinates/angles_grid/y_a"),
        # # "item_format": "grib",
        (lazy_fixture("S2_MSIL2A_ZIP"), "/coordinates/meteo_grid/latitude_meteo"),


        # "item_format": "netcdf"
        (lazy_fixture("S3_SY_2_SYN_ZIP"), "/coordinates/image_grid/longitude"),
        (lazy_fixture("S3_SY_2_SYN_ZIP"), "/conditions/geometry/saa"),
        (lazy_fixture("S3_SY_2_SYN_ZIP"), "/measurements/olci/sdr_oa01"),
        # "item_format": "netcdf"
        (lazy_fixture("S3_OL_1_EFR_ZIP"), "/coordinates/image_grid/longitude"),
        (lazy_fixture("S3_OL_1_EFR_ZIP"), "/conditions/geometry/oza"),
        (lazy_fixture("S3_OL_1_EFR_ZIP"), "/measurements/orphans/oa21_radiance"),
        # "item_format": "netcdf"
        (lazy_fixture("S3_OL_2_LFR_ZIP"), "/coordinates/image_grid/latitude"),
        (lazy_fixture("S3_OL_2_LFR_ZIP"), "/conditions/geometry/oaa"),
        (lazy_fixture("S3_OL_2_LFR_ZIP"), "/measurements/image/rc681"),
        # "item_format": "netcdf"
        (lazy_fixture("S3_SL_1_RBT_ZIP"), "/coordinates/an/x_an"),
        (lazy_fixture("S3_SL_1_RBT_ZIP"), "/conditions/geometry_tn/sat_azimuth_tn"),
        (lazy_fixture("S3_SL_1_RBT_ZIP"), "/measurements/an/s1_radiance_an"),
        # "item_format": "netcdf"
        (lazy_fixture("S3_SL_2_LST_ZIP"), "/coordinates/in/latitude_in"),
        (lazy_fixture("S3_SL_2_LST_ZIP"), "/conditions/orphan/elevation_orphan_in"),
        (lazy_fixture("S3_SL_2_LST_ZIP"), "/measurements/in/LST"),

        # "item_format": "netcdf"
        (lazy_fixture("S3_SR_1_SRA_ZIP"), "/coordinates/attitude/plrm/alt"),
        (lazy_fixture("S3_SR_1_SRA_ZIP"), "/measurements/plmr/agc_c"),
        (lazy_fixture("S3_SR_1_SRA_ZIP"), "/quality/sar_ku/beam_form"),
        # see issues #84, #85
        # "item_format": "netcdf"
        # (lazy_fixture("S3_SR_2_LAN_ZIP"), "/coordinates/attitude/c/alt_20"),
        # (lazy_fixture("S3_SR_2_LAN_ZIP"), "/measurements/geophysical/inv_bar_cor_01"),
        # (lazy_fixture("S3_SR_2_LAN_ZIP"), "/quality/l1b/ku/oper_instr_20"),
        # fmt: on
    ],
)
def test_read_product(dask_client_all, input_path, key_path):
    store = EOSafeStore(input_path)
    product = EOProduct("my_product", storage=store)
    product.open()
    eoval = product[key_path]
    assert isinstance(eoval, EOObject)
    assert isinstance(product.attrs, dict)
    product.store.close()
    del product


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.parametrize(
    "input_path",
    [
        lazy_fixture("S1_L1"),
        # see issues #84, #85
        # lazy_fixture("S3_SR_2_LAN_ZIP"),
        lazy_fixture("S3_SR_1_SRA_ZIP"),
        lazy_fixture("S3_OL_1_EFR_ZIP"),
        lazy_fixture("S3_OL_2_LFR_ZIP"),
        lazy_fixture("S3_SL_1_RBT_ZIP"),
        lazy_fixture("S3_SL_2_LST_ZIP"),
        lazy_fixture("S3_SY_2_SYN_ZIP"),
        # not working 04.07
        lazy_fixture("S2_MSIL2A_ZIP"),
        lazy_fixture("S2_MSIL1C_ZIP"),
        lazy_fixture("S2_MSIL1C"),
        lazy_fixture("S1_IW_OCN_ZIP"),
        lazy_fixture("S1_SM_OCN_ZIP"),
        lazy_fixture("S1_WV_OCN_ZIP"),
    ],
)
def test_load_product(dask_client_all, input_path):
    store = EOSafeStore(input_path)
    product = EOProduct("my_product", storage=store)
    product.open()
    assert isinstance(product.attrs, dict)
    product.load()
    assert len(product._groups) > 0
    assert isinstance(product.attrs, dict)
    product.store.close()
    del product


@pytest.fixture
def safe_mapping(EMBEDED_TEST_DATA_FOLDER):
    return os.path.join(EMBEDED_TEST_DATA_FOLDER, "test_safe_mapping.json")


@pytest.mark.need_files
@pytest.mark.unit
@pytest.mark.parametrize(
    "input_path, mapping_filename, output_extension, output_store, max_optional_miss, target_kwargs",
    [
        (
            lazy_fixture("TEST_PRODUCT"),
            lazy_fixture("safe_mapping"),
            ".zarr",
            EOZarrStore,
            1,
            {"delayed_writing": False},
        ),
        (lazy_fixture("TEST_PRODUCT_ZIP"), lazy_fixture("safe_mapping"), ".zarr", EOZarrStore, 1, {}),
    ],
)
def test_convert_test_mapping(
    dask_client_all,
    input_path: str,
    mapping_filename: str,
    output_extension: str,
    output_store: type[EOProductStore],
    max_optional_miss: int,
    target_kwargs: dict[str, Any],
    OUTPUT_DIR: str,
):
    mapping_factory = EOMappingFactory(False)
    mapping_factory.register_mapping(mapping_filename)
    impl_test_convert_safe_mapping(
        input_path,
        mapping_filename,
        output_extension,
        output_store,
        max_optional_miss,
        OUTPUT_DIR,
        mapping_factory=mapping_factory,
        target_kwargs=target_kwargs,
    )


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.parametrize(
    "input_path, mapping_filename, output_extension, output_store, max_optional_miss, target_kwargs",
    [
        # fmt: on
        # Target: convert safe to zarr for all level , netcdf (for L1/L2 ), cog(for L1/L2 )
        # S1 (L0 / L1 / OCN L2), S2 L1C / L2, S3 (L0, OLCI L1/L2, SLSTR L1/L2, SRAL L1/L2 , SYN L2 )
        # ####################### S1 product type conversions ########################
        # ---> S1/Level 0 - tests
        # tested with manual conversion test function (next)
        # (lazy_fixture("S1_L0"), lazy_fixture("S1_L0_MAPPING"), ".zarr", EOZarrStore, 0,),
        # ---> S1/Level 1 - tests
        # S1_L1 - UNZIP Format -  product type conversions
        # (lazy_fixture("S1_L1"), lazy_fixture("S1_L1_MAPPING"), ".SAFE", EOSafeStore, 62, {}),
        (lazy_fixture("S1_L1_ZIP"), lazy_fixture("S1_L1_MAPPING"), ".zarr", EOZarrStore, 62, {}),
        (lazy_fixture("S1_L1"), lazy_fixture("S1_L1_MAPPING"), ".zarr", EOZarrStore, 62, {}),
        # (lazy_fixture("S1_L1"), lazy_fixture("S1_L1_MAPPING"), ".cog", EOCogStore, 62, {}),
        # (lazy_fixture("S1_L1"), lazy_fixture("S1_L1_MAPPING"), ".nc", EONetCDFStore, 62, {}),
        # S1_L1 - ZIP Format -  product type conversions
        # (lazy_fixture("S1_L1_ZIP"), lazy_fixture("S1_L1_MAPPING"), ".SAFE", EOSafeStore, 62, {}),
        # (lazy_fixture("S1_L1_ZIP"), lazy_fixture("S1_L1_MAPPING"), ".zarr", EOZarrStore, 62, {}),
        # (lazy_fixture("S1_L1_ZIP"), lazy_fixture("S1_L1_MAPPING"), ".cog", EOCogStore, 62, {}),
        # (lazy_fixture("S1_L1_ZIP"), lazy_fixture("S1_L1_MAPPING"), ".nc", EONetCDFStore, 62, {}),
        # ---> S1/Level 2 - tests
        # not working 04.07 -> SEE ISSUE #71
        # (lazy_fixture("S1_IW_OCN_ZIP"), lazy_fixture("S1_IW_OCN_MAPPING"), ".SAFE", EOSafeStore, 0),
        (
            lazy_fixture("S1_IW_OCN_ZIP"),
            lazy_fixture("S1_IW_OCN_MAPPING"),
            ".zarr",
            EOZarrStore,
            0,
            {"delayed_writing": False},
        ),
        (lazy_fixture("S1_IW_OCN_ZIP"), lazy_fixture("S1_IW_OCN_MAPPING"), ".cog", EOCogStore, 0, {}),
        (lazy_fixture("S1_IW_OCN_ZIP"), lazy_fixture("S1_IW_OCN_MAPPING"), ".nc", EONetCDFStore, 0, {}),
        # (lazy_fixture("S1_SM_OCN_ZIP"), lazy_fixture("S1_SM_OCN_MAPPING"), ".SAFE", EOSafeStore, 0),
        (
            lazy_fixture("S1_SM_OCN_ZIP"),
            lazy_fixture("S1_SM_OCN_MAPPING"),
            ".zarr",
            EOZarrStore,
            0,
            {"delayed_writing": False},
        ),
        (lazy_fixture("S1_SM_OCN_ZIP"), lazy_fixture("S1_SM_OCN_MAPPING"), ".cog", EOCogStore, 0, {}),
        (lazy_fixture("S1_SM_OCN_ZIP"), lazy_fixture("S1_SM_OCN_MAPPING"), ".nc", EONetCDFStore, 0, {}),
        # (lazy_fixture("S1_WV_OCN_ZIP"), lazy_fixture("S1_WV_OCN_MAPPING"), ".SAFE", EOSafeStore, 0),
        (
            lazy_fixture("S1_WV_OCN_ZIP"),
            lazy_fixture("S1_WV_OCN_MAPPING"),
            ".zarr",
            EOZarrStore,
            0,
            {"delayed_writing": False},
        ),
        (lazy_fixture("S1_WV_OCN_ZIP"), lazy_fixture("S1_WV_OCN_MAPPING"), ".cog", EOCogStore, 0, {}),
        (lazy_fixture("S1_WV_OCN_ZIP"), lazy_fixture("S1_WV_OCN_MAPPING"), ".nc", EONetCDFStore, 0, {}),
        # ####################### S2 product type conversions ########################
        # ---> S2/Level 0 - tests
        # Current mapping not match product format in the test
        #      data: S2A_OPER_PRD_MSIL0P_PDMC_20220803T144026_R123_V20220803T113642_20220803T113704.SAFE
        # (lazy_fixture("S2_L0"), lazy_fixture("S2_L0_MAPPING"), ".zarr", EOZarrStore, 0, {"delayed_writing": False}),
        # ---> S2/Level 1 - tests
        # not working 04.07 -> SEE ISSUE #76
        # S2_MSIL1C - UNZIP Format -  product type conversions
        # (lazy_fixture("S2_MSIL1C"), lazy_fixture("S2_MSIL1C_MAPPING"), ".SAFE", EOSafeStore, 156),
        (
            lazy_fixture("S2_MSIL1C"),
            lazy_fixture("S2_MSIL1C_MAPPING"),
            ".zarr",
            EOZarrStore,
            156,
            {"delayed_writing": True},
        ),
        (lazy_fixture("S2_MSIL1C"), lazy_fixture("S2_MSIL1C_MAPPING"), ".cog", EOCogStore, 156, {}),
        (lazy_fixture("S2_MSIL1C"), lazy_fixture("S2_MSIL1C_MAPPING"), ".nc", EONetCDFStore, 156, {}),
        # # S2_MSIL1C - ZIP Format - product type conversions
        # Not working -> see issue #76
        # (lazy_fixture("S2_MSIL1C_ZIP"), lazy_fixture("S2_MSIL1C_MAPPING"), ".SAFE", EOSafeStore, 156),
        (
            lazy_fixture("S2_MSIL1C_ZIP"),
            lazy_fixture("S2_MSIL1C_MAPPING"),
            ".zarr",
            EOZarrStore,
            156,
            {"delayed_writing": True},
        ),
        (lazy_fixture("S2_MSIL1C_ZIP"), lazy_fixture("S2_MSIL1C_MAPPING"), ".cog", EOCogStore, 156, {}),
        (lazy_fixture("S2_MSIL1C_ZIP"), lazy_fixture("S2_MSIL1C_MAPPING"), ".nc", EONetCDFStore, 156, {}),
        # ---> S2/Level 2 - tests -> MAPPING not available
        # S2_MSIL2A - ZIP Format - product type conversions
        # Not working -> see issue #82
        # (lazy_fixture("S2_MSIL2A_ZIP"), lazy_fixture("S2_MSIL2A_MAPPING"), ".SAFE", EOSafeStore, 52,),
        (
            lazy_fixture("S2_MSIL2A_ZIP"),
            lazy_fixture("S2_MSIL2A_MAPPING"),
            ".zarr",
            EOZarrStore,
            52,
            {"delayed_writing": True},
        ),
        (lazy_fixture("S2_MSIL2A_ZIP"), lazy_fixture("S2_MSIL2A_MAPPING"), ".cog", EOCogStore, 0, {}),
        (lazy_fixture("S2_MSIL2A_ZIP"), lazy_fixture("S2_MSIL2A_MAPPING"), ".nc", EONetCDFStore, 0, {}),
        # ####################### S3 product type conversions ########################
        # ---> S3/Level 0 - tests
        (lazy_fixture("S3_L0_ZIP"), lazy_fixture("S3_L0_MAPPING"), ".zarr", EOZarrStore, 0, {"delayed_writing": False}),
        # ---> S3/Level 1/2 - tests
        # S3_OL_1 product type conversions
        # (lazy_fixture("S3_OL_1_EFR_ZIP"), lazy_fixture("S3_OL_1_EFR_MAPPING"), ".SEN3", EOSafeStore, 1),
        (
            lazy_fixture("S3_OL_1_EFR_ZIP"),
            lazy_fixture("S3_OL_1_EFR_MAPPING"),
            ".zarr",
            EOZarrStore,
            1,
            {"delayed_writing": False},
        ),
        (lazy_fixture("S3_OL_1_EFR_ZIP"), lazy_fixture("S3_OL_1_EFR_MAPPING"), ".cog", EOCogStore, 1, {}),
        (lazy_fixture("S3_OL_1_EFR_ZIP"), lazy_fixture("S3_OL_1_EFR_MAPPING"), ".nc", EONetCDFStore, 1, {}),
        # # S3_OL_2 product type conversions
        # (lazy_fixture("S3_OL_2_LFR_ZIP"), lazy_fixture("S3_OL_2_LFR_MAPPING"), ".SEN3", EOSafeStore, 0),
        (
            lazy_fixture("S3_OL_2_LFR_ZIP"),
            lazy_fixture("S3_OL_2_LFR_MAPPING"),
            ".zarr",
            EOZarrStore,
            0,
            {"delayed_writing": False},
        ),
        (lazy_fixture("S3_OL_2_LFR_ZIP"), lazy_fixture("S3_OL_2_LFR_MAPPING"), ".cog", EOCogStore, 0, {}),
        (lazy_fixture("S3_OL_2_LFR_ZIP"), lazy_fixture("S3_OL_2_LFR_MAPPING"), ".nc", EONetCDFStore, 0, {}),
        # S3_SL_1_RBT product type conversions
        # (lazy_fixture("S3_SL_1_RBT_ZIP"), lazy_fixture("S3_SL_1_RBT_MAPPING"), ".SEN3", EOSafeStore, 0),
        (
            lazy_fixture("S3_SL_1_RBT_ZIP"),
            lazy_fixture("S3_SL_1_RBT_MAPPING"),
            ".zarr",
            EOZarrStore,
            0,
            {"delayed_writing": True},
        ),
        (lazy_fixture("S3_SL_1_RBT_ZIP"), lazy_fixture("S3_SL_1_RBT_MAPPING"), ".cog", EOCogStore, 0, {}),
        (lazy_fixture("S3_SL_1_RBT_ZIP"), lazy_fixture("S3_SL_1_RBT_MAPPING"), ".nc", EONetCDFStore, 0, {}),
        # S3_SL_2_LST product type conversions
        # (lazy_fixture("S3_SL_2_LST_ZIP"), lazy_fixture("S3_SL_2_LST_MAPPING"), ".SEN3", EOSafeStore, 0),
        (
            lazy_fixture("S3_SL_2_LST_ZIP"),
            lazy_fixture("S3_SL_2_LST_MAPPING"),
            ".zarr",
            EOZarrStore,
            0,
            {"delayed_writing": True},
        ),
        (lazy_fixture("S3_SL_2_LST_ZIP"), lazy_fixture("S3_SL_2_LST_MAPPING"), ".cog", EOCogStore, 0, {}),
        (lazy_fixture("S3_SL_2_LST_ZIP"), lazy_fixture("S3_SL_2_LST_MAPPING"), ".nc", EONetCDFStore, 0, {}),
        # NOT WORKING -> SEE ISSUE 70
        # S3_SY_2_SYN product type conversions
        # (lazy_fixture("S3_SY_2_SYN_ZIP"), lazy_fixture("S3_SY_2_SYN_MAPPING"), ".SEN3", EOSafeStore, 0),
        (
            lazy_fixture("S3_SY_2_SYN_ZIP"),
            lazy_fixture("S3_SY_2_SYN_MAPPING"),
            ".zarr",
            EOZarrStore,
            0,
            {"delayed_writing": True},
        ),
        (lazy_fixture("S3_SY_2_SYN_ZIP"), lazy_fixture("S3_SY_2_SYN_MAPPING"), ".cog", EOCogStore, 0, {}),
        (lazy_fixture("S3_SY_2_SYN_ZIP"), lazy_fixture("S3_SY_2_SYN_MAPPING"), ".nc", EONetCDFStore, 0, {}),
        # S3_SR_1_SRA product type conversions -> MAPPING NOT AVAILABLE
        # (lazy_fixture("S3_SR_1_SRA_ZIP"), lazy_fixture("S3_SR_1_SRA_MAPPING"), ".SEN3", EOSafeStore, 0,),
        (
            lazy_fixture("S3_SR_1_SRA_ZIP"),
            lazy_fixture("S3_SR_1_SRA_MAPPING"),
            ".zarr",
            EOZarrStore,
            0,
            {"delayed_writing": False},
        ),
        (lazy_fixture("S3_SR_1_SRA_ZIP"), lazy_fixture("S3_SR_1_SRA_MAPPING"), ".cog", EOCogStore, 0, {}),
        (lazy_fixture("S3_SR_1_SRA_ZIP"), lazy_fixture("S3_SR_1_SRA_MAPPING"), ".nc", EONetCDFStore, 0, {}),
        # S3_SR_2_LAN product type conversions
        # Not working -> #84, #85
        # (lazy_fixture("S3_SR_2_LAN_ZIP"), lazy_fixture("S3_SR_2_LAN_MAPPING"), ".SEN3", EOSafeStore, 1,),
        # (lazy_fixture("S3_SR_2_LAN_ZIP"), lazy_fixture("S3_SR_2_LAN_MAPPING"), ".zarr", EOZarrStore, 1),
        # (lazy_fixture("S3_SR_2_LAN_ZIP"), lazy_fixture("S3_SR_2_LAN_MAPPING"), ".cog", EOCogStore, 1,),
        # (lazy_fixture("S3_SR_2_LAN_ZIP"), lazy_fixture("S3_SR_2_LAN_MAPPING"), ".nc", EONetCDFStore, 1,),
        # TODO: ?? OL_1_ERR, OL_2_LRR,
        # not neccesary for project : S3_SY_2_V10, S3_SY_2_VGP, S3_SY_2_VG1, S3_SY_2_AOD
        # fmt: on
    ],
)
def test_convert_safe_mapping(
    client,  # dask client
    input_path: str,
    mapping_filename: str,
    output_extension: str,
    output_store: type[EOProductStore],
    max_optional_miss: int,
    target_kwargs: dict,
    OUTPUT_DIR: str,
):
    impl_test_convert_safe_mapping(
        input_path,
        mapping_filename,
        output_extension,
        output_store,
        max_optional_miss,
        OUTPUT_DIR,
        target_kwargs=target_kwargs,
    )


def impl_test_convert_safe_mapping(
    input_path: str,
    mapping_filename: str,
    output_extension: str,
    output_store: type[EOProductStore],
    max_optional_miss: int,
    OUTPUT_DIR: str,
    target_kwargs: dict = {},
    mapping_factory=None,
):

    read_only_format = ("xmlmetadata",)
    source_store = EOSafeStore(input_path, mapping_factory=mapping_factory)
    output_name = os.path.basename(input_path)
    # switch extension of output_name
    output_name, _ = os.path.splitext(output_name)
    output_name += output_extension
    target_store = output_store(os.path.join(OUTPUT_DIR, output_name))
    convert(source_store, target_store, target_kwargs=target_kwargs)
    source_product = EOProduct("", storage=source_store, mapping_factory=mapping_factory)
    target_product = EOProduct("", storage=target_store, mapping_factory=mapping_factory)

    with open(mapping_filename) as f:
        mappin_data = json.load(f)
    optional_miss = 0
    with (open_store(source_product), open_store(target_product)):
        assert source_product.product_type == mappin_data["recognition"]["product_type"]
        assert target_product.product_type == mappin_data["recognition"]["product_type"]

        for item in mappin_data["data_mapping"]:
            # TODO: should be removed after that misc was removed from mappings
            if item["item_format"] == "misc":
                continue
            data_path = item["target_path"]
            if data_path not in ["", "/"]:
                try:
                    source_object = source_product[data_path]
                except KeyError as error:
                    if not item.get("is_optional", False):
                        raise error
                    optional_miss += 1
                    continue
                target_object = target_product[data_path]
            else:
                source_object = source_product
                target_object = target_product
            assert type(source_object) == type(target_object)

            if output_store != EOSafeStore or item["item_format"] not in read_only_format:
                # 1.Not testing top level attributes
                # 2.See Cog store issue #69 blocked by issue #29
                if (
                    item["item_format"] != "xmlmetadata"
                ):  # and item["short_name"] != "vaa"  and item["short_name"] != "vza":
                    assert_eoobject_equal(source_object, target_object)
    assert max_optional_miss >= optional_miss
    del source_product
    del target_product


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.parametrize(
    "input_path, mapping_filename, output_extension, output_store, max_optional_miss",
    [
        # fmt: off
        (lazy_fixture("S1_L0"), lazy_fixture("S1_L0_MAPPING"), ".zarr", EOZarrStore, 116),
        (lazy_fixture("S1_L1_ZIP"), lazy_fixture("S1_L1_MAPPING"), ".zarr", EOZarrStore, 116),
        # (lazy_fixture("S2_L0"), lazy_fixture("S2_L0_MAPPING"), ".zarr", EOZarrStore, 0,),
        (lazy_fixture("S3_L0"), lazy_fixture("S3_L0_MAPPING"), ".zarr", EOZarrStore, 0),
        # fmt: on
    ],
)
def test_compare_products(
    client,  # dask client
    input_path: str,
    mapping_filename: str,
    output_extension: str,
    output_store: type[EOProductStore],
    max_optional_miss: int,
    OUTPUT_DIR: str,
    mapping_factory=None,
):
    from .utils import TEST_DATA_PATH

    read_only_format = ("xmlmetadata",)
    source_store = EOSafeStore(input_path, mapping_factory=mapping_factory)
    output_name = os.path.basename(input_path)
    # switch extension of output_name
    output_name, _ = os.path.splitext(output_name)
    output_name += output_extension
    output_name = os.path.join(TEST_DATA_PATH, output_name)
    assert os.path.exists(output_name)
    target_store = output_store(output_name)

    source_product = EOProduct("", storage=source_store, mapping_factory=mapping_factory)
    target_product = EOProduct("", storage=target_store, mapping_factory=mapping_factory)

    with open(mapping_filename) as f:
        mappin_data = json.load(f)
    optional_miss = 0
    with (open_store(source_product), open_store(target_product)):
        assert source_product.product_type == mappin_data["recognition"]["product_type"]
        assert target_product.product_type == mappin_data["recognition"]["product_type"]

        for item in mappin_data["data_mapping"]:
            # TODO: should be removed after that misc was removed from mappings
            if item["item_format"] == "misc":
                continue
            data_path = item["target_path"]
            if data_path not in ["", "/"]:
                try:
                    source_object = source_product[data_path]
                except KeyError as error:
                    if not item.get("is_optional", False):
                        raise error
                    optional_miss += 1
                    continue
                target_object = target_product[data_path]
            else:
                source_object = source_product
                target_object = target_product
            assert type(source_object) == type(target_object)

            if output_store != EOSafeStore or item["item_format"] not in read_only_format:
                # 1.Not testing top level attributes
                # 2.See Cog store issue #69 blocked by issue #29
                if item["item_format"] != "xmlmetadata":
                    assert_eoobject_equal(source_object, target_object)
    assert max_optional_miss >= optional_miss


@pytest.mark.unit
@pytest.mark.parametrize(
    "mapping_filename",
    [
        lazy_fixture("S1_L1_MAPPING"),
        lazy_fixture("S1_IW_OCN_MAPPING"),
        lazy_fixture("S1_WV_OCN_MAPPING"),
        lazy_fixture("S1_SM_OCN_MAPPING"),
        lazy_fixture("S2_MSIL1C_MAPPING"),
        lazy_fixture("S2_MSIL2A_MAPPING"),
        lazy_fixture("S3_OL_1_EFR_MAPPING"),
        lazy_fixture("S3_OL_1_EFR_MAPPING"),
        lazy_fixture("S3_OL_2_LFR_MAPPING"),
        lazy_fixture("S3_SL_1_RBT_MAPPING"),
        lazy_fixture("S3_SL_2_LST_MAPPING"),
        lazy_fixture("S3_SY_2_SYN_MAPPING"),
        lazy_fixture("S3_SR_1_SRA_MAPPING"),
        lazy_fixture("S3_SR_2_LAN_MAPPING"),
    ],
)
def test_short_name_conflict(mapping_filename):
    short_names_dict = dict()
    with open(mapping_filename) as f:
        mapping_json = json.load(f)
        for mapping in mapping_json["data_mapping"]:
            if "short_name" not in mapping:
                continue
            assert "target_path" in mapping
            short_name = mapping["short_name"]
            if mapping["short_name"] in short_names_dict:
                assert mapping["target_path"] == short_names_dict[short_name]
            else:
                short_names_dict[short_name] = mapping["target_path"]
