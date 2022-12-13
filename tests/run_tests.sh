# Test L0 products

python3 convert4tests.py "S1_L0" "zarr"
python3 convert4tests.py "S2_L0" "zarr"
python3 convert4tests.py "S3_OL_0" "zarr"
python3 convert4tests.py "S3_SL_0" "zarr"
mkdir "test_out"
python -m pytest test_safe_store_mappings.py::test_compare_l0_products $pytest_out -k "S1_L0 and zarr" > test_out/S1_L0.txt
python -m pytest test_safe_store_mappings.py::test_compare_l0_products $pytest_out -k "S2_L0 and zarr" > test_out/S2_L0.txt
python -m pytest test_safe_store_mappings.py::test_compare_l0_products $pytest_out -k "S3_L0 and zarr" > test_out/S3_L0.txt
python -m pytest test_safe_store_mappings.py::test_compare_l0_products $pytest_out -k "S3_L0 and zarr" > test_out/S3_L0.txt

# To remove products

# S2 products
python3 convert4tests.py "S2_L1C" "zarr"
python3 convert4tests.py "S2_L2A" "zarr"

python -m pytest test_safe_store_mappings::test_subset_of_product $pytest_out -k "S2_MSIL1C_ZARR" > test_out/S2_L1C.txt
python -m pytest test_safe_store_mappings::test_subset_of_product $pytest_out -k "S2_MSIL2A_ZARR" > test_out/S2_L2A.txt

# S3 products

python3 convert4tests.py "S3_SR_2" "zarr"
python3 convert4tests.py "S3_SR_2" "cog"
python3 convert4tests.py "S3_SR_2" "netcdf"
python3 convert4tests.py "S1_L1_GRDH" "zarr"

python -m pytest test_safe_store_mappings::test_compare_products $pytest_out -k "S3_SR_2_LAN_HY_ZIP and zarr" > test_out/S3_SR2_zarr.txt
python -m pytest test_safe_store_mappings::test_compare_products $pytest_out -k "S3_SR_2_LAN_HY_ZIP and cog" > test_out/S3_SR2_cog.txt
python -m pytest test_safe_store_mappings::test_compare_products $pytest_out -k "S3_SR_2_LAN_HY_ZIP and net" > test_out/S3_SR2_ncdf.txt
python -m pytest test_safe_store_mappings::test_compare_products $pytest_out -k "S1_L1_ZIP and zarr" > test_out/S1_L1_zarr.txt
