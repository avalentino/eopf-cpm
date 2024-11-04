import tempfile

import pytest

from eopf.exceptions.errors import EOStoreFactoryNoRegisteredStoreError
from eopf.store.netcdf3 import EONetCDFStore3
from eopf.store.store_factory import EOStoreFactory


@pytest.mark.unit
@pytest.mark.parametrize("format, expected_type", [("netcdf", EONetCDFStore3)])
def test_store_factory(format, expected_type):
    factory = EOStoreFactory
    store = factory.get_product_store_by_format(format)
    assert store == expected_type

    with pytest.raises(EOStoreFactoryNoRegisteredStoreError):
        store = factory.get_product_store_by_format("false_format")

    with tempfile.NamedTemporaryFile(suffix=".nc") as temp_file:
        store = factory.get_product_store_by_file(temp_file.name)
        assert store == expected_type

    with pytest.raises(EOStoreFactoryNoRegisteredStoreError):
        store = factory.get_product_store_by_file("file.false")
