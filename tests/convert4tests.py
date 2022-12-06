from eopf.product.store import EOSafeStore, EOZarrStore, EOCogStore, EONetCDFStore, convert
import glob
import sys
import os

legacy_data_path = f'{os.getenv("TEST_DATA_FOLDER")}/'
supported_legacy = {
    "S1_L0": "S1[A|B]_IW_RAW*[SAFE|zip]",
    "S1_L1_GRDH": "S1[A|B]_IW_GRDH*[SAFE|zip]",
    "S1_L1_SLC": "S1[A|B]_IW_SLC*[SAFE|zip]",
    "S1_L2_OCN_SM" : "S1[A|B]_S3_OCN*[SAFE|zip]",
    "S1_L2_OCN_IW": "S1[A|B]_IW_OCN*[SAFE|zip]",
    "S2_L0": "S2[A|B]_OPER_PRD_MSIL0*",
    "S2_L1C": "S2[A|B]_MSIL1C*[SAFE|zip]",
    "S2_L2A": "S2[A|B]_MSIL2A*[SAFE|zip]",
    "S3_OL_0": "S3[A|B]_OL_0*[SEN3|zip]",
    "S3_OL_1": "S3[A|B]_OL_1*[SEN3|zip]",
    "S3_OL_2": "S3[A|B]_OL_2*[SEN3|zip]",
    "S3_SYN" : "S3[A|B]_SY_2*[SEN3|zip]",
    "S3_SL_0": "S3[A|B]_SL_0*[SEN3|zip]",
    "S3_SL_1": "S3[A|B]_SL_1*[SEN3|zip]",
    "S3_SL_2": "S3[A|B]_SL_2*[SEN3|zip]",
    "S3_SR_1": "S3[A|B]_SR_1_SRA*[SEN3|zip]",
    "S3_SR_2": "S3[A|B]_SR_2_LAN*[SEN3|zip]",
}
supported_stores = {
    "zarr": EOZarrStore,
    "cog": EOCogStore,
    "netcdf": EONetCDFStore,
}

legacy_prod = sys.argv[1]
target_store = sys.argv[2]
legacy_products = glob.glob(legacy_data_path + supported_legacy[legacy_prod])
from time import perf_counter
if legacy_prod in ["S1_L0", "S3_SL_0", "S3_OL_0", "S2_L0"] and supported_stores[target_store] in [EOCogStore, EONetCDFStore]:
    print(f"{legacy_prod} to {target_store} not supported")
else:
    for product in legacy_products:
        if ".zip" in product:
            product = "zip::" + product
        else:
            safe_store = EOSafeStore(product)
            # Remove old extensions (.SAFE or .zip)
            product = product.replace(".SAFE", "")
            product = product.replace(".zip", "")
            # Create output product name, by adding target store extension
            out_product = f"{product.split('/')[-1]}.{target_store}"
            print(f"{product} conversion to {target_store} started!")
            start = perf_counter()
            convert(safe_store, supported_stores[target_store](out_product))
            print(f"{product} conversion to {target_store} finished!, time: {perf_counter() - start}")