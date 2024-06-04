import pytest

from eopf.product.testing.datatree_samples import (
    check_datatree_sample,
    create_datatree_sample,
)


@pytest.mark.unit
def test_sample() -> None:
    dt = create_datatree_sample()
    check_datatree_sample(dt)
