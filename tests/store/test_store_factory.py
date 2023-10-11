import json

import pytest
from pytest_lazyfixture import lazy_fixture

from eopf.exceptions.errors import (
    EOStoreFactoryNoRegisteredStoreError,
    MappingMissingError,
)
from eopf.store.mapping_factory import EOMappingFactory
from eopf.store.netcdf import EONetCDFStore
from eopf.store.store_factory import EOStoreFactory


@pytest.mark.unit
@pytest.mark.parametrize("filename, format, expected_type", [("netcdf.nc", "netcdf", EONetCDFStore)])
def test_store_factory(filename, format, expected_type):
    factory = EOStoreFactory
    store = factory.get_product_store_by_file(filename)(filename)
    assert isinstance(store, expected_type)

    store = factory.get_product_store_by_file(filename)(filename)
    assert isinstance(store, EONetCDFStore)

    with pytest.raises(EOStoreFactoryNoRegisteredStoreError):
        store = factory.get_product_store_by_format("false_format")

    with pytest.raises(EOStoreFactoryNoRegisteredStoreError):
        store = factory.get_product_store_by_file("file.false")


@pytest.mark.unit
@pytest.mark.parametrize(
    "filename, mapping_path",
    [
        (
            "S3A_OL_1_EFR_____LN1_O_NT_002.SEN3",
            lazy_fixture("S3_OL_1_MAPPING"),
        ),
    ],
)
def test_mapping_factory(filename, mapping_path):
    factory = EOMappingFactory()
    mapping = factory.get_mapping(filename)
    with open(mapping_path) as f:
        assert mapping == json.load(f)

    assert factory.guess_can_read({}, "", factory.FILENAME_RECO) is False

    with pytest.raises(MappingMissingError):
        factory.get_mapping("false_false")
