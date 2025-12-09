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
import json
import os
from typing import Any

import pytest
from pytest_lazyfixture import lazy_fixture
from xarray import DataTree

from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.store.abstract import EOAbstractDataTreeStore
from eopf.store.datatree_safe import EODataTreeSafeStore
from eopf.store.datatree_store import EODataTreeStore
from eopf.store.mapping_manager import (
    EOPFAbstractMappingManager,
    EOPFMappingManager,
)
from tests.utils import assert_eoobject_equal

##########################################################################################
# run specific test using keyword search feature of pytest, with logical expresions, ex:
# python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping -k "S2 and zarr"
##########################################################################################


@pytest.fixture
def safe_mapping(EMBEDED_TEST_DATA_FOLDER):
    return os.path.join(EMBEDED_TEST_DATA_FOLDER, "test_safe_mapping.json")


@pytest.mark.unit
@pytest.mark.parametrize(
    "mapping_filename",
    [
        lazy_fixture("S01SIWGRD_MAPPING"),
        lazy_fixture("S01SIWOCN_MAPPING"),
        lazy_fixture("S01SSMOCN_MAPPING"),
        lazy_fixture("S02MSIL1C_MAPPING"),
        lazy_fixture("S02MSIL2A_PSD14_MAPPING"),
        lazy_fixture("S02MSIL2A_PSD15_MAPPING"),
        lazy_fixture("S03OLCEFR_MAPPING"),
        lazy_fixture("S03OLCEFR_MAPPING"),
        lazy_fixture("S03OLCLFR_MAPPING"),
        lazy_fixture("S03SLSRBT_MAPPING"),
        lazy_fixture("S3SLSFRP_MAPPING"),
        lazy_fixture("S03SLSLST_MAPPING"),
        lazy_fixture("S03SYNSDR_MAPPING"),
        lazy_fixture("S03ALTL1A_MAPPING"),
        lazy_fixture("S03ALTL2H_MAPPING"),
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


"""
Integration tests
"""


@pytest.mark.need_files
@pytest.mark.integration
@pytest.mark.parametrize(
    "input_path, product_type, mapping_manager, input_store, output_store, max_optional_miss, source_store_kwargs, target_store_kwargs",  # noqa: E501
    [
        (lazy_fixture("TEST_PRODUCT"), "S03OLCEFR", EOPFMappingManager, EODataTreeSafeStore, EODataTreeStore, 70, {}, {}),
    ],
)
def test_convert_test_mapping(
    dask_context,
    input_path: str,
    product_type: str,
    mapping_manager: type[EOPFAbstractMappingManager],
    input_store: type[EOAbstractDataTreeStore],
    output_store: type[EOAbstractDataTreeStore],
    max_optional_miss: int,
    source_store_kwargs: dict[str, Any],
    target_store_kwargs: dict[str, Any],
    OUTPUT_DIR: str,
):
    with dask_context:
        # read source product
        source_store = input_store(input_path, **source_store_kwargs)
        source_store.open(mode=OpeningMode.OPEN, **source_store_kwargs)
        eop_source = source_store.load()
        source_store.close()

        # write source product to using target store
        target_write_store = output_store(OUTPUT_DIR)
        target_write_store.open(OpeningMode.CREATE)
        target_write_store.write("test_convert_test_mapping",eop_source)
        target_write_store.close()

        # read what was written by the the target store
        written_product_name = "test_convert_test_mapping" + output_store.EXTENSION
        written_product_path = AnyPath.cast(OUTPUT_DIR) / written_product_name
        target_read_store = output_store(written_product_path, **target_store_kwargs)
        target_read_store.open(OpeningMode.OPEN, **target_store_kwargs)
        eop_target = target_read_store.load()
        target_read_store.close()

        mapping = mapping_manager().get_map(AnyPath(input_path), product_type)
        assert compare_values_in_stores(mapping, eop_source, eop_target, max_optional_miss, True, True)


# @pytest.mark.need_files
# @pytest.mark.integration
# @pytest.mark.parametrize(
#     "input_path, key_paths",
#     [
#         # fmt: off
#         # At least One test per each product type and accessor used in the mapping file

#         # "item_format": "xmlmultisource",
#         (lazy_fixture("S1_L1_GRD_ZIP"), ["/coordinates/images/polarisation"]),

#         # "item_format": "netcdf"
#         (lazy_fixture("S1_IW_OCN_ZIP"), ["/measurements/osw/ambiguity_factor"]),

#         # "item_format": "attribute_element_to_flag_variable", "netcdf"
#         (lazy_fixture("S1_SM_OCN_ZIP"), ["/coordinates/owi_longitude"]),

#         # "item_format": "xmlangles",
#         (
#             lazy_fixture("S2_MSIL1C_ZIP"), [
#                 "/conditions/geometry/saa", "/conditions/msk_detfoo_b11",
#                 "/coordinates/angles_grid/x_a" , "/coordinates/meteo_grid/latitude_meteo",
#             ],
#         ),

#         # "item_format": "xmlangles",
#         (
#             lazy_fixture("S2_MSIL2A_ZIP"), [
#                 "/conditions/geometry/saa", "/conditions/msk_detfoo_b11" ,
#                 "/coordinates/angles_grid/y_a" , "/coordinates/meteo_grid/latitude_meteo",
#             ],
#         ),


#         # "item_format": "netcdf"
#         (
#             lazy_fixture("S3_SY_2_SYN_ZIP"), [
#                 "/coordinates/image_grid/longitude",
#                 "/conditions/geometry/saa" , "/measurements/olci/sdr_oa01",
#             ],
#         ),
#         # "item_format": "netcdf"
#         (
#             lazy_fixture("S3_OL_1_ZIP"), [
#                 "/coordinates/image_grid/longitude" , "/conditions/geometry/oza" ,
#                 "/measurements/orphans/orphan_21_radiance",
#             ],
#         ),
#         # "item_format": "netcdf"
#         (
#             lazy_fixture("S3_OL_2_ZIP"), [
#                 "/coordinates/image_grid/latitude" , "/conditions/geometry/oaa" ,
#                 "/measurements/rc681",
#             ],
#         ),
#         # "item_format": "netcdf"
#         (
#             lazy_fixture("S3_SL_1_RBT_ZIP"), [
#                 "/coordinates/x_an" , "/conditions/geometry_tn/sat_azimuth_tn" ,
#                 "/measurements/anadir/s1_radiance_an",
#             ],
#         ),
#         # "item_format": "netcdf"
#         (
#             lazy_fixture("S3SLSFRP_ZIP"), [
#                 "/coordinates/latitude_in" , "/conditions/elevation_orphan_in" ,
#             ],
#         ),
#         # "item_format": "netcdf"
#         (
#             lazy_fixture("S3_SL_2_LST_ZIP"), [
#                 "/coordinates/latitude_in" , "/conditions/orphan/elevation_orphan_in" ,
#                 "/measurements/lst_inadir",
#             ],
#         ),
#         # "item_format": "netcdf"
#         (
#             lazy_fixture("S3_SR_1_SRA_ZIP"), [
#                 "/conditions/geometry/plrm/alt", "/measurements/plmr/agc_c",
#                 "/quality/beam_form_sar_ku",
#             ],
#         ),
#         # "item_format": "netcdf"
#         (
#             lazy_fixture("S3_SR_2_LAN_HY_ZIP"), [
#                 "/coordinates/location/lat_01", "/measurements/tracker/c/agc_20",
#                 "/quality/l1b/c/acq_stat_20",
#             ],
#         ),
#         # fmt: on
#     ],
# )
# def test_read_product(dask_context, input_path, key_paths):
#     product = EOSafeStore(url=input_path).open().load("my_product")
#     assert isinstance(product.attrs, dict)
#     for key_path in key_paths:
#         eoval = product[key_path]
#         assert isinstance(eoval, EOObject)
#     product.store.close()
#     del product


# @pytest.mark.need_files
# @pytest.mark.integration
# @pytest.mark.parametrize(
#     "input_path",
#     [
#         lazy_fixture("S1_L0_IW"),
#         lazy_fixture("S1_L0_EW"),
#         lazy_fixture("S1_L0_SM"),
#         lazy_fixture("S1_L0_WV"),
#         lazy_fixture("S1_L1_GRD_ZIP"),
#         lazy_fixture("S1_L1_SLC_ZIP"),
#         # lazy_fixture("S1_L2_OCN_IW_ZIP"),
#         # lazy_fixture("S1_L2_OCN_SM_ZIP"),
#         lazy_fixture("S3_SR_1_SRA_ZIP"),
#         lazy_fixture("S3_SR_2_LAN_HY_ZIP"),
#         lazy_fixture("S3_OL_1_ZIP"),
#         lazy_fixture("S3_OL_2_ZIP"),
#         lazy_fixture("S3_SL_1_RBT_ZIP"),
#         lazy_fixture("S3SLSFRP_ZIP"),
#         lazy_fixture("S3_SL_2_LST_ZIP"),
#         lazy_fixture("S3_SY_2_SYN_ZIP"),
#         lazy_fixture("S2_MSIL2A_ZIP"),
#         lazy_fixture("S2_MSIL1C_ZIP"),
#         lazy_fixture("S2_MSIL1C"),
#         lazy_fixture("S1_IW_OCN_ZIP"),
#         lazy_fixture("S1_SM_OCN_ZIP"),
#     ],
# )
# def test_load_product(dask_context, input_path):
#     product = EOSafeStore(url=input_path).open().load("my_product")
#     product.open()
#     assert isinstance(product.attrs, dict)
#     product.load()
#     assert len(product._groups) > 0
#     assert isinstance(product.attrs, dict)
#     product.store.close()
#     del product


# @pytest.mark.need_files
# @pytest.mark.integration
# @pytest.mark.parametrize(
#     "input_path, mapping_filename, output_extension, output_store, max_optional_miss, target_kwargs",
#     [
#         # fmt: off
#         # Target: convert safe to zarr for all level , netcdf (for L1/L2 ), cog(for L1/L2 )
#         # S1 (L0 / L1 / OCN L2), S2 L1C / L2, S3 (L0, OLCI L1/L2, SLSTR L1/L2, SRAL L1/L2 , SYN L2 )
#         # ####################### S1 product type conversions ########################
#         # ---> S1/Level 0 and Level 1 - tests
#         # tested with manual conversion test function (next)
#         # (lazy_fixture("S1_L0"), lazy_fixture("S1_L0_MAPPING"), ".zarr", EOZarrStore, 0,),
#         # ---> S1/Level 2 - tests
#         (
#             lazy_fixture("S1_IW_OCN_ZIP"), lazy_fixture("S01SIWOCN_MAPPING"), ".zarr", EOZarrStore, 0,
#             {"delayed_writing": False},
#         ),
#         # (lazy_fixture("S1_IW_OCN_ZIP"), lazy_fixture("S01SIWOCN_MAPPING"), ".nc", EONetCDFStore, 0, {}),

#         (
#             lazy_fixture("S1_SM_OCN_ZIP"), lazy_fixture("S01SSMOCN_MAPPING"), ".zarr", EOZarrStore, 0,
#             {"delayed_writing": False},
#         ),
#         # (lazy_fixture("S1_SM_OCN_ZIP"), lazy_fixture("S01SSMOCN_MAPPING"), ".nc", EONetCDFStore, 0, {}),

#         # ####################### S2 product type conversions ########################
#         # ---> S2/Level 0 - tests
# (lazy_fixture("S2_L0"), lazy_fixture("S02MSIL0__MAPPING"), ".zarr", EOZarrStore, 0, {"delayed_writing": False}),

#         # ---> S2/Level 1 - tests
#         # S2_MSIL1C - UNZIP Format -  product type conversions
#         (
#             lazy_fixture("S2_MSIL1C"), lazy_fixture("S02MSIL1C_MAPPING"), ".zarr", EOZarrStore, 156,
#             {"delayed_writing": True},
#         ),
#         # (lazy_fixture("S2_MSIL1C"), lazy_fixture("S02MSIL1C_MAPPING"), ".nc", EONetCDFStore, 156, {}),
#         # # S2_MSIL1C - ZIP Format - product type conversions
#         (
#             lazy_fixture("S2_MSIL1C_ZIP"), lazy_fixture("S02MSIL1C_MAPPING"), ".zarr", EOZarrStore, 156,
#             {"delayed_writing": True},
#         ),
#         # (lazy_fixture("S2_MSIL1C_ZIP"), lazy_fixture("S02MSIL1C_MAPPING"), ".nc", EONetCDFStore, 156, {}),
#         # ---> S2/Level 2 - tests -> MAPPING not available
#         # S2_MSIL2A - ZIP Format - product type conversions
#         (
#             lazy_fixture("S2_MSIL2A_ZIP"), lazy_fixture("S02MSIL2A_MAPPING"), ".zarr", EOZarrStore, 52,
#             {"delayed_writing": True},
#         ),
#         # (lazy_fixture("S2_MSIL2A_ZIP"), lazy_fixture("S02MSIL2A_MAPPING"), ".nc", EONetCDFStore, 0, {}),
#         # zarr to zip tests
#         (
#             lazy_fixture("S2_MSIL1C_ZARR_ZIP"), lazy_fixture("S02MSIL1C_MAPPING"), ".zarr", EOZarrStore, 156,
#             {"delayed_writing": True},
#         ),

#         # ####################### S3 product type conversions ########################

#         # ---> S3/Level 0 - tests
#         (lazy_fixture("S3_L0_OL_ZIP"), lazy_fixture("S03OLCL0__MAPPING"), ".zarr", EOZarrStore, 0, {"delayed_writing": False}), # noqa
#         (lazy_fixture("S3_L0_SL_ZIP"), lazy_fixture("S03SLSL0__MAPPING"), ".zarr", EOZarrStore, 0, {"delayed_writing": False}), # noqa
#         (lazy_fixture("S3_L0_SR_ZIP"), lazy_fixture("S03SRAL0__MAPPING"), ".zarr", EOZarrStore, 0, {"delayed_writing": False}), # noqa
#         (lazy_fixture("S3_L0_MW_ZIP"), lazy_fixture("S03MWRL0__MAPPING"), ".zarr", EOZarrStore, 0, {"delayed_writing": False}), # noqa

#         # ---> S3/Level 1/2 - tests
#         # S3_OL_1 product type conversions
#         (
#             lazy_fixture("S3OLCERR_ZIP"), lazy_fixture("S03OLCERR_MAPPING"), ".zarr", EOZarrStore, 23,
#             {"delayed_writing": False},
#         ),
#         # (lazy_fixture("S3OLCERR_ZIP"), lazy_fixture("S03OLCERR_MAPPING"), ".nc", EONetCDFStore, 23, {}),
#         (
#             lazy_fixture("S3_OL_1_ZIP"), lazy_fixture("S03OLCEFR_MAPPING"), ".zarr", EOZarrStore, 70,
#             {"delayed_writing": False},
#         ),
#         # (lazy_fixture("S3_OL_1_ZIP"), lazy_fixture("S03OLCEFR_MAPPING"), ".nc", EONetCDFStore, 70, {}),

#         # S3_OL_2 product type conversions
#         (
#             lazy_fixture("S3_OL_2_ZIP"), lazy_fixture("S03OLCLFR_MAPPING"), ".zarr", EOZarrStore, 0,
#             {"delayed_writing": False},
#         ),
#         # (lazy_fixture("S3_OL_2_ZIP"), lazy_fixture("S03OLCLFR_MAPPING"), ".nc", EONetCDFStore, 0, {}),
#         # S3_SL_1_RBT product type conversions
#         (
#             lazy_fixture("S3_SL_1_RBT_ZIP"), lazy_fixture("S03SLSRBT_MAPPING"), ".zarr", EOZarrStore, 0,
#             {"delayed_writing": True},
#         ),
#         # (lazy_fixture("S3_SL_1_RBT_ZIP"), lazy_fixture("S03SLSRBT_MAPPING"), ".nc", EONetCDFStore, 0, {}),
#         # S3SLSFRP product type conversions
#         (
#             lazy_fixture("S3SLSFRP_ZIP"), lazy_fixture("S3SLSFRP_MAPPING"), ".zarr", EOZarrStore, 0,
#             {"delayed_writing": True},
#         ),
#         # (lazy_fixture("S3SLSFRP_ZIP"), lazy_fixture("S3SLSFRP_MAPPING"), ".nc", EONetCDFStore, 0, {}),
#         # S3_SL_2_LST product type conversions
#         (
#             lazy_fixture("S3_SL_2_LST_ZIP"), lazy_fixture("S03SLSLST_MAPPING"), ".zarr", EOZarrStore, 0,
#             {"delayed_writing": True},
#         ),
#         # (lazy_fixture("S3_SL_2_LST_ZIP"), lazy_fixture("S03SLSLST_MAPPING"), ".nc", EONetCDFStore, 0, {}),
#         # S3_SY_2_SYN product type conversions
#         (
#             lazy_fixture("S3_SY_2_SYN_ZIP"), lazy_fixture("S03SYNL2__MAPPING"), ".zarr", EOZarrStore, 0,
#             {"delayed_writing": True},
#         ),
#         # (lazy_fixture("S3_SY_2_SYN_ZIP"), lazy_fixture("S03SYNL2__MAPPING"), ".nc", EONetCDFStore, 0, {}),
#         (
#             lazy_fixture("S3_SR_1_SRA_ZIP"), lazy_fixture("S03ALTL1A_MAPPING"), ".zarr", EOZarrStore, 0,
#             {"delayed_writing": False},
#         ),
#         # (lazy_fixture("S3_SR_1_SRA_ZIP"), lazy_fixture("S03ALTL1A_MAPPING"), ".net", EONetCDFStore, 0, {}),
#         # S3_SR_2_LAN product type conversions
#         # see test_compare products (next)
#         # TODO: ?? OL_1_ERR, OL_2_LRR,
#         # not neccesary for project : S3_SY_2_V10, S3_SY_2_VGP, S3_SY_2_VG1, S3_SY_2_AOD
#         # fmt: on
#     ],
# )
# def test_convert_safe_mapping(
#     dask_context,  # dask client
#     input_path: str,
#     mapping_filename: str,
#     output_extension: str,
#     output_store: type[EOProductStore],
#     max_optional_miss: int,
#     target_kwargs: dict,
#     OUTPUT_DIR: str,
# ):
#     """
#     This test has the purpose of comparing legacy SAFE/SEN3  products with their EOZarr, EOCog,
#     EONetCDF converted counterparts to ensure data consistency on coversion. The test requires only
#     the legacy SAFE/SEN3 product as input, as the conversion will be run inside the test.
#     """
#     impl_test_convert_safe_mapping(
#         input_path,
#         mapping_filename,
#         output_extension,
#         output_store,
#         max_optional_miss,
#         OUTPUT_DIR,
#         target_kwargs=target_kwargs,
#     )


# def impl_test_convert_safe_mapping(
#     input_path: str,
#     mapping_filename: str,
#     output_extension: str,
#     output_store: type[EOProductStore],
#     max_optional_miss: int,
#     OUTPUT_DIR: str,
#     target_kwargs: dict = {},
#     mapping_manager=None,
# ):
#     source_store = EOSafeStore(input_path, mapping_manager=mapping_manager)
#     output_name = os.path.basename(input_path)
#     # switch extension of output_name
#     output_name, _ = os.path.splitext(output_name)
#     output_name += output_extension
#     target_store = output_store(os.path.join(OUTPUT_DIR, output_name))
#     print(os.path.join(OUTPUT_DIR, output_name))
#     convert(source_store, target_store, target_kwargs=target_kwargs)
#     source_product = EOSafeStore(url=input_path, mapping_manager=mapping_manager).open().load("")
#     target_product = (
#         output_store(url=os.path.join(OUTPUT_DIR, output_name), mapping_manager=mapping_manager).open().load("")
#     )

#     compare_values_in_stores(mapping_filename, source_product, target_product, max_optional_miss)


def compare_values_in_stores(
    mappin_data: dict[str, Any],
    source_product: DataTree,
    target_product: DataTree,
    max_optional_miss: int,
    compare_eop_attrs: bool = True,
    check_history: bool = True,
):
    read_only_format = ("xmlmetadata",)
    optional_miss = 0

    for item in mappin_data["data_mapping"]:
        # TODO: should be removed after that misc was removed from mappings
        if item["accessor_id"] == "misc":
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
        assert type(source_object) is type(target_object)

        if target_product != EODataTreeSafeStore or item["accessor_id"] not in read_only_format:
            # 1.Not testing top level attributes
            if item["accessor_id"] != "xmlmetadata":
                assert_eoobject_equal(
                    source_object,
                    target_object,
                    compare_eop_attrs=compare_eop_attrs,
                    check_history=check_history,
                )
    assert max_optional_miss >= optional_miss
    del source_product
    del target_product


# @pytest.mark.need_files
# @pytest.mark.integration
# @pytest.mark.parametrize(
#     "input_path, mapping_filename, output_extension, output_store, max_optional_miss",
#     [
#         # fmt: off
#         (lazy_fixture("S1_L0_IW"), lazy_fixture("S01SIWRAW_MAPPING"), ".zarr", EOZarrStore, 168),
#         (lazy_fixture("S1_L0_EW"), lazy_fixture("S01SEWRAW_MAPPING"), ".zarr", EOZarrStore, 168),
#         (lazy_fixture("S1_L0_SM"), lazy_fixture("S01SSMRAW_MAPPING"), ".zarr", EOZarrStore, 168),
#         # locally this test passes, however it takes too much time to execute
#         # the mapping needs to be optimised
#         (lazy_fixture("S1_L0_WV"), lazy_fixture("S01SWVRAW_MAPPING"), ".zarr", EOZarrStore, 168),
#         (lazy_fixture("S2_L0"), lazy_fixture("S02MSIL0__MAPPING"), ".zarr", EOZarrStore, 0),
#         (lazy_fixture("S3_L0_OL"), lazy_fixture("S03OLCL0__MAPPING"), ".zarr", EOZarrStore, 0),
#         (lazy_fixture("S3_L0_SL"), lazy_fixture("S03SLSL0__MAPPING"), ".zarr", EOZarrStore, 0),
#         (lazy_fixture("S3_L0_SR"), lazy_fixture("S03SRAL0__MAPPING"), ".zarr", EOZarrStore, 0),
#         (lazy_fixture("S3_L0_MW"), lazy_fixture("S03MWRL0__MAPPING"), ".zarr", EOZarrStore, 0),
#         # fmt: on
#     ],
# )
# def test_compare_l0_products(
#     dask_context,  # dask client
#     input_path: str,
#     mapping_filename: str,
#     output_extension: str,
#     output_store: type[EOProductStore],
#     max_optional_miss: int,
#     OUTPUT_DIR: str,
#     mapping_manager=None,
# ):
#     """
#     This test has the purpose of comparing legacy SAFE/SEN3 L0 products with their EOZarr converted
#     counterparts to ensure data consistency on coversion. The test requires that both the legacy and
#     EOZarr products are given as input.
#     """
#     from ..utils import TEST_DATA_PATH

#     output_name = os.path.basename(input_path)
#     # switch extension of output_name
#     if not output_name.startswith("S2"):
#         output_name, _ = os.path.splitext(output_name)
#     output_name += output_extension
#     output_name = os.path.join(TEST_DATA_PATH, output_name)
#     assert os.path.exists(output_name)

#     source_product = EOSafeStore(url=input_path, mapping_manager=mapping_manager).open().load()
#     target_product = output_store(url=output_name, mapping_manager=mapping_manager).open().load()

#     print(f"comparing {input_path} with {output_name}")

#     compare_values_in_stores(mapping_filename, source_product, target_product, max_optional_miss)

#     source_product = None
#     target_product = None


# @pytest.mark.need_files
# @pytest.mark.integration
# @pytest.mark.parametrize(
#     "input_path, mapping_filename, output_extension, output_store, max_optional_miss",
#     [
#         # fmt: off

#         (lazy_fixture("S1_L1_SLC_ZIP"), lazy_fixture("S01SIWSLC_MAPPING"), ".zarr", EOZarrStore, 168),
#         (lazy_fixture("S1_L1_GRD_ZIP"), lazy_fixture("S01SIWGRH_MAPPING"), ".zarr", EOZarrStore, 168),
#         (lazy_fixture("S1_IW_OCN_ZIP"), lazy_fixture("S01SIWOCN_MAPPING"), ".zarr", EOZarrStore, 0),
#         # (lazy_fixture("S1_IW_OCN_ZIP"), lazy_fixture("S01SIWOCN_MAPPING"), ".nc", EONetCDFStore, 0),
#         (lazy_fixture("S1_SM_OCN_ZIP"), lazy_fixture("S01SSMOCN_MAPPING"), ".zarr", EOZarrStore, 0),
#         # (lazy_fixture("S1_SM_OCN_ZIP"), lazy_fixture("S01SSMOCN_MAPPING"), ".nc", EONetCDFStore, 0),
#         (lazy_fixture("S2_MSIL1C_ZIP"), lazy_fixture("S02MSIL1C_MAPPING"), ".zarr", EOZarrStore, 156),
#         # (lazy_fixture("S2_MSIL1C_ZIP"), lazy_fixture("S02MSIL1C_MAPPING"), ".nc", EONetCDFStore, 156),
#         (lazy_fixture("S2_MSIL2A_ZIP"), lazy_fixture("S02MSIL2A_MAPPING"), ".zarr", EOZarrStore, 0),
#         # (lazy_fixture("S2_MSIL2A_ZIP"), lazy_fixture("S02MSIL2A_MAPPING"), ".nc", EONetCDFStore, 0),
#         (lazy_fixture("S3OLCERR_ZIP"), lazy_fixture("S03OLCERR_MAPPING"), ".zarr", EOZarrStore, 23),
#         # (lazy_fixture("S3OLCERR_ZIP"), lazy_fixture("S03OLCERR_MAPPING"), ".nc", EONetCDFStore, 23),
#         (lazy_fixture("S3_OL_1_ZIP"), lazy_fixture("S03OLCEFR_MAPPING"), ".zarr", EOZarrStore, 70),
#         # (lazy_fixture("S3_OL_1_ZIP"), lazy_fixture("S03OLCEFR_MAPPING"), ".nc", EONetCDFStore, 70),
#         (lazy_fixture("S3SLSFRP_ZIP"), lazy_fixture("S3SLSFRP_MAPPING"), ".zarr", EOZarrStore, 0),
#         # (lazy_fixture("S3SLSFRP_ZIP"), lazy_fixture("S3SLSFRP_MAPPING"), ".nc", EONetCDFStore, 0),
#         (lazy_fixture("S3_SL_1_RBT_ZIP"), lazy_fixture("S03SLSRBT_MAPPING"), ".zarr", EOZarrStore, 0),
#         # (lazy_fixture("S3_SL_1_RBT_ZIP"), lazy_fixture("S03SLSRBT_MAPPING"), ".nc", EONetCDFStore, 0),
#         (lazy_fixture("S3_SR_1_SRA_ZIP"), lazy_fixture("S03ALTL1A_MAPPING"), ".zarr", EOZarrStore, 0),
#         # (lazy_fixture("S3_SR_1_SRA_ZIP"), lazy_fixture("S03ALTL1A_MAPPING"), ".nc", EONetCDFStore, 0),
#         (lazy_fixture("S3_OL_2_ZIP"), lazy_fixture("S03OLCLFR_MAPPING"), ".zarr", EOZarrStore, 0),
#         # (lazy_fixture("S3_OL_2_ZIP"), lazy_fixture("S03OLCLFR_MAPPING"), ".nc", EONetCDFStore, 0),
#         (lazy_fixture("S3SLSFRP_ZIP"), lazy_fixture("S3SLSFRP_MAPPING"), ".zarr", EOZarrStore, 0),
#         # (lazy_fixture("S3SLSFRP_ZIP"), lazy_fixture("S3SLSFRP_MAPPING"), ".nc", EONetCDFStore, 0),
#         (lazy_fixture("S3_SL_2_LST_ZIP"), lazy_fixture("S03SLSLST_MAPPING"), ".zarr", EOZarrStore, 0),
#         # (lazy_fixture("S3_SL_2_LST_ZIP"), lazy_fixture("S03SLSLST_MAPPING"), ".nc", EONetCDFStore, 0),
#         (lazy_fixture("S3_SR_2_LAN_HY_ZIP"), lazy_fixture("S03ALTL1A_MAPPING"), ".zarr", EOZarrStore, 0),
#         (lazy_fixture("S3_SR_2_LAN_HY_ZIP"), lazy_fixture("S03ALTL1A_MAPPING"), ".zarr", EOZarrStore, 0),
#         (lazy_fixture("S3_SY_2_SYN_ZIP"), lazy_fixture("S03SYNL2__MAPPING"), ".zarr", EOZarrStore, 0),
#         # (lazy_fixture("S3_SY_2_SYN_ZIP"), lazy_fixture("S03SYNL2__MAPPING"), ".nc", EONetCDFStore, 0),
#         # fmt: on
#     ],
# )
# def test_eop_write(
#     dask_context,  # dask client
#     input_path: str,
#     mapping_filename: str,
#     output_extension: str,
#     output_store: type[EOProductStore],
#     max_optional_miss: int,
#     OUTPUT_DIR: str,
#     mapping_manager=None,
# ):
#     """
#     This test has the purpose of comparing legacy SAFE/SEN3 products with their EOZarr, EONetCDF, EOCog
#     converted counterparts to ensure data consistency on coversion. The test requires that both the legacy and
#     EOZarr, EONetCDF, EOCog products are given as input.
#     """
#     import os

#     output_name = os.path.basename(input_path)
#     # switch extension of output_name
#     output_name, _ = os.path.splitext(output_name)
#     output_name += output_extension
#     output_name = os.path.join(OUTPUT_DIR, output_name)

#     # read an EOProduct and write the product in different stores

#     source_product = EOSafeStore(url=input_path, mapping_manager=mapping_manager).open().load()

#     with output_store(url=output_name).open(mode=OpeningMode.CREATE) as st:
#         st["default"] = source_product

#     # check the product has been written
#     assert os.path.exists(output_name)

#     # compare the values of the products
#     source_product = EOSafeStore(url=input_path, mapping_manager=mapping_manager).open().load()
#     target_product = output_store(url=output_name, mapping_manager=mapping_manager).open().load()

#     compare_values_in_stores(mapping_filename, source_product, target_product, max_optional_miss)

#     # cleanup
#     import shutil

#     if os.path.isfile(output_name):
#         os.remove(output_name)
#     else:
#         shutil.rmtree(output_name)


# @pytest.mark.need_files
# @pytest.mark.integration
# @pytest.mark.parametrize(
#     "input_path, mapping_filename, output_extension, output_store, max_optional_miss",
#     [
#         # fmt: off
#         (lazy_fixture("S1_L1_GRD_ZIP"), lazy_fixture("S01SIWGRH_MAPPING"), ".zarr", EOZarrStore, 168),
#         (lazy_fixture("S1_L1_SLC_ZIP"), lazy_fixture("S01SIWSLC_MAPPING"), ".zarr", EOZarrStore, 168),
#         (lazy_fixture("S1_SM_OCN_ZIP"), lazy_fixture("S01SSMOCN_MAPPING"), ".zip", EOSafeStore, 0),
#         (lazy_fixture("S1_IW_OCN_ZIP"), lazy_fixture("S01SIWOCN_MAPPING"), ".zip", EOSafeStore, 0),
#         (lazy_fixture("S3_SR_2_LAN_HY_ZIP"), lazy_fixture("S03ALTL2H_MAPPING"), ".zarr", EOZarrStore, 0),
#         (lazy_fixture("S3_SR_2_LAN_HY_ZIP"), lazy_fixture("S03ALTL2H_MAPPING"), ".nc", EONetCDFStore, 0),
#         # fmt: on
#     ],
# )
# def test_compare_products(
#     dask_context,  # dask client
#     input_path: str,
#     mapping_filename: str,
#     output_extension: str,
#     output_store: type[EOProductStore],
#     max_optional_miss: int,
#     OUTPUT_DIR: str,
#     mapping_factory=None,
#     compare_eop_attrs: bool = True,
# ):
#     """
#     This test has the purpose of comparing legacy SAFE/SEN3 products with their EOZarr, EONetCDF, EOCog
#     converted counterparts to ensure data consistency on coversion. The test requires that both the legacy and
#     EOZarr, EONetCDF, EOCog products are given as input.
#     """
#     from shutil import rmtree

#     from ..utils import TEST_DATA_PATH

#     output_name = os.path.basename(input_path)
#     # switch extension of output_name
#     output_name, _ = os.path.splitext(output_name)
#     output_name += output_extension
#     output_name = os.path.join(TEST_DATA_PATH, output_name)
#     assert os.path.exists(output_name)
#     source_product = EOProduct("", mapping_factory=mapping_factory).open(storage_driver=EOSafeStore, url=input_path)
#     target_product = EOProduct("", mapping_factory=mapping_factory).open(storage_driver=output_store, url=output_name)

#     compare_values_in_stores(mapping_filename, source_product, target_product, max_optional_miss)

#     if os.path.isdir(output_name):
#         rmtree(output_name)
#     else:
#         os.remove(output_name)


# @pytest.mark.need_files
# @pytest.mark.integration
# @pytest.mark.parametrize(
#     "input_path, mapping_filename, input_store, output_extension, output_store, max_optional_miss, compare_eop_attrs, check_history",  # noqa
#     [
#         # fmt: off
#         (lazy_fixture("S1_L0_IW_ZARR"), lazy_fixture("S01SIWRAW_MAPPING"), EOZarrStore, "_reconvert.SAFE", EOSafeStore, 168, True, False), # noqa
#         (lazy_fixture("S1_L0_EW_ZARR"), lazy_fixture("S01SEWRAW_MAPPING"), EOZarrStore, "_reconvert.SAFE", EOSafeStore, 168, True, False), # noqa
#         (lazy_fixture("S1_L0_SM_ZARR"), lazy_fixture("S01SSMRAW_MAPPING"), EOZarrStore, "_reconvert.SAFE", EOSafeStore, 168, True, False), # noqa
#         (lazy_fixture("S1_L0_WV_ZARR"), lazy_fixture("S01SWVRAW_MAPPING"), EOZarrStore, "_reconvert.SAFE", EOSafeStore, 168, True, False), # noqa
#         # TBD to be fixed in version 1.4.0
#         # (lazy_fixture("S1_IW_OCN_ZARR"), lazy_fixture("S01SIWOCN_MAPPING"), EOZarrStore, "_reconvert.SAFE", EOSafeStore, 168, True), # noqa
#         # (lazy_fixture("S1_SM_OCN_ZARR"), lazy_fixture("S01SSMOCN_MAPPING"), EOZarrStore, "_reconvert.SAFE", EOSafeStore, 168, True), # noqa

#         (lazy_fixture("S2_MSIL1C_ZARR"), lazy_fixture("S02MSIL1C_MAPPING"), EOZarrStore, ".nc", EONetCDFStore, 0, True, True),  # noqa
#         (lazy_fixture("S2_MSIL2A_ZARR"), lazy_fixture("S02MSIL2A_MAPPING"), EOZarrStore, ".nc", EONetCDFStore, 0, True, True),  # noqa

#         (lazy_fixture("S3_OL_0_ZARR"), lazy_fixture("S03OLCL0__MAPPING"), EOZarrStore, "_reconvert.SEN3", EOSafeStore, 0, True, False),  # noqa
#         (lazy_fixture("S3OLCERR_ZARR"), lazy_fixture("S03OLCERR_MAPPING"), EOZarrStore, "_reconvert.SEN3", EOSafeStore, 23, True, False),  # noqa
#         (lazy_fixture("S3OLCERR_ZARR"), lazy_fixture("S03OLCERR_MAPPING"), EOZarrStore, ".nc", EONetCDFStore, 23, True, True),  # noqa
#         (lazy_fixture("S3_OL_1_ZARR"), lazy_fixture("S03OLCEFR_MAPPING"), EOZarrStore, "_reconvert.SEN3", EOSafeStore, 70, True, False),  # noqa
#         (lazy_fixture("S3_OL_1_ZARR"), lazy_fixture("S03OLCEFR_MAPPING"), EOZarrStore, ".nc", EONetCDFStore, 70, True, True),  # noqa
#         (lazy_fixture("S3_OL_2_ZARR"), lazy_fixture("S03OLCLFR_MAPPING"), EOZarrStore, "_reconvert.SEN3", EOSafeStore, 0, True, False),  # noqa
#         (lazy_fixture("S3_OL_2_ZARR"), lazy_fixture("S03OLCLFR_MAPPING"), EOZarrStore, ".nc", EONetCDFStore, 0, True, True),  # noqa
#         (lazy_fixture("S3_SL_0_ZARR"), lazy_fixture("S03SLSL0__MAPPING"), EOZarrStore, "_reconvert.SEN3", EOSafeStore, 0, True,  False),  # noqa
#         (lazy_fixture("S3_SL_1_ZARR"), lazy_fixture("S03SLSRBT_MAPPING"), EOZarrStore, "_reconvert.SEN3", EOSafeStore, 0, False, False),  # noqa
#         (lazy_fixture("S3_SL_1_ZARR"), lazy_fixture("S03SLSRBT_MAPPING"), EOZarrStore, ".nc", EONetCDFStore, 0, True, True),  # noqa
#         # we do not test eop attrs since the attrs of the reconverted product will differ from the original
#         # due to having attributes from netcdf files which are not written back
#          (lazy_fixture("S3SLSFRP_ZARR"), lazy_fixture("S3SLSFRP_MAPPING"), EOZarrStore, "_reconvert.SEN3", EOSafeStore, 0, False, False),  # noqa
#         (lazy_fixture("S3SLSFRP_ZARR"), lazy_fixture("S3SLSFRP_MAPPING"), EOZarrStore, ".nc", EONetCDFStore, 0, True, True),  # noqa
#         (lazy_fixture("S3_SL_2_ZARR"), lazy_fixture("S03SLSLST_MAPPING"), EOZarrStore, "_reconvert.SEN3", EOSafeStore, 0, False, False),  # noqa
#         (lazy_fixture("S3_SL_2_ZARR"), lazy_fixture("S03SLSLST_MAPPING"), EOZarrStore, ".nc", EONetCDFStore, 0, True, True),  # noqa
#         (lazy_fixture("S3_SR_0_ZARR"), lazy_fixture("S03SRAL0__MAPPING"), EOZarrStore, "_reconvert.SEN3", EOSafeStore, 0, True, False),  # noqa
#         (lazy_fixture("S3_SR_1_ZARR"), lazy_fixture("S03ALTL1A_MAPPING"), EOZarrStore, "_reconvert.SEN3", EOSafeStore, 0, True, False),  # noqa
#         (lazy_fixture("S3_SR_1_ZARR"), lazy_fixture("S03ALTL1A_MAPPING"), EOZarrStore, ".nc", EONetCDFStore, 0, True, True),  # noqa
#         (lazy_fixture("S3_SR_2_ZARR"), lazy_fixture("S03ALTL2H_MAPPING"), EOZarrStore, "_reconvert.SEN3", EOSafeStore, 0, True, False),  # noqa
#         (lazy_fixture("S3_SR_2_ZARR"), lazy_fixture("S03ALTL2H_MAPPING"), EOZarrStore, ".nc", EONetCDFStore, 0, True, True),  # noqa
#         (lazy_fixture("S3_SY_2_ZARR"), lazy_fixture("S03SYNL2__MAPPING"), EOZarrStore, "_rconv.SEN3", EOSafeStore, 0, True, False), # noqa
#         (lazy_fixture("S3_SY_2_ZARR"), lazy_fixture("S03SYNL2__MAPPING"), EOZarrStore, ".nc", EONetCDFStore, 0, True, True), # noqa
#         (
#            lazy_fixture("S3_L0_MW_ZARR"), # noqa
#            lazy_fixture("S03MWRL0__MAPPING"),
#            EOZarrStore,
#            "_reconvert.SEN3",
#            EOSafeStore,
#            0,
#            True,
#            False,
#         ),
#         # fmt: on
#     ],
# )
# def test_convert_any_mapping(
#     input_path: str,
#     mapping_filename: str,
#     output_extension: str,
#     input_store: type[EOProductStore],
#     output_store: type[EOProductStore],
#     max_optional_miss: int,
#     compare_eop_attrs: bool,
#     check_history: bool,
#     OUTPUT_DIR: str,
# ):
#     """
#     This test has the purpose of comparing EOZarr products with their SAFE/SEN3
#     converted counterparts to ensure data consistency on coversion. The test requires only
#     the EOZarr product as input, as the conversion will be run inside the test.
#     """
#     source_store = input_store
#     output_name = os.path.basename(input_path)

#     # switch extension of output_name
#     output_name, _ = os.path.splitext(output_name)
#     output_name += output_extension
#     target_store = output_store
#     convert(source_store(input_path), target_store(os.path.join(OUTPUT_DIR, output_name)))
#     source_product = EOProduct("").open(storage_driver=source_store, url=input_path)
#     target_product = EOProduct("").open(storage_driver=target_store, url=os.path.join(OUTPUT_DIR, output_name))

#     compare_values_in_stores(
#         mapping_filename,
#         target_product,
#         source_product,
#         max_optional_miss,
#         compare_eop_attrs,
#         check_history,
#     )


# @pytest.mark.need_files
# @pytest.mark.integration
# @pytest.mark.parametrize(
#     "input_path, mapping_filename",
#     [
#         # fmt: off
#         (lazy_fixture("S2_MSIL1C_ZARR"), lazy_fixture("S02MSIL1C_MAPPING")),
#         (lazy_fixture("S2_MSIL2A_ZARR"), lazy_fixture("S02MSIL2A_MAPPING")),
#         # fmt: on
#     ],
# )
# def test_subset_of_product(
#     dask_context,  # dask client
#     input_path: str,
#     mapping_filename: str,
#     EMBEDED_TEST_DATA_FOLDER,
# ):
#     """
#     This test has the purpose of comparing EOZarr products with their Sentinel 2 SAFE
#     converted counterparts to ensure data consistency on coversion. The test requires only
#     the EOZarr product as input, as the conversion will be run inside the test.
#     Note that here we test that the SAFE product obtained is a valid subset of the EOZARR.
#     """

#     def sub_store_iterator(store, sub_store, path):
#         def eo_obj_exists(store, path):
#             try:
#                 store[path]
#                 return True
#             except KeyError:
#                 return False

#         from eopf.product import EOGroup
#         from tests.utils import assert_eoobject_equal

#         for eo_obj_name in sub_store.iter(path):
#             sub_path = path + sub_store.sep + eo_obj_name
#             if eo_obj_exists(sub_store, sub_path):
#                 assert eo_obj_exists(store, sub_path)
#                 assert_eoobject_equal(store[sub_path], sub_store[sub_path])
#                 if isinstance(sub_store[sub_path], EOGroup):
#                     sub_store_iterator(store, sub_store, sub_path)

#     source_store = EOZarrStore(input_path)

#     safe_product_name = os.path.basename(input_path).replace("zarr", "_reconvert.SAFE")
#     safe_product_path = os.path.join(EMBEDED_TEST_DATA_FOLDER, "tmp", safe_product_name)

#     target_store = EOSafeStore(safe_product_path)
#     convert(source_store, target_store)
#     source_store.open()
#     target_store.open()
#     sub_store_iterator(source_store, target_store, "")
#     source_store.close()
#     target_store.close()


# @pytest.mark.need_files
# @pytest.mark.integration
# @pytest.mark.parametrize(
#     "product_path, map_path, optional_attrs",
#     [
#         # fmt: off
#         (lazy_fixture("S3_L0_OL"), lazy_fixture("S03OLCL0__MAPPING"), []),
#         (lazy_fixture("S3_L0_SL"), lazy_fixture("S03SLSL0__MAPPING"), []),
#         (lazy_fixture("S3_L0_MW"), lazy_fixture("S03MWRL0__MAPPING"), []),
#         (lazy_fixture("S3_L0_SR"), lazy_fixture("S03SRAL0__MAPPING"), []),
#         (lazy_fixture("S3OLCERR_ZIP"), lazy_fixture("S03OLCERR_MAPPING"), []),
#         (lazy_fixture("S3_OL_1_ZIP"), lazy_fixture("S03OLCEFR_MAPPING"), []),
#         (lazy_fixture("S3_OL_2_ZIP"), lazy_fixture("S03OLCLFR_MAPPING"), []),
#         (lazy_fixture("S3_SL_1_RBT_ZIP"), lazy_fixture("S03SLSRBT_MAPPING"), []),
#         (lazy_fixture("S3SLSFRP_ZIP"), lazy_fixture("S3SLSFRP_MAPPING"), []),
#         (lazy_fixture("S3_SL_2_LST_ZIP"), lazy_fixture("S03SLSLST_MAPPING"), []),
#         (lazy_fixture("S3_SY_2_SYN_ZIP"), lazy_fixture("S03SYNL2__MAPPING"), []),
#         (
#             lazy_fixture("S2_L0"),
#             lazy_fixture("S02MSIL0__MAPPING"),
#             [],
#         ),
#         (
#             lazy_fixture("S2_MSIL1C_ZIP"),
#             lazy_fixture("S02MSIL1C_MAPPING"),
#             [
#                 '/history/3/inputs/used GRI file list',
#                 '/history/2/inputs/used GRI file list',
#                 '/history/4/inputs/used GRI file list',
#             ],
#         ),
#         (lazy_fixture("S2_MSIL2A_ZIP"), lazy_fixture("S02MSIL2A_MAPPING"), []),
#         (
#             lazy_fixture("S1_L0_EW"),
#             lazy_fixture("S01SEWRAW_MAPPING"),
#             [
#                 "/vh_receive_channel_id",
#                 "/vv_receive_channel_id",
#                 "/hh_receive_channel_id",
#                 "/hv_receive_channel_id",
#             ],
#         ),
#         (
#             lazy_fixture("S1_L0_IW"),
#             lazy_fixture("S01SIWRAW_MAPPING"),
#             [
#                 "/vh_receive_channel_id",
#                 "/vv_receive_channel_id",
#                 "/hh_receive_channel_id",
#                 "/hv_receive_channel_id",
#             ],
#         ),
#         (
#             lazy_fixture("S1_L0_SM"),
#             lazy_fixture("S01SSMRAW_MAPPING"),
#             [
#                 "/vh_receive_channel_id",
#                 "/vv_receive_channel_id",
#                 "/hh_receive_channel_id",
#                 "/hv_receive_channel_id",
#             ],
#         ),
#         (
#             lazy_fixture("S1_L0_WV"),
#             lazy_fixture("S01SWVRAW_MAPPING"),
#             [
#                 "/vh_receive_channel_id",
#                 "/vv_receive_channel_id",
#                 "/hh_receive_channel_id",
#                 "/hv_receive_channel_id",
#             ],
#         ),
#         (
#             lazy_fixture("S1_L1_GRD_ZIP"),
#             lazy_fixture("S01SIWGRH_MAPPING"),
#             [],
#         ),
#         (
#             lazy_fixture("S1_L1_SLC_ZIP"),
#             lazy_fixture("S01SIWSLC_MAPPING"),
#             [],
#         ),
#         (
#             lazy_fixture("S1_IW_OCN_ZIP"),
#             lazy_fixture("S01SIWOCN_MAPPING"),
#             [],
#         ),
#         (
#             lazy_fixture("S1_SM_OCN_ZIP"),
#             lazy_fixture("S01SSMOCN_MAPPING"),
#             [],
#         ),
#         # fmt: on
#     ],
# )
# def test_eop_attrs(product_path: str, map_path: str, optional_attrs: List[str]):
#     """
#     This test has the purpose of determining if any EOProduct attrs are missing,
#     compared to those defined in the mappings.
#     """

#     import json
#     from typing import Any, Dict

#     def recurse_over_dict(d: Dict[str, Any], cur_path: str = "", path_list=[]):
#         if isinstance(d, list):
#             for i, _ in enumerate(d):
#                 sub_path = cur_path + "/" + str(i)
#                 path_list.append(sub_path)
#                 recurse_over_dict(d[i], sub_path, path_list)

#         if isinstance(d, dict):
#             for k in d.keys():
#                 sub_path = cur_path + "/" + k
#                 path_list.append(sub_path)
#                 recurse_over_dict(d[k], sub_path, path_list)

#         return path_list

#     print(">" * 10, product_path)
#     print(">" * 10, map_path)

#     map_file = open(map_path, mode="r")
#     map_dict = json.load(map_file)
#     map_file.close()
#     init_stac_paths = []
#     map_paths = set(recurse_over_dict(map_dict["stac_discovery"], "", init_stac_paths))
#     init_other_paths = []
#     map_paths.update(recurse_over_dict(map_dict["other_metadata"], "", init_other_paths))

#     eop = EOProduct("", storage_driver=EOSafeStore, url=product_path)
#     eop.open()
#     init_eop_paths = []
#     eop_paths = set(recurse_over_dict(eop.attrs, "", init_eop_paths))
#     del eop

#     missing_attrs = []
#     for attr_path in map_paths:
#         if attr_path not in eop_paths and attr_path not in optional_attrs:
#             missing_attrs.append(attr_path)
#             print(f"missing {attr_path}")

#     if len(missing_attrs) == 0:
#         assert True
#     else:
#         assert False, f"There are {len(missing_attrs)} missing attrs from the EOProduct: {missing_attrs}"


# def compare_values_in_cog_stores(
#     mapping_filename: str,
#     source_product: EOProduct | EOProductStore,
#     target_product: EOProduct | EOProductStore,
#     max_optional_miss: int,
# ):
#     def cartesian_product(cp: List[List[int]], set_b: List[int]) -> List[List[int]]:
#         new_cp: List[List[int]] = []
#         if len(cp) == 1:
#             for e in cp[0]:
#                 for b in set_b:
#                     new_cp.append([e, b])
#         else:
#             for sub_set_a in cp:
#                 for b in set_b:
#                     new_cp.append(sub_set_a + [b])

#         return new_cp

#     # items of the mapping which should be checked
#     read_only_format = ("xmlmetadata",)

#     with open(mapping_filename) as f:
#         mappin_data = json.load(f)
#     optional_miss = 0
#     with source_product.open(), target_product.open():
#         # loop over each element of the mapping
#         for item in mappin_data["data_mapping"]:
#             # 1.Not testing top level attributes
#             if item["item_format"] in read_only_format:
#                 continue

#             data_path = item["target_path"]
#             if data_path not in ["", "/"]:
#                 # get data from the source product
#                 try:
#                     source_object = source_product[data_path]
#                 except KeyError as error:
#                     # optional variables may not exist
#                     if not item.get("is_optional", False):
#                         raise error
#                     optional_miss += 1
#                     continue

#                 # determine if variable will be cog or netcdf
#                 is_cog = True
#                 if len(source_object.dims) == 1 or source_object.dtype.kind == "S":
#                     # one dim variables are stored as netcdf, one var per file
#                     is_cog = False
#                 else:
#                     # hotfix due to https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/117
#                     for shp in source_object.shape[-2:]:
#                         if shp < 8:
#                             is_cog = False
#                 if not is_cog:
#                     # test netcdf varibles
#                     target_object = target_product[data_path]
#                     assert_eoobject_equal(source_object, target_object)
#                 if is_cog:
#                     # test cog variables
#                     if len(source_object.shape) in [0, 2]:
#                         # one file per variable
#                         target_object = target_product[data_path]
#                         assert_eoobject_equal(source_object, target_object)
#                         continue
#                     if len(source_object.shape) == 3:
#                         # multiple files per variable
#                         cp = [[val] for val in range(source_object.shape[0])]
#                     else:
#                         # multiple files per variable
#                         sets: List[List[int]] = []
#                         dim_size: int
#                         for dim_size in source_object.shape[:-2]:
#                             sets.append([val for val in range(dim_size)])

#                         # compute a cartesian product of the dims
#                         # in order to determine the cog files
#                         cp = [sets.pop(0)]
#                         while len(sets) > 0:
#                             cp = cartesian_product(cp, sets.pop(0))

#                     from ast import literal_eval

#                     from dask.array import allclose

#                     # for each combination of dims compare the values
#                     for cur_combination in cp:
#                         file_name = data_path
#                         data_slice = ""
#                         for dim_id, dim_val in enumerate(cur_combination):
#                             dim_name = source_object.dims[dim_id]
#                             if source_object.shape[dim_id] == 1:
#                                 pass
#                             elif (target_product._reconversion_attrs is not None) and (
#                                 dim_name in target_product._reconversion_attrs
#                             ):
#                                 dim_val_meaning = target_product._reconversion_attrs[dim_name]["meanings"][dim_val]
#                                 file_name += f"__{dim_val_meaning}"
#                             else:
#                                 file_name += f"__{source_object.dims[dim_id]}-{dim_val}"
#                             data_slice += f"{dim_val},"
#                         data_slice.rstrip(",")

#                         source_data = source_object._data[literal_eval(data_slice)]
#                         cog_data = target_product[file_name]
#                         assert allclose(source_data.data.compute(), cog_data.data.compute(), equal_nan=True)

#     assert max_optional_miss >= optional_miss
#     del source_product
#     del target_product


# @pytest.mark.need_files
# # @pytest.mark.integration
# @pytest.mark.parametrize(
#     "store, input_path, mapping_filename, max_optional_miss",
#     [
#         # fmt: off
#         (EOSafeStore, lazy_fixture("S3OLCERR_ZIP"), lazy_fixture("S03OLCERR_MAPPING"), 23),
#         (EOSafeStore, lazy_fixture("S3OLCERR_ZARR"), lazy_fixture("S03OLCERR_MAPPING"), 23),
#         (EOSafeStore, lazy_fixture("S3_OL_1_ZIP"), lazy_fixture("S03OLCEFR_MAPPING"), 70),
#         (EOZarrStore, lazy_fixture("S3_OL_1_ZARR"), lazy_fixture("S03OLCEFR_MAPPING"), 70),
#         (EOSafeStore, lazy_fixture("S3_OL_2_ZIP"), lazy_fixture("S03OLCLFR_MAPPING"), 72),
#         (EOZarrStore, lazy_fixture("S3_OL_2_ZARR"), lazy_fixture("S03OLCLFR_MAPPING"), 72),
#         (EOSafeStore, lazy_fixture("S3_SL_1_RBT_ZIP"), lazy_fixture("S03SLSRBT_MAPPING"), 0),
#         (EOZarrStore, lazy_fixture("S3_SL_1_ZARR"), lazy_fixture("S03SLSRBT_MAPPING"), 0),
#         (EOSafeStore, lazy_fixture("S3SLSFRP_ZIP"), lazy_fixture("S3SLSFRP_MAPPING"), 0),
#         (EOZarrStore, lazy_fixture("S3SLSFRP_ZARR"), lazy_fixture("S3SLSFRP_MAPPING"), 0),
#         (EOSafeStore, lazy_fixture("S3_SL_2_LST_ZIP"), lazy_fixture("S03SLSLST_MAPPING"), 0),
#         (EOZarrStore, lazy_fixture("S3_SL_2_ZARR"), lazy_fixture("S03SLSLST_MAPPING"), 0),
#         (EOSafeStore, lazy_fixture("S3_SY_2_SYN_ZIP"), lazy_fixture("S03SYNL2__MAPPING"), 0),
#         (EOZarrStore, lazy_fixture("S3_SY_2_ZARR"), lazy_fixture("S03SYNL2__MAPPING"), 0),
#         (EOSafeStore, lazy_fixture("S2_MSIL1C_ZIP"), lazy_fixture("S02MSIL1C_MAPPING"), 156),
#         (EOZarrStore, lazy_fixture("S2_MSIL1C_ZARR"), lazy_fixture("S02MSIL1C_MAPPING"), 156),
#         (EOSafeStore, lazy_fixture("S2_MSIL2A_ZIP"), lazy_fixture("S02MSIL2A_MAPPING"), 156),
#         (EOZarrStore, lazy_fixture("S2_MSIL2A_ZARR"), lazy_fixture("S02MSIL2A_MAPPING"), 156),
#         (EOSafeStore, lazy_fixture("S1_L1_GRD_ZIP"), lazy_fixture("S01SIWGRH_MAPPING"), 168),
#         (EOZarrStore, lazy_fixture("S1_L1_GRD_ZARR"), lazy_fixture("S01SIWGRH_MAPPING"), 168),
#         (EOSafeStore, lazy_fixture("S1_L1_SLC_ZIP"), lazy_fixture("S01SIWSLC_MAPPING"), 168),
#         (EOZarrStore, lazy_fixture("S1_L1_SLC_ZARR"), lazy_fixture("S01SIWSLC_MAPPING"), 168),
#         (EOSafeStore, lazy_fixture("S1_SM_OCN_ZIP"), lazy_fixture("S01SSMOCN_MAPPING"), 0),
#         (EOZarrStore, lazy_fixture("S1_SM_OCN_ZARR"), lazy_fixture("S01SSMOCN_MAPPING"), 0),
#         (EOSafeStore, lazy_fixture("S1_IW_OCN_ZIP"), lazy_fixture("S01SIWOCN_MAPPING"), 0),
#         (EOZarrStore, lazy_fixture("S1_IW_OCN_ZARR"), lazy_fixture("S01SIWOCN_MAPPING"), 0),
#         # fmt: on
#     ],
# )
# def test_cog(
#     dask_context,  # dask client
#     store: Type[EOProductStore],
#     input_path: str,
#     mapping_filename: str,
#     max_optional_miss: int,
#     EMBEDED_TEST_DATA_FOLDER,
# ):
#     source_store = store(input_path)
#     cog_name = os.path.basename(input_path)
#     cog_name = cog_name.replace("zip", "cog")
#     cog_name = cog_name.replace("SAFE", "cog")
#     cog_name = cog_name.replace("SEN3", "cog")
#     cog_name = cog_name.replace("zarr", "cog")
#     target_path = os.path.join(EMBEDED_TEST_DATA_FOLDER, "tmp", cog_name)
#     target_store = EOCogStore(target_path)

#     convert(source_store, target_store)
#     compare_values_in_cog_stores(mapping_filename, source_store, target_store, max_optional_miss)
