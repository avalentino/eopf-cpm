import pytest

from eopf.product.conveniences import open_eop_datatree
from eopf.product.testing.datatree_samples import check_datatree_sample


#@pytest.mark.unit
#def test_open_datatree() -> None:
#    dt = open_eop_datatree("tests/triggering/data/sample.zarr")
#    check_datatree_sample(dt)
#    assert dt["measurements/coarse/var1"].chunks is not None
#
#    dt = open_eop_datatree("tests/triggering/data/sample.zip")
#    check_datatree_sample(dt)
#    assert dt["measurements/coarse/var1"].chunks is not None


