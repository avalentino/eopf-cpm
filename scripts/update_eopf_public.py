import concurrent.futures
import glob
import logging
import os
import shutil
import sys
import time

import fsspec

from tests.convert4tests import convert_to_store
from tests.data_retrieval import (
    S3_CONFIG_REAL,
    S3_OUTPUT_CONFIG_REAL,
    S3_OUTPUT_TEST_DATA_PATH,
    S3_OUTPUT_TEST_DATA_PROTOCOL,
    S3_TEST_DATA_PATH,
    S3_TEST_DATA_PROTOCOL,
    TEST_DATA_PATH,
    load_file_from_s3,
)

test_data_folder = f'{os.getenv("TEST_DATA_FOLDER")}'


def load_legacy_data():
    """
    Download all legacy products (ending with .SAFE/.SEN3) from bucket S3.
    Notice that .99 suffix is for S2 L0 product
    """
    data_mapper = fsspec.get_mapper(f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}", **S3_CONFIG_REAL)

    print(f"Data folder configuration found for S3 storage: {S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}")

    start = time.time()
    os.makedirs(TEST_DATA_PATH, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor() as executor:
        pool = [
            executor.submit(load_file_from_s3, file, data_mapper, TEST_DATA_PATH)
            for file in data_mapper
            if file.split("/")[0].endswith(tuple([".SAFE", ".SEN3", ".99"]))
        ]
        concurrent.futures.wait(pool)

    end = time.time()
    print(f"Finished S3 data retrieval for legacy_product in {end-start}")


def convert_product(conversion_types: dict):
    """
    Convert all products contained in dict, each key refers to a product type among zarr, nc and cog.
    Each product type is associated to a list of fixtures which point to regex product name.
    """
    for key, product_pattern in conversion_types.items():
        for product in product_pattern:
            # arguments_for_conversion = [product, "safe", key]
            # Construct the command to call convert4tests.py with the desired arguments
            # command = ["python", "tests/convert4tests.py"] + arguments_for_conversion

            # Call convert4tests.py with subprocess
            # subprocess.run(command)
            convert_to_store(product, "safe", key)
            if key != "nc":
                # Zip the new product type converted
                product = glob.glob(os.path.join(test_data_folder, f"*.{key}"))[0]
                logging.info("Zipping file : %s", product)
                shutil.make_archive(product, "zip", product)

                # Delete the zarr/cog/nc file
                try:
                    shutil.rmtree(product)
                    logging.info(f"Successfully deleted {product}")
                except Exception as e:
                    logging.error(f"Error deleting {product}: {e}")


def upload_zip_files_to_s3(local_folder):
    """
    Upload zip files which are converted legacy product (in zarr/cog/nc)
    """
    # Get a list of all zip files in the local folder
    zip_files = [file for file in os.listdir(local_folder) if file.endswith(".zip")]

    # Create the S3 URL for the destination folder
    s3_url = f"{S3_OUTPUT_TEST_DATA_PROTOCOL}://{S3_OUTPUT_TEST_DATA_PATH}"

    # Create a filesystem mapper for the S3 bucket
    s3_mapper = fsspec.get_mapper(s3_url, **S3_OUTPUT_CONFIG_REAL)

    # Upload each zip file to the S3 folder
    for zip_file in zip_files:
        logging.info("Uploading zip file %s on output bucket %s", zip_file, S3_OUTPUT_TEST_DATA_PATH)
        s3_path = os.path.join(s3_mapper.root, zip_file)
        local_file_path = os.path.join(local_folder, zip_file)
        s3_mapper.fs.upload(local_file_path, s3_path)


def main():
    if len(sys.argv) > 1:
        product_types = list(sys.argv)
    else:
        product_types = ["nc", "zarr"]

    logging.info("Downloading legacy products (SAFE/SEN3) from bucket")
    # load_legacy_data()
    safe_to_nc = [  # "S1_L2_OCN_IW", "S1_L2_OCN_SM", "S2_L1_C",
        "S2_L2_A",
        "S3_L1_OL",
        "S3_L2_OL_LFR",
        "S3_L1_SL",
        "S3_L2_SL",
    ]

    safe_to_zarr = [
        "S1_L0_EW",
        "S1_L0_IW",
        "S1_L0_SM",
        "S1_L0_WV",
        "S1_L1_SLC",
        "S1_L1_GRD",
        "S1_L2_OCN_IW",
        "S1_L2_OCN_SM",
        "S2_L0",
        "S2_L1_C",
        "S2_L2_A",
        "S3_L0_SR",
        "S3_L0_MW",
        "S3_L0_OL",
        "S3_L1_OL",
        "S3_L2_OL_LFR",
        "S3_L0_SL",
        "S3_L1_SL",
        "S3_L2_SL",
    ]

    safe_to_cog = [
        "S1_L1_GRD",
        "S1_L2_OCN_IW",
        "S1_L1_SLC",
        "S1_L2_OCN_SM",
        "S2_L1_C",
        "S2_L2_A",
        "S3_L1_OL",
        "S3_L2_OL_LFR",
        "S3_L1_SL",
        "S3_L2_SL",
    ]

    conversion_dict = {"nc": safe_to_nc, "zarr": safe_to_zarr, "cog": safe_to_cog}

    logging.info("Conversion of legacy products to zarr/nc/cog format")
    conversion_dict_filtered = {k: v for k, v in conversion_dict.items() if k in product_types}
    convert_product(conversion_dict_filtered)

    logging.info("Upload zipped converted product on output bucket at %s", S3_OUTPUT_TEST_DATA_PATH)


if __name__ == "__main__":
    main()
