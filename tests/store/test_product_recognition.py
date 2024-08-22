import pytest
from eopf.common.file_utils import AnyPath
from pathlib import Path
import os.path as osp
import eopf
from eopf.store.safe import EOSafeStore
from eopf.store.zarr import EOZarrStore

@pytest.mark.unit
def test_recognize_s3_product_with_pr_factory(
    input_path: str,
    OUTPUT_DIR: str,
):
    """
    Recognize the mapping linked to an S3 product by defining a "function_uid" attribute in the 
    "recognition" attribute of the mappings. The product recognition factory will pick the right function 
    from the factory thanks to the function identifier (function_uid) contained in the mapping, launch the
    function to see if the current mapping matches the input product and then return a boolean according 
    to the result.
    """
    input_product = AnyPath("/home/mcolinde/Documents/DPR/CPM/data/products_to_validate/S3A_OL_0_EFR____20210629T044945_20210629T045145_20210629T061945_0119_073_247______LN1_O_NR_002.SEN3")

    with EOSafeStore(url=input_product).open(
        mode=eopf.common.constants.OpeningMode.OPEN
    ) as st:

        product = st.load("S3B_OL_1_EFR")
    
    assert product