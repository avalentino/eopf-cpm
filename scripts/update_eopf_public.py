import concurrent.futures
import glob
import logging
import os
import shutil
import sys
import time
from pathlib import Path
from time import perf_counter

import fsspec

from eopf.store.cog import EOCogStore
from eopf.store.conveniences import convert
from eopf.store.netcdf import EONetCDFStore
from eopf.store.safe import EOSafeStore
from eopf.store.zarr import EOZarrStore

S3_CONFIG_REAL = dict(
    key=os.environ.get("S3_KEY"),
    secret=os.environ.get("S3_SECRET"),
    client_kwargs=dict(endpoint_url=os.environ.get("S3_URL"), region_name=os.environ.get("S3_REGION")),
)
S3_OUTPUT_CONFIG_REAL = dict(
    key=os.environ.get("S3_OUTPUT_KEY"),
    secret=os.environ.get("S3_OUTPUT_SECRET"),
    client_kwargs=dict(endpoint_url=os.environ.get("S3_OUTPUT_URL"), region_name=os.environ.get("S3_OUTPUT_REGION")),
)

S3_TEST_DATA_PROTOCOL, S3_TEST_DATA_PATH = fsspec.core.split_protocol(os.environ.get("S3_TEST_DATA_FOLDER", ""))
S3_OUTPUT_TEST_DATA_PROTOCOL, S3_OUTPUT_TEST_DATA_PATH = fsspec.core.split_protocol(
    os.environ.get("S3_OUTPUT_TEST_DATA_FOLDER", ""),
)

PARENT_DATA_PATH = os.path.abspath(os.path.join(os.path.abspath(os.path.dirname(__file__)), ".."))
TEST_DATA_PATH = os.path.join(PARENT_DATA_PATH, os.path.abspath(os.environ.get("TEST_DATA_FOLDER", "data")))

test_data_folder = f'{os.getenv("TEST_DATA_FOLDER")}'


def load_file_from_s3(filename, data_mapper, dest_path):
    real_path = os.path.join(data_mapper.root, filename)
    real_dest_path = os.path.join(dest_path, filename)
    dir_file_name = os.path.dirname(real_path)
    if not os.path.isfile(real_dest_path):
        os.makedirs(dir_file_name, exist_ok=True)
        data_mapper.fs.get(real_path, real_dest_path)


def convert_to_other_store(input_product_type: str, source_store: str, target_store: str):
    """
    Convert a product using a pattern from an input store to another
    """

    test_data_folder = f'{os.getenv("TEST_DATA_FOLDER")}/'
    test_only_one_product = f'{os.getenv("TEST_ONLY_ONE_PRODUCT")}/'
    product_types = {
        "S1_L0_IW": "S1[A|B|C|D]_IW_RAW*",
        "S1_L0_EW": "S1[A|B|C|D]_EW_RAW*",
        "S1_L0_SM": "S1[A|B|C|D]_S[1-6]_RAW*",
        "S1_L0_WV": "S1[A|B|C|D]_WV_RAW*",
        "S1_L1_GRD": "S1[A|B|C|D]_IW_GRD*",
        "S1_L1_SLC": "S1[A|B|C|D]_IW_SLC*",
        "S1_L2_OCN_SM": "S1[A|B|C|D]_S3_OCN*",
        "S1_L2_OCN_IW": "S1[A|B|C|D]_IW_OCN*",
        "S2_L0": "S2[A|B|C|D]_OPER_MSI_L0*",
        "S2_L1_C": "S2[A|B|C|D]_MSIL1C*",
        "S2_L2_A": "S2[A|B|C|D]_MSIL2A*",
        "S3_L0_OL": "S3[A|B|C|D]_OL_0*",
        "S3_L0_SL": "S3[A|B|C|D]_SL_0*",
        "S3_L0_MW": "S3[A|B|C|D]_MW_0*",
        "S3_L0_SR": "S3[A|B|C|D]_SR_0*",
        "S3_L1_OL": "S3[A|B|C|D]_OL_1*",
        "S3_L2_OL": "S3[A|B|C|D]_OL_2*",
        "S3_L2_OL_LFR": "S3[A|B|C|D]_OL_2_LFR_*",
        "S3_L2_SYN": "S3[A|B|C|D]_SY_2*",
        "S3_L0_SL": "S3[A|B|C|D]_SL_0*",
        "S3_L1_SL": "S3[A|B|C|D]_SL_1*",
        "S3_L2_SL": "S3[A|B|C|D]_SL_2*",
        "S3_L1_SR": "S3[A|B|C|D]_SR_1_SRA*",
        "S3_L2_SR": "S3[A|B|C|D]_SR_2_LAN*",
    }

    supported_stores = {
        "safe": EOSafeStore,
        "zarr": EOZarrStore,
        "cog": EOCogStore,
        "nc": EONetCDFStore,
    }

    # check command line arguments
    if input_product_type not in product_types:
        print(f"Product type {input_product_type} is not among supported_product_type {product_types}")
        os._exit(0)

    if source_store not in supported_stores:
        print(f"Source store {source_store} is not among supported stores: {supported_stores.keys()}")
        os._exit(0)

    if target_store not in supported_stores:
        print(f"Target store {target_store} is not among supported stores: {supported_stores.keys()}")
        os._exit(0)

    # check if the conversion is supported
    if input_product_type in [
        "S1_L0_IW",
        "S1_L0_EW",
        "S1_L0_SM",
        "S1_L0_WV",
        "S3_SL_0",
        "S3_OL_0",
        "S2_L0",
    ] and target_store in ["nc", "cog"]:
        print(f"{input_product_type} to {supported_stores[target_store]} not supported")
        os._exit(0)

    if input_product_type in ["S1_L1_SLC", "S1_L1_GRD"] and target_store == "nc":
        print(f"{input_product_type} to {supported_stores[target_store]} not supported")
        os._exit(0)

    # compute the input product extension based on the source store
    if source_store == "safe":
        if input_product_type.startswith("S3"):
            input_product_regex = product_types[input_product_type] + "[SEN3|zip]"
        elif input_product_type == "S2_L0":
            input_product_regex = product_types[input_product_type]
        else:
            input_product_regex = product_types[input_product_type] + "[SAFE|zip]"
    elif source_store == "zarr":
        input_product_regex = product_types[input_product_type] + "zarr"
    else:
        print("Source store can only be the EOSafeStore or EOZarrStore, others are not supported")
        os._exit(0)

    # remove trailing / to avoid problems when joining paths
    if test_data_folder.endswith("/"):
        test_data_folder = test_data_folder[:-1]

    # get input products
    glob_path = os.path.join(test_data_folder, input_product_regex)
    input_products = glob.glob(glob_path)
    if len(input_products) == 0:
        print(f"No {input_product_regex} was found in {test_data_folder}")
    if test_only_one_product:
        # print("Only one product will be tested as specifid by env var TEST_ONLY_ONE_PRODUCT")
        input_products = input_products[0:1]

    for product in input_products:
        if ".zip" in product:
            input_product_path = "zip::" + product
        else:
            input_product_path = product
        reading_store = supported_stores[source_store](input_product_path)

        # remove trailing separators
        if input_product_path[-1] == os.sep:
            input_product_path = input_product_path[:-1]
        # remove zip extension
        if input_product_path[-3:] == "zip":
            output_product_path = input_product_path[5:-4]
        else:
            output_product_path = input_product_path
        # determine output product extension
        if output_product_path[-4:] in ["SAFE", "SEN3"]:
            output_product_path = output_product_path[:-4] + target_store
        elif output_product_path[-4:] == "zarr":
            if os.path.basename(input_product_path)[:2] in ["S1", "S2"]:
                output_product_path = input_product_path[:-4] + "SAFE"
            else:
                output_product_path = input_product_path[:-4] + "SEN3"
        else:
            # no extension remaining
            output_product_path = output_product_path + "." + target_store

        # NetCDF products are files not dirs
        if target_store != "nc":
            os.makedirs(output_product_path, exist_ok=True)
        writing_store = supported_stores[target_store](output_product_path)

        print(f"{product} conversion to {writing_store} started!")
        start = perf_counter()
        convert(reading_store, writing_store)
        print(f"{product} conversion to {writing_store} finished!, time: {perf_counter() - start}")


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


def upload_zip_and_nc_files_to_s3(local_folder: str):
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

    logging.info("Conversion of legacy products to %s format", product_types)
    conversion_dict_filtered = {k: v for k, v in conversion_dict.items() if k in product_types}

    conversion_folder_path = Path(os.path.join(TEST_DATA_PATH, "convert_folder"))
    conversion_folder_path.mkdir(exist_ok=True)
    convert_product(conversion_dict_filtered, conversion_folder_path)

    logging.info("Upload zipped converted product on output bucket at %s", S3_OUTPUT_TEST_DATA_PATH)
    upload_zip_and_nc_files_to_s3(os.path.join(TEST_DATA_PATH, conversion_folder_path))


if __name__ == "__main__":
    main()
