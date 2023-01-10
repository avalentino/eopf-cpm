#!/bin/bash

cleanup () {
    echo "Cleaning up";
    (cd $TEST_DATA_FOLDER; ls | egrep "*\.zarr" | xargs -r rm -r;)
    (cd $TEST_DATA_FOLDER; ls | egrep "*\.cog" | xargs -r rm -r;)
    (cd $TEST_DATA_FOLDER; ls | egrep "*\.nc" | xargs -r rm -r;)
    echo "Finished cleaning up"
}

# Prerequisites
results_folder=test_results
rm -r $results_folder || true
mkdir -m 777 $results_folder

## S1 products
#
### S1 L0
#product_type=S1_L0
#echo "Running prerequisites for ${product_type}"
#source_store=safe
#target_store=zarr
#python convert4tests.py "${product_type}" "${source_store}" "${target_store}"
#
#### S1 L0 safe to zarr  
#verbose_output="${results_folder}/${product_type}_${target_store}"
#echo "Running test for ${product_type} from ${source_store} to ${target_store}"
#python -m pytest -v test_safe_store_mappings.py::test_compare_l0_products -k "S1_L0 and zarr" > "${verbose_output}" 
#echo "See verbose output at ${verbose_output}"
#tail -1 "${verbose_output}" 
#
#### S1 L0 zarr to safe
#source_store=zarr
#target_store=safe
#verbose_output="${results_folder}/${product_type}_${target_store}"
#echo "Running test for ${product_type} from ${source_store} to ${target_store}"
#python -m pytest -v test_safe_store_mappings.py::test_convert_any_mapping -k "S1_L0_ZARR" > "${verbose_output}" 
#echo "See verbose output at ${verbose_output}"
#tail -1 "${verbose_output}"
#
#cleanup()
#
## S2 L2 

### S2 L2 IW

#### S2 L2 safe to zarr
product_type=S2_L2_OCN_IW
echo "Running prerequisites for ${product_type}"
# no prerequisites
source_store=safe
target_store=zarr
verbose_output="${results_folder}/${product_type}_${target_store}"
echo "Running test for ${product_type} from ${source_store} to ${target_store}"
python -m pytest -v test_safe_store_mappings.py::test_convert_safe_mapping -k "S1_IW_OCN_ZIP and zarr" > "${verbose_output}" 
echo "See verbose output at ${verbose_output}"
tail -1 "${verbose_output}"
cleanup


#### S2 L2 safe to cog
product_type=S2_L2_OCN_IW
echo "Running prerequisites for ${product_type}"
source_store=safe
target_store=cog
verbose_output="${results_folder}/${product_type}_${target_store}"
echo "Running test for ${product_type} from ${source_store} to ${target_store}"
python -m pytest -v test_safe_store_mappings.py::test_convert_safe_mapping -k "S1_IW_OCN_ZIP and cog" > "${verbose_output}" 
echo "See verbose output at ${verbose_output}"
tail -1 "${verbose_output}"
cleanup

#### S2 L2 safe to nc
product_type=S2_L2_OCN_IW
echo "Running prerequisites for ${product_type}"
source_store=safe
target_store=nc
verbose_output="${results_folder}/${product_type}_${target_store}"
echo "Running test for ${product_type} from ${source_store} to ${target_store}"
python -m pytest -v test_safe_store_mappings.py::test_convert_safe_mapping -k "S1_IW_OCN_ZIP and net" > "${verbose_output}" 
echo "See verbose output at ${verbose_output}"
tail -1 "${verbose_output}"
cleanup
