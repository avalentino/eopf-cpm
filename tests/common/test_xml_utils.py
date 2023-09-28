import os.path

import pytest
from eopf.common import xml_utils


@pytest.mark.unit
def test_parse_xml(EMBEDED_TEST_DATA_FOLDER):
    xml_utils.parse_xml(os.path.join(EMBEDED_TEST_DATA_FOLDER, "MTD_TL.xml"))


@pytest.mark.unit
def test_get_namespaces(EMBEDED_TEST_DATA_FOLDER):
    print(xml_utils.get_namespaces(os.path.join(EMBEDED_TEST_DATA_FOLDER, "MTD_TL.xml")))
    assert len(xml_utils.get_namespaces(os.path.join(EMBEDED_TEST_DATA_FOLDER, "MTD_TL.xml"))) != 0


@pytest.mark.unit
def test_get_xpath_results(EMBEDED_TEST_DATA_FOLDER):
    root = xml_utils.parse_xml(os.path.join(EMBEDED_TEST_DATA_FOLDER, "MTD_TL.xml"))
    assert (
        len(
            xml_utils.get_xpath_results(
                root,
                "n1:Geometric_Info/Tile_Angles/Viewing_Incidence_Angles_Grids",
                namespaces=xml_utils.get_namespaces(os.path.join(EMBEDED_TEST_DATA_FOLDER, "MTD_TL.xml")),
            )
        )
        != 0
    )


@pytest.mark.unit
def test_get_first_xpath_result(EMBEDED_TEST_DATA_FOLDER):
    root = xml_utils.parse_xml(os.path.join(EMBEDED_TEST_DATA_FOLDER, "MTD_TL.xml"))
    assert (
        xml_utils.get_first_xpath_result(
            root,
            "n1:Geometric_Info/Tile_Angles/Viewing_Incidence_Angles_Grids",
            namespaces=xml_utils.get_namespaces(os.path.join(EMBEDED_TEST_DATA_FOLDER, "MTD_TL.xml")),
        )
        is not None
    )


@pytest.mark.unit
def test_get_text(EMBEDED_TEST_DATA_FOLDER):
    root = xml_utils.parse_xml(os.path.join(EMBEDED_TEST_DATA_FOLDER, "MTD_TL.xml"))
    assert (
        xml_utils.get_text(
            xml_utils.get_first_xpath_result(
                root,
                "n1:Geometric_Info/Tile_Geocoding/HORIZONTAL_CS_NAME",
                namespaces=xml_utils.get_namespaces(os.path.join(EMBEDED_TEST_DATA_FOLDER, "MTD_TL.xml")),
            )
        )
        == "WGS84 / UTM zone 34N"
    )


@pytest.mark.unit
def test_filter_pos_list(EMBEDED_TEST_DATA_FOLDER):
    root = xml_utils.parse_xml(os.path.join(EMBEDED_TEST_DATA_FOLDER, "S3_OL_1_xfdumanifest.xml"))
    array = xml_utils.filter_pos_list(
        xml_utils.get_xpath_results(
            root,
            "metadataSection/metadataObject[@ID='measurementFrameSet']"
            "/metadataWrap/xmlData/sentinel-safe:frameSet/sentinel-safe:footPrint/gml:posList",
            namespaces=xml_utils.get_namespaces(os.path.join(EMBEDED_TEST_DATA_FOLDER, "S3_OL_1_xfdumanifest.xml")),
        )
    )
    print(array)
    assert len(array) != 0


@pytest.mark.unit
def test_get_values_as_xr_dataarray(EMBEDED_TEST_DATA_FOLDER):
    root = xml_utils.parse_xml(os.path.join(EMBEDED_TEST_DATA_FOLDER, "MTD_TL.xml"))
    array = xml_utils.get_values_as_xr_dataarray(
        xml_utils.get_first_xpath_result(
            root,
            "n1:Geometric_Info/Tile_Angles/Sun_Angles_Grid/Zenith/Values_List",
            namespaces=xml_utils.get_namespaces(os.path.join(EMBEDED_TEST_DATA_FOLDER, "MTD_TL.xml")),
        ),
        "n1:Geometric_Info/Tile_Angles/Sun_Angles_Grid/Zenith/Values_List",
        namespaces=xml_utils.get_namespaces(os.path.join(EMBEDED_TEST_DATA_FOLDER, "MTD_TL.xml")),
    )
    assert len(array["y_tiepoints"]) == 23
    assert len(array["x_tiepoints"]) == 23
