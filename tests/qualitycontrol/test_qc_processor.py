import os

import pytest

from eopf.exceptions import EOQCConfigMissing, InvalidProductError
from eopf.product.eo_product import EOProduct
from eopf.qualitycontrol.eo_qc_processor import EOQCProcessor


@pytest.fixture
def eoqcProcessorFakeConfig(EMBEDED_TEST_DATA_FOLDER):
    qc_processor = EOQCProcessor(
        identifier="fakeproc",
        config_folder=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol"),
    )
    return qc_processor


"""
Unit tests

"""


@pytest.mark.unit
def test_EOQCProcessor_init():
    eoqc = EOQCProcessor()
    assert eoqc is not None


@pytest.mark.unit
def test_EOQCProcessor_noproducttype(eoqcProcessorFakeConfig):
    product = EOProduct("my_product")
    product.product_type = ""
    with pytest.raises(InvalidProductError):
        eoqcProcessorFakeConfig.check(product)


@pytest.mark.unit
def test_EOQCProcessor_wrongproductType(eoqcProcessorFakeConfig):
    product = EOProduct("my_product")
    product.product_type = "machinbidule"
    with pytest.raises(EOQCConfigMissing):
        eoqcProcessorFakeConfig.check(product)


@pytest.mark.unit
def test_EOQCProcessor_direct_config_load(EMBEDED_TEST_DATA_FOLDER):
    qc_processor = EOQCProcessor(
        identifier="fakeproc",
        config_folder=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol"),
        config_path=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol", "FAKEONE_checklist.json"),
    )
    assert qc_processor is not None


@pytest.mark.unit
def test_EOQCProcessor_direct_config_load_with_replaced(EMBEDED_TEST_DATA_FOLDER):
    qc_processor = EOQCProcessor(
        identifier="fakeproc",
        config_folder=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol"),
        config_path=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol", "FAKEONEREPL_checklist.json"),
        parameters={"V_MIN": 0},
    )
    assert qc_processor is not None


@pytest.mark.unit
def test_EOQCProcessor_direct_config_load_with_replaced_error(EMBEDED_TEST_DATA_FOLDER):
    with pytest.raises(KeyError):
        EOQCProcessor(
            identifier="fakeproc",
            config_folder=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol"),
            config_path=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol", "FAKEONEREPL_checklist.json"),
            parameters={},
        )


@pytest.mark.unit
def test_EOQCProcessor_check(fake_product, EMBEDED_TEST_DATA_FOLDER):
    qc_processor = EOQCProcessor(
        identifier="fakeproc",
        config_folder=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol"),
        config_path=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol", "FAKEONE_checklist.json"),
        write_report=False,
        update_attrs=True,
    )
    assert qc_processor is not None
    res_product = qc_processor.check(fake_product)
    assert res_product is not None
    assert "quality" in res_product
    print(res_product.quality.attrs)
