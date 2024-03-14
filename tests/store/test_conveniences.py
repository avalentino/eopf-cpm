import pytest
from hypothesis import given
from hypothesis import strategies as st

from eopf import EONetCDFStore, EOProduct, EOZarrStore, convert
from eopf.common.constants import OpeningMode
from eopf.exceptions.errors import EOStoreProductAlreadyExistsError
from eopf.product.conveniences import init_product
from tests.store.test_product_store import _FILES, _FORMAT
from tests.utils import couple_combinaison_from


@pytest.mark.unit
@given(
    st.sampled_from(couple_combinaison_from(elements=[EOZarrStore, EONetCDFStore])),
)
def test_convert(dask_context, read_write_stores):
    cls_read_store, cls_write_store = read_write_stores
    read_store = cls_read_store(_FILES[f"{_FORMAT[cls_read_store]}0"])
    write_store = cls_write_store(_FILES[f"{_FORMAT[cls_write_store]}1"])

    product = init_product("a_product")
    with product.open(
        mode=OpeningMode.CREATE_OVERWRITE,
        storage_driver=cls_read_store,
        url=_FILES[f"{_FORMAT[cls_read_store]}0"],
    ):
        product.write()
    convert(read_store, write_store, target_kwargs={"mode": OpeningMode.CREATE_OVERWRITE})
    new_product = EOProduct("new_one")
    with new_product.open(mode=OpeningMode.OPEN, storage_driver=cls_write_store, url=write_store.url):
        print(new_product._url)
        print(cls_read_store)
        print(cls_write_store)
        new_product["measurements"]
        new_product["coordinates"]
        new_product.measurements
        new_product.coordinates


@pytest.mark.unit
@pytest.mark.parametrize(
    "store, file",
    [
        (EONetCDFStore, _FILES["netcdf"]),
        (EOZarrStore, _FILES["zarr"]),
    ],
)
def test_create_already_exists(store, file):
    product = init_product("a_product")
    with product.open(mode=OpeningMode.CREATE_OVERWRITE, storage_driver=store, url=_FILES[f"{_FORMAT[store]}0"]):
        product.write()
    product = init_product("a_product")
    with pytest.raises(EOStoreProductAlreadyExistsError):
        with product.open(mode=OpeningMode.CREATE, storage_driver=store, url=_FILES[f"{_FORMAT[store]}0"]):
            product.write()
    product = init_product("a_product")
    with product.open(mode=OpeningMode.CREATE_OVERWRITE, storage_driver=store, url=_FILES[f"{_FORMAT[store]}0"]):
        product.write()


# TODO : working in test_product_store but not here
# @pytest.mark.unit
# @given(
#     st.sampled_from(couple_combinaison_from(elements=[EOZarrStore, EONetCDFStore])),
# )
# def test_convert_file(dask_context, read_write_stores):
#     cls_read_store, cls_write_store = read_write_stores
#     read_store = cls_read_store(_FILES[f"{_FORMAT[cls_read_store]}0"])
#     print(_FILES[f"{_FORMAT[cls_read_store]}0"])
#     print(_FILES[f"{_FORMAT[cls_write_store]}0"])
#     # write_store = cls_write_store(_FILES[f"{_FORMAT[cls_write_store]}1"])
#
#     product = init_product("a_product", storage=read_store)
#     with product.open(mode="w"):
#         product.write()
#     convert_file(_FILES[f"{_FORMAT[cls_read_store]}0"], _FILES[f"{_FORMAT[cls_write_store]}0"])
#     # new_product = EOProduct(
#     #    "new_one",
#     #    storage=convert_file(_FILES[f"{_FORMAT[cls_read_store]}0"], _FILES[f"{_FORMAT[cls_write_store]}1"]),
#     # )
#     # with new_product.open(mode="r"):
#     #    new_product["measurements"]
#     #    new_product["coordinates"]
