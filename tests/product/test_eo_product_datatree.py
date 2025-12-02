import pytest

from eopf.product.datatree_product_validation import product_to_model
from eopf.product.datatree_validation import ValidationMode
from eopf.product.eo_product import EOProduct
from tests.common.test_dtree_utils import compare_dtrees


@pytest.mark.unit
def test_eoproduct_to_datatree(fake_quality_product, fake_quality_datatree):
    assert fake_quality_product
    print(product_to_model(fake_quality_product).model_dump_json(indent=4, exclude_unset=True))
    assert fake_quality_product.is_valid(validation_mode=ValidationMode.FULL)
    assert fake_quality_datatree
    converted_eoproduct_to_dtree = fake_quality_product.to_datatree()
    # Datatree don't have the assets that comes from shortnames
    converted_eoproduct_to_dtree.attrs["stac_discovery"]["assets"] = {}
    compare_dtrees(converted_eoproduct_to_dtree, fake_quality_datatree)
    # Dtree to eoproduct
    converted_dtree_to_eoproduct = EOProduct.from_datatree(fake_quality_datatree)
    print("converted_dtree_to_eoproduct")
    print(repr(converted_dtree_to_eoproduct))
    print("origin_eoproduct")
    print(repr(fake_quality_product))

    assert converted_dtree_to_eoproduct == fake_quality_product
    assert converted_dtree_to_eoproduct.is_valid(validation_mode=ValidationMode.FULL)
