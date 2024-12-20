import os

import pytest

from eopf.common.file_utils import AnyPath
from eopf.exceptions import EOQCConfigMissing, InvalidProductError
from eopf.product.eo_product import EOProduct
from eopf.qualitycontrol.eo_qc_processor import EOQCProcessor


@pytest.fixture
def eoqcProcessorFakeConfig(EMBEDED_TEST_DATA_FOLDER):
    qc_processor = EOQCProcessor(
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
        config_folder=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol"),
        config_path=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol", "FAKEONE_checklist.json"),
    )
    assert qc_processor is not None


@pytest.mark.unit
def test_EOQCProcessor_direct_config_load_with_replaced(EMBEDED_TEST_DATA_FOLDER):
    qc_processor = EOQCProcessor(
        config_folder=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol"),
        config_path=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol", "FAKEONEREPL_checklist.json"),
        parameters={"V_MIN": 0},
    )
    assert qc_processor is not None


@pytest.mark.unit
def test_EOQCProcessor_direct_config_load_with_replaced_error(EMBEDED_TEST_DATA_FOLDER):
    with pytest.raises(KeyError):
        EOQCProcessor(
            config_folder=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol"),
            config_path=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol", "FAKEONEREPL_checklist.json"),
            parameters={},
        )


@pytest.mark.unit
def test_EOQCProcessor_check(fake_quality_product, EMBEDED_TEST_DATA_FOLDER, OUTPUT_DIR):
    report_folder = AnyPath(os.path.join(OUTPUT_DIR, "reports"))
    report_folder.mkdir(exist_ok=True)
    qc_processor = EOQCProcessor(
        config_folder=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol"),
        config_path=os.path.join(EMBEDED_TEST_DATA_FOLDER, "qualitycontrol", "FAKEONE_checklist.json"),
        report_path=report_folder,
        update_attrs=True,
    )
    assert qc_processor is not None
    res_product = qc_processor.check(fake_quality_product)
    assert res_product is not None
    assert "quality" in res_product
    print(res_product.quality.attrs)
    attr_to_check = res_product.quality.attrs
    attr_to_check["qc"]["inspection_date"] = "UTC=2024-12-10T23:17:14"
    assert attr_to_check == {
        "qc": {
            "product_name": "test",
            "product_type": "FAKEONE",
            "qc_config_version": "01.00.00",
            "qc_config_identifier": "FAKEY",
            "inspection_date": "UTC=2024-12-10T23:17:14",
            "global_status": "PASSED",
            "inspections": {
                "fake_inspection": {
                    "id": "fake_inspection",
                    "version": "0.0.1",
                    "thematic": "GENERAL_QUALITY",
                    "description": "validate that orbit number is between value",
                    "status": True,
                    "message": "PASSED: Formula v_min < absolute_orbit < v_max evaluate True on the product test",
                },
                "fake_inspection_bis": {
                    "id": "fake_inspection_bis",
                    "version": "0.0.1",
                    "thematic": "GENERAL_QUALITY",
                    "description": "validate that orbit number is between value",
                    "status": True,
                    "message": "PASSED: Formula v_min < absolute_orbit < v_max evaluate True on the product test",
                },
                "fake_inspection_ter": {
                    "id": "fake_inspection_ter",
                    "version": "0.0.1",
                    "thematic": "GENERAL_QUALITY",
                    "description": "validate that orbit number is between value",
                    "status": True,
                    "message": "PASSED: Formula v_min < absolute_orbit < v_max evaluate True on the product test",
                },
            },
            "start_datetime": "2022-06-14T13:00:43.45Z",
            "end_datetime": "2022-06-14T13:12:40.45Z",
            "relative_orbit": 238,
            "absolute_orbit": 32936,
        },
    }
    assert len(report_folder.glob("*json")) == 1
