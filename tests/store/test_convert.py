import pytest
from pytest_lazyfixture import lazy_fixture

from eopf import EOSafeStore, EOZarrStore, convert
from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.exceptions.errors import EOStoreProductAlreadyExistsError


@pytest.mark.unit
@pytest.mark.need_files
@pytest.mark.parametrize(
    "input_path",
    [
        (lazy_fixture("S3_OL_1")),
    ],
)
def test_convert(
    input_path: str,
    OUTPUT_DIR: str,
):
    convert(input_path, OUTPUT_DIR)
    products = AnyPath.cast(OUTPUT_DIR).glob("S03OLCEFR*")
    assert len(products) > 0
    measurements = products[0].glob("measurements")
    assert len(measurements) == 1
    products[0].rm(recursive=True)


@pytest.mark.unit
@pytest.mark.need_files
@pytest.mark.parametrize(
    "input_path",
    [
        (lazy_fixture("S3_OL_1")),
    ],
)
def test_create_already_exists(
    input_path: str,
    OUTPUT_DIR: str,
):
    read_store = EOSafeStore(input_path)
    read_store.open()
    eop = read_store.load()
    read_store.close()
    write_store = EOZarrStore(OUTPUT_DIR)
    write_store.open(mode=OpeningMode.CREATE_OVERWRITE)
    write_store["sample_product"] = eop
    write_store.close()
    product = AnyPath.cast(OUTPUT_DIR) / "sample_product.zarr"
    assert product.exists() is True
    write_store = EOZarrStore(OUTPUT_DIR)
    write_store.open(mode=OpeningMode.CREATE)
    with pytest.raises(EOStoreProductAlreadyExistsError):
        write_store["sample_product"] = eop
    product.rm(recursive=True)
