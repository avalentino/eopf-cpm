#!/bin/bash

# uncomment to test only one product
# export TEST_ONLY_ONE_PRODUCT=True

pytest_out=""
# uncomment for screen logs
# pytest_out=" -s "

# filter target stores
xtr_filter=""
if [ -z "$1" ]
then
      echo "Testing all products"
else
      echo "Testing $1 products"
      xtr_filter=" and $1 "
fi

if [ -d "test_out" ]
then
    rm -r "test_out"
fi
mkdir "test_out"


# test S1 products
# S1_L0
python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "S1_L0 $xtr_filter $xtr_filter" > test_out/S1_L1.txt
# S1_L1
python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "S1_L1 $xtr_filter" > test_out/S1_L1.txt
# S1_L2
python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "S1_IW_OCN $xtr_filter" > test_out/S1_IW_OCN.txt
python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "S1_SM_OCN $xtr_filter" > test_out/S1_SM_OCN.txt
python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "S1_WV_OCN $xtr_filter" > test_out/S1_WV_OCN.txt


# test S2 products
python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "S2_L0 $xtr_filter" > test_out/S2_L0.txt
python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "S2_MSIL1C $xtr_filter" > test_out/S2_MSIL1C.txt
python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "S2_MSIL2A $xtr_filter" > test_out/S2_MSIL2A.txt

# test S3 products
python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "S3_L0 $xtr_filter" > test_out/S3_L0.txt

python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "S3_OL_1 $xtr_filter" > test_out/S3_OL_1.txt
python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "S3_OL_2 $xtr_filter" > test_out/S3_OL_2.txt

python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "S3_SL_1 $xtr_filter" > test_out/S3_SL_1.txt
python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "S3_SL_2 $xtr_filter" > test_out/S3_SL_2.txt

python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "S3_SY_2 $xtr_filter" > test_out/S3_SY_2.txt

python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "S3_SR_1 $xtr_filter" > test_out/S3_SR_1.txt
python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "S3_SR_2 $xtr_filter" > test_out/S3_SR_2.txt
