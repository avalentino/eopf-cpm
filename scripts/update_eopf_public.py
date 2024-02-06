import concurrent.futures
import glob
import logging
import os
import shutil
import sys
import time
from pathlib import Path

import fsspec

from tests.convert4tests import convert_to_other_store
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


def convert_product(conversion_types: dict, conversion_folder: str):
    """
    Convert all products contained in dict, each key refers to a product type among zarr, nc and cog.
    Each product type is associated to a list of fixtures which point to regex product name.
    """
    for key, product_pattern in conversion_types.items():
        for product in product_pattern:
            # Call convert_to_other_store() from convert4tests.py in order to convert
            convert_to_other_store(product, "safe", key)

            product_path = glob.glob(os.path.join(test_data_folder, f"*.{key}"))
            if key != "nc":
                # Zip the new product type converted

                product_name = product_path[0].split("/")[-1]
                logging.info("Zipping file : %s", product_name)
                shutil.make_archive(os.path.join(conversion_folder, product_name), "zip", product_path[0])

                # Delete the zarr/cog/nc file
                try:
                    shutil.rmtree(product_path)
                    logging.info(f"Successfully deleted {product_path}")
                except Exception as e:
                    logging.error(f"Error deleting {product_name}: {e}")
            else:
                for product_nc in product_path:
                    product_nc_name = product_nc.split("/")[-1]
                    shutil.move(product_nc, os.path.join(conversion_folder, product_nc_name))


def upload_zip_and_nc_files_to_s3(local_folder):
    """
    Upload zip files which are converted legacy product (in zarr/cog/nc)
    """
    # Get a list of all zip files in the local folder
    zip_nc_files = [file for file in os.listdir(local_folder) if file.endswith(tuple([".zip", ".nc"]))]

    # Create the S3 URL for the destination folder
    s3_url = f"{S3_OUTPUT_TEST_DATA_PROTOCOL}://{S3_OUTPUT_TEST_DATA_PATH}"

    # Create a filesystem mapper for the S3 bucket
    s3_mapper = fsspec.get_mapper(s3_url, **S3_OUTPUT_CONFIG_REAL)

    # Upload each zip file to the S3 folder
    for zip_file in zip_nc_files:
        logging.info("Uploading zip file %s on output bucket %s", zip_file, S3_OUTPUT_TEST_DATA_PATH)
        s3_path = os.path.join(s3_mapper.root, zip_file)
        local_file_path = os.path.join(local_folder, zip_file)
        s3_mapper.fs.upload(local_file_path, s3_path)


def main():
    if len(sys.argv) > 1:
        product_types = list(sys.argv)
    else:
        product_types = ["zarr", "nc"]

    logging.info("Downloading legacy products (SAFE/SEN3) from bucket")
    load_legacy_data()

    safe_to_nc = [
        "S1_L2_OCN_IW",
        "S1_L2_OCN_SM",
        "S2_L1_C",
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

    conversion_folder_path = Path(os.path.join(TEST_DATA_PATH, "convert_folder"))
    conversion_folder_path.mkdir(exist_ok=True)
    convert_product(conversion_dict_filtered, conversion_folder_path)

    logging.info("Upload zipped converted product on output bucket at %s", S3_OUTPUT_TEST_DATA_PATH)
    upload_zip_and_nc_files_to_s3(os.path.join(TEST_DATA_PATH, conversion_folder_path))


if __name__ == "__main__":
    main()
