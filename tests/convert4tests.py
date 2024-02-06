import glob
import os
import sys
from time import perf_counter

from eopf.store.cog import EOCogStore
from eopf.store.conveniences import convert
from eopf.store.netcdf import EONetCDFStore
from eopf.store.safe import EOSafeStore
from eopf.store.zarr import EOZarrStore


def convert_to_other_store(input_product_type, source_store, target_store):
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


if __name__ == "__main__":
    # get command line arguments
    input_product_type = sys.argv[1]
    source_store = sys.argv[2]
    target_store = sys.argv[3]
    convert_to_other_store(input_product_type, source_store, target_store)
