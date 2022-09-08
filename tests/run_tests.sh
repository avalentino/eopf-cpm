#!/bin/bash

# uncomment to test only one product
# export TEST_ONLY_ONE_PRODUCT=True
echo "using exported TEST_DATA_FOLDER and TEST_ONLY_ONE_PRODUCT"

pytest_out=""
# uncomment for screen logs
# pytest_out=" -s "

# filter target stores
xtr_filter=""
if [ -z "$1" ]
then
      echo "Testing all conversions"
else
      echo "Testing $1 conversions"
      xtr_filter=" and $1 "
fi


if [ -d "test_out" ]
then
    rm -r "test_out"
fi
mkdir "test_out"

S1_Tests="S1_L0 S1_L1 S1_IW_OCN S1_SM_OCN S1_WV_OCN"
S2_Tests="S2_L0 S2_MSIL1C S2_MSIL2A"
S3_Tests="S3_L0 S3_OL_1 S3_OL_2 S3_SL_1 S3_SL_2 S3_SY_2 S3_SR_1 S3_SR_2"
All_Tests="$S1_Tests $S2_Tests $S3_Tests"

for ctest in $All_Tests; do
    echo "-> $ctest"
    echo "python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k \"$ctest $xtr_filter\" > test_out/$ctest.txt"
    python3.9 -m pytest test_safe_store_mappings.py::test_convert_safe_mapping $pytest_out  -k "$ctest $xtr_filter" > test_out/$ctest.txt
    echo `tail -1 test_out/$ctest.txt`
done

