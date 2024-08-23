import pytest
import os
from eopf.common.file_utils import AnyPath
from pathlib import Path
import os.path as osp
import eopf
from eopf.store.safe import EOSafeStore
from eopf.store.zarr import EOZarrStore

from eopf.store.mapping_factory import EOPFMappingFactory
from eopf.store.mapping_manager import EOPFMappingManager


@pytest.mark.unit
def test_recognize_s3_product_with_pr_factory():
    """
    Recognize the mapping linked to an S3 product by defining a "function_uid" attribute in the 
    "recognition" attribute of the mappings. The product recognition factory will pick the right function 
    from the factory thanks to the function identifier (function_uid) contained in the mapping, launch the
    function to see if the current mapping matches the input product and then return a boolean according 
    to the result.
    """
    USE_REMOTE_PRODUCT = False

    product_name = "S3A_OL_0_EFR____20221101T162118_20221101T162318_20221101T180111_0119_091_311______PS1_O_NR_002.SEN3"

    if USE_REMOTE_PRODUCT:
        path = osp.join("s3://cpm-input/cpm/s03", product_name)
        S3_CONFIG = dict(
            key=os.environ.get("S3_KEY"),
            secret=os.environ.get("S3_SECRET"),
            client_kwargs=dict(endpoint_url="https://s3.sbg.perf.cloud.ovh.net", region_name="sbg"),
        )
        product_url = AnyPath(path, **dict(S3_CONFIG))
    else:
        local_path = "/home/mcolinde/Documents/DPR/CPM/data/products_to_validate/"
        product_url = osp.join(local_path, product_name)
    
    path_to_fake_mapping_file =  osp.abspath(os.path.join(os.getcwd(), 'tests', 'data', 'test_mapping', 'S03OLCEFR.json'))
    
    # Register the test mapping file in a mapping factory
    my_mapping_factory = EOPFMappingFactory(default_mappings=False)
    my_mapping_factory.register_mapping(path_to_fake_mapping_file)
    
    ss = EOSafeStore(product_url, mapping_manager=EOPFMappingManager(mapping_factory=my_mapping_factory))
    product = ss.load("S3A_OL_1_EFR")
    
    # Create a new SafeStore based on this mapping factory and then open input product with this new SafeStore
    # with EOSafeStore(url=product_url, mapping_manager=EOPFMappingManager(mapping_factory=my_mapping_factory)).open(
    #     mode=eopf.common.constants.OpeningMode.OPEN
    # ) as st:
    #     product = st.load("S3B_OL_1_EFR")
    
    assert product