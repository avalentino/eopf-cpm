import pytest
from hypothesis import given
from hypothesis import strategies as st

from eopf import EONetCDFStore, EOProduct, EOZarrStore, convert
from eopf.common.constants import OpeningMode
from eopf.product.conveniences import init_product
from eopf.store.conveniences import open_store
from tests.store.test_product_store import _FILES, _FORMAT
from tests.utils import couple_combinaison_from


@pytest.mark.unit
@given(
    st.sampled_from(couple_combinaison_from(elements=[EOZarrStore, EONetCDFStore])),
)
def test_convert(dask_client_all, read_write_stores):
    cls_read_store, cls_write_store = read_write_stores
    read_store = cls_read_store(_FILES[f"{_FORMAT[cls_read_store]}0"])
    write_store = cls_write_store(_FILES[f"{_FORMAT[cls_write_store]}1"])

    product = init_product("a_product", storage_driver=cls_read_store, url=_FILES[f"{_FORMAT[cls_read_store]}0"])
    with open_store(product, mode=OpeningMode.CREATE):
        product.write()
    convert(read_store, write_store)
    new_product = EOProduct("new_one", storage_driver=cls_write_store, url=write_store.url)
    with open_store(new_product, mode=OpeningMode.OPEN):
        new_product["measurements"]
        new_product["coordinates"]


# TODO : working in test_product_store but not here
# @pytest.mark.unit
# @given(
#     st.sampled_from(couple_combinaison_from(elements=[EOZarrStore, EONetCDFStore])),
# )
# def test_convert_file(dask_client_all, read_write_stores):
#     cls_read_store, cls_write_store = read_write_stores
#     read_store = cls_read_store(_FILES[f"{_FORMAT[cls_read_store]}0"])
#     print(_FILES[f"{_FORMAT[cls_read_store]}0"])
#     print(_FILES[f"{_FORMAT[cls_write_store]}0"])
#     # write_store = cls_write_store(_FILES[f"{_FORMAT[cls_write_store]}1"])
#
#     product = init_product("a_product", storage=read_store)
#     with open_store(product, mode="w"):
#         product.write()
#     convert_file(_FILES[f"{_FORMAT[cls_read_store]}0"], _FILES[f"{_FORMAT[cls_write_store]}0"])
#     # new_product = EOProduct(
#     #    "new_one",
#     #    storage=convert_file(_FILES[f"{_FORMAT[cls_read_store]}0"], _FILES[f"{_FORMAT[cls_write_store]}1"]),
#     # )
#     # with open_store(new_product, mode="r"):
#     #    new_product["measurements"]
#     #    new_product["coordinates"]
