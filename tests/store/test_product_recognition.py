import os
import os.path as osp

import pytest
from pytest_lazyfixture import lazy_fixture

from eopf.common.file_utils import AnyPath
from eopf.store.mapping_factory import EOPFMappingFactory
from eopf.store.mapping_manager import EOPFMappingManager
from eopf.store.safe import EOSafeStore


@pytest.mark.unit
@pytest.mark.parametrize(
    "product_path",
    [
        (lazy_fixture("S3_OL_1")),
    ],
)
def test_recognize_s3_product_with_pr_factory(product_path):
    """
    Test the product recognition mechanism: this mechanism is used inside the mapping_factory in order to
    recognize the mapping linked to an S3 product by defining a "function_uid" attribute in the "recognition"
    attribute of the mappings. The product recognition factory will pick the right function from the factory
    thanks to the function identifier (function_uid) contained in the mapping, launch the function to see if
    the current mapping matches the input product and then return a boolean according to the result.

    A fake mapping file using the recognition attribute "function_uid" has been created to test the mechanism:
    -> eopf-cpm/tests/data/store/mapping_factory/test_custom_mappings/S03OLCEFR.json

    """
    path_to_fake_mapping_file = AnyPath(
        osp.join(
            os.getcwd(),
            "tests",
            "data",
            "store",
            "mapping_factory",
            "test_custom_mappings",
            "S03OLCEFR_test.json",
        ),
    )

    # Register the test mapping file in a mapping factory
    my_mapping_factory = EOPFMappingFactory(mapping_path=path_to_fake_mapping_file)

    ss = EOSafeStore(product_path, mapping_manager=EOPFMappingManager(mapping_factory=my_mapping_factory))
    product = ss.load("S3A_OL_1_EFR")

    assert product
