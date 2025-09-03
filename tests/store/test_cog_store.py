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
# Waiting for the EOCogStore to be refactored

# import os
# import os.path as osp
# from unittest.mock import patch

# import numpy as np
# import pytest
# import xarray
# from netCDF4 import Dataset
# from pytest_lazyfixture import lazy_fixture

# from eopf import EOCogStore
# from eopf.common.constants import OpeningMode
# from eopf.exceptions import StoreNotOpenError
# from eopf.product import EOGroup, EOVariable
# from tests.data_retrieval import TEST_DATA_PATH
# from tests.store.test_product_store import _FILES


# @pytest.mark.unit
# def test_read_local_cog():
#     """
#     Unit test for reading a basic local COG "OLCI_COG.cog"
#     """
#     store = EOCogStore(osp.join(TEST_DATA_PATH, "OLCI_COG.cog"))
#     store.open(mode=OpeningMode.OPEN)

#     # is_group
#     assert store.is_group("conditions")
#     assert store.is_group("conditions/geometry")
#     assert not store.is_group("this_folder_does_not_exist")

#     # is_variable
#     assert store.is_variable("measurements/image/oa01_radiance")
#     assert store.is_variable("measurements/image/oa01_radiance")
#     assert store.is_variable("conditions/geometry/oaa")
#     assert not store.is_variable("attrs.json")
#     assert not store.is_variable("measurements/image/oa01_radiance.nc")

#     # iteration
#     content = list(store.iter(""))
#     assert len(content) >= 4
#     for item in ["conditions", "coordinates", "measurements", "quality"]:
#         assert item in content

#     content = list(store.iter("coordinates/image_grid"))
#     assert len(content) >= 4
#     for item in ["detector_index", "latitude", "longitude", "row_time"]:
#         assert item in content


# @pytest.mark.unit
# @pytest.mark.parametrize(
#     "store_cls, format_file",
#     [
#         (EOCogStore, "cog"),
#     ],
# )
# def test_patch_cog_store(store_cls: type[EOCogStore], format_file: str):
#     cog = store_cls(_FILES["cog"])
#     with pytest.raises(ValueError):
#         cog.open(mode=OpeningMode.UPDATE)

#     data_val = np.zeros((8, 8))
#     complex_data_val = [[[1, 2, 3], [3, 4, 5], [6, 7, 8]], [[1, 2, 3], [3, 4, 5], [6, 7, 8]]]
#     coord_a = [1, 2, 4, 6, 8, 10, 12, 14]
#     coord_b = [5, 6, 7, 8, 9, 10, 11, 12]

#     with (
#         patch("xarray.DataArray.rio.to_raster") as mock_raster,
#         patch("eopf.store.netcdf.EONetCDFStore.__setitem__") as mock_netcdf,
#     ):
#         with cog.open(mode=OpeningMode.CREATE_OVERWRITE):
#             cog["var1"] = EOVariable(data=xarray.DataArray(data_val, coords={"x": coord_a, "y": coord_b}))
#             assert mock_raster.call_count == 1
#             cog["group0"] = EOGroup(
#                 variables={"var2": EOVariable(data=xarray.DataArray(data_val, coords={"x": coord_a, "y": coord_b}))},
#             )

#             cog.write_attrs("", {"a": "b"})
#             assert mock_raster.call_count == 2
#             assert mock_netcdf.call_count == 0
#             cog["var1"] = EOVariable(data=xarray.DataArray(complex_data_val))
#             assert mock_raster.call_count == 2
#             assert mock_netcdf.call_count == 1
#             with pytest.raises(NotImplementedError):
#                 cog["anything"] = "something"

#     with pytest.raises(NotImplementedError):
#         cog.open(mode=OpeningMode.OPEN)
#         cog.write_attrs("", {})
#         cog.open(mode=OpeningMode.CREATE)
#         cog.is_group("some_group")

#     # Check that methods doesn't work after store was closed.
#     with pytest.raises(StoreNotOpenError):
#         cog.close()
#         cog["some_key"]
#         len(cog)
#         cog["key"] = "value"
#         cog.is_group("some_group")
#         cog.is_variable("some_variable")
#         cog.write_attrs("some_path", {})


# @pytest.mark.unit
# def test_write_cog(OUTPUT_DIR):
#     target_dir = os.path.join(OUTPUT_DIR, "written_cog.cog")
#     cog_store = EOCogStore(target_dir)

#     # Test setitem

#     # Try to register_requested_parameter an item when item type is not EOV, EOG, DataArray
#     with pytest.raises(NotImplementedError), cog_store.open(mode=OpeningMode.CREATE):
#         cog_store["name"] = "incorrect_data_type"

#     with cog_store.open(mode=OpeningMode.CREATE):
#         cog_store["empty_group"] = EOGroup("empty_group")
#         assert os.path.isdir(os.path.join(target_dir, "empty_group"))
#     # Try to register_requested_parameter an item when open mode is reading
#     with pytest.raises(NotImplementedError), cog_store.open(mode=OpeningMode.OPEN):
#         cog_store["name"] = EOVariable("name", data=[])
#     with cog_store.open(mode=OpeningMode.OPEN):
#         assert cog_store.is_group("empty_group")
#     # Set EOV with data, open in write mode and use setitem to write them
#     with cog_store.open(mode=OpeningMode.CREATE):
#         a_var, a_data = "a", EOVariable(data=[1, 2, 3])
#         b_var, b_data = "b", EOVariable(data=[4, 5, 6])
#         c_var, c_data = "c", EOVariable(data=[7, 8, 9])
#         cog_store["full_group"] = EOGroup("full_group", variables={a_var: a_data, b_var: b_data, c_var: c_data})

#     with cog_store.open(mode=OpeningMode.OPEN):
#         assert os.path.isdir(os.path.join(target_dir, "full_group"))
#         assert cog_store.is_group("full_group")
#         # Check if variables are written as netcdf files on disk, and stored EOVariable(s)
#         for target in ["a", "b", "c"]:
#             path = f"full_group/{target}"
#             assert isinstance(cog_store[path], EOVariable)
#             assert os.path.isfile(os.path.join(target_dir, f"{path}.nc"))
#         # Check variables data using standard netcdf4 module, dataset["variable"][:] outputs variable dataarray
#         var_a_ds = Dataset(os.path.join(target_dir, "full_group", "a.nc"))
#         assert (var_a_ds[a_var][:] == a_data._data).all()
#         var_b_ds = Dataset(os.path.join(target_dir, "full_group", "b.nc"))
#         assert (var_b_ds[b_var][:] == b_data._data).all()
#         var_c_ds = Dataset(os.path.join(target_dir, "full_group", "c.nc"))
#         assert (var_c_ds[c_var][:] == c_data._data).all()


# # temporary remove test as the cog store needs to be fixed in versions 1.5.1
# # @pytest.mark.real_s3
# # @pytest.mark.unit
# # @pytest.mark.parametrize(
# #     "store, path, storage_options",
# #     [
# #         (EOCogStore, f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/OLCI_COG.cog", S3_CONFIG_REAL),
# #     ],
# # )
# # def test_s3_reading_cog_store(dask_context, store: type, path: str, storage_options: dict[str, Any]):
# #     cog_store = store
# #     product = EOProduct("s3_test_product", storage_driver=cog_store, url=path)
# #     with product.open(storage_options=storage_options):
# #         product.load()
# #         print(*product)
# #         # Test getitem
# #         assert isinstance(product["conditions/geometry/altitude"], EOVariable)
# #         assert isinstance(product["conditions/geometry"], EOGroup)
# #         with pytest.raises(KeyError):
# #             product["invalid_key"]
# #         # Test iter
# #         expected_top_level_groups = ["conditions", "coordinates", "measurements", "quality"]
# #         actual_top_level_groups = [str(x) for x in product.store.iter("")]
# #         assert expected_top_level_groups == actual_top_level_groups

# #         # Test len
# #         assert len(product) == len(expected_top_level_groups)


# @pytest.mark.need_files
# @pytest.mark.integration
# @pytest.mark.parametrize(
#     "legacy_product_path",
#     [
#         lazy_fixture("FAKE_S3_OL_1_COG"),
#     ],
# )
# def test_access_cog_store(legacy_product_path):
#     cog_store = EOCogStore(legacy_product_path)
#     with pytest.raises(ValueError):
#         cog_store.open(mode="incorrect_mode")

#     # Test getitem
#     # Try to get an item when mode is register_requested_parameter to write
#     with cog_store.open(mode=OpeningMode.CREATE), pytest.raises(NotImplementedError):
#         cog_store[""]  # noqa

#     # Test if returned output of getitem is EOGroup or EOVariable
#     with cog_store.open(mode=OpeningMode.OPEN):
#         assert isinstance(cog_store[""], EOGroup)
#         assert isinstance(cog_store["conditions/geometry/altitude"], EOVariable)

#         # Try to get an item with an incorrect key
#         with pytest.raises(KeyError):
#             cog_store["some_incorrect_path"]

#         # Test iter, iterate over top level and check results
#         expected_top_level_groups = ["conditions", "measurements", "coordinates"]
#         actual_top_level_groups = [group_name for group_name in cog_store.iter("")]
#         assert set(expected_top_level_groups).issubset(actual_top_level_groups)
#         # Test iter, iterate over an directory, and check variables
#         expected_geometry_variables = ["saa", "oaa", "oza", "altitude", "sza"]
#         actual_geometry_variables = [variable for variable in cog_store.iter("conditions/geometry")]
#         assert set(expected_geometry_variables).issubset(actual_geometry_variables)
#         # Try to iterate over an incorrect path
#         with pytest.raises(FileNotFoundError):
#             [idx for idx in cog_store.iter("some_incorrect_path")]  # noqa

#     # Test len, when store is opened in writing mode
#     with pytest.raises(NotImplementedError), cog_store.open(mode=OpeningMode.CREATE):
#         len(cog_store)  # noqa

#     with cog_store.open(mode=OpeningMode.OPEN):
#         assert len(cog_store) == len(expected_top_level_groups)
