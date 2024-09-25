import pytest

from eopf.exceptions.errors import EOStoreFactoryNoRegisteredStoreError
from eopf.store.netcdf import EONetCDFStore
from eopf.store.store_factory import EOStoreFactory


@pytest.mark.unit
@pytest.mark.parametrize("filename, format, expected_type", [("netcdf.nc", "netcdf", EONetCDFStore)])
def test_store_factory(filename, format, expected_type):
    factory = EOStoreFactory
    store = factory.get_product_store_by_format(format)(filename)
    assert isinstance(store, expected_type)

    with pytest.raises(EOStoreFactoryNoRegisteredStoreError):
        store = factory.get_product_store_by_format("false_format")

    with pytest.raises(EOStoreFactoryNoRegisteredStoreError):
        store = factory.get_product_store_by_file("file.false")
