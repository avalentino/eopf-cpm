#
# Copyright (C) 2025 ESA
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
from unittest.mock import Mock

import pytest
from xarray import DataTree

from eopf.product.datatree_validation import (
    MANDATORY_STAC_ATTR,
    MANDATORY_TOP_ATTR_CATEGORY,
    AttributeModel, ValidationMode,
    _has_oblivion_ancestors,
    append_to_anomalies,
    check_attributes_top_category,
    check_stac_geometry,
    check_stac_mandatory_list,
    check_stac_validity,
    extract_stac_extensions,
    validate_attrs_against_model,
)


@pytest.mark.unit
@pytest.mark.parametrize(
    "validation_mode, list_mode",
    [
        (
            ValidationMode.STAC | ValidationMode.STRUCTURE,
            [ValidationMode.STAC, ValidationMode.STRUCTURE],
        ),
        (
            ValidationMode.STAC | ValidationMode.STRUCTURE | ValidationMode.MODEL,
            [ValidationMode.STAC, ValidationMode.STRUCTURE, ValidationMode.MODEL],
        ),
        (
            ValidationMode.FULL,
            [ValidationMode.STAC, ValidationMode.STRUCTURE, ValidationMode.MODEL],
        ),
        (ValidationMode.NONE, [ValidationMode.NONE]),
    ],
)
def test_validation_mode_flags(validation_mode, list_mode):
    for p in list_mode:
        assert p in validation_mode


@pytest.mark.unit
@pytest.mark.parametrize(
    "validation_mode, list_mode",
    [
        (ValidationMode.STAC, [ValidationMode.STAC, ValidationMode.STRUCTURE]),
        (
            ValidationMode.STAC | ValidationMode.MODEL,
            [ValidationMode.STAC, ValidationMode.STRUCTURE, ValidationMode.MODEL],
        ),
    ],
)
def test_validation_mode_flags_error(validation_mode, list_mode):
    with pytest.raises(AssertionError):
        for p in list_mode:
            assert p in validation_mode


##########################################
# append_to_anomalies
##########################################


@pytest.mark.unit
def test_append_to_anomalies_adds_entry_and_logs():
    anomalies = []
    logger = Mock()

    append_to_anomalies(anomalies, "MODEL", "Something wrong", logger)

    assert len(anomalies) == 1
    assert anomalies[0].category == "MODEL"
    assert anomalies[0].description == "Something wrong"
    logger.debug.assert_called_once()


##########################################
# validate_attrs_against_model
##########################################


@pytest.mark.unit
def test_validate_attrs_against_model_missing_required():
    dt = DataTree()
    dt.attrs = {"present": 1}
    constraints = {"missing": AttributeModel(required=True)}

    anomalies = []

    validate_attrs_against_model(dt, constraints, "AT_LEAST", anomalies, None)

    assert len(anomalies) == 1
    assert "missing" in anomalies[0].description


@pytest.mark.unit
def test_validate_attrs_exact_reports_extra_attribute():
    dt = DataTree()
    dt.attrs.update({"a": 1, "extra": 2})
    constraints = {"a": AttributeModel(required=True)}

    anomalies = []

    validate_attrs_against_model(dt, constraints, "EXACT", anomalies, None)

    assert any("extra" in a.description for a in anomalies)


@pytest.mark.unit
def test_validate_attrs_dont_look_under():
    dt = DataTree()
    dt.attrs.update({"parent": {"child": 1}})
    constraints = {"parent": AttributeModel(required=True, dont_look_under=True)}

    anomalies = []

    validate_attrs_against_model(dt, constraints, "EXACT", anomalies, None)

    # The child attribute should NOT trigger anomalies
    assert len(anomalies) == 0


##########################################
# _has_oblivion_ancestors
##########################################


@pytest.mark.unit
def test_has_oblivion_ancestors_true():
    constraints = {"a": AttributeModel(dont_look_under=True)}
    assert _has_oblivion_ancestors("a/b/c", constraints) is True


@pytest.mark.unit
def test_has_oblivion_ancestors_false():
    constraints = {"x": AttributeModel(dont_look_under=True)}
    assert _has_oblivion_ancestors("a/b", constraints) is False


##########################################
# STAC extraction
##########################################


@pytest.mark.unit
def test_extract_stac_extensions_parses_urls():
    stac = {
        "stac_extensions": [
            "https://example.org/extensions/eopf-stac-extension/v1.0.0/schema.json",
        ],
    }

    res = extract_stac_extensions(stac, None)

    assert "eopf-stac-extension" in res
    name, version, url = res["eopf-stac-extension"]
    assert name == "eopf-stac-extension"
    assert version == "v1.0.0"


##########################################
# STAC mandatory list
##########################################


@pytest.mark.unit
def test_check_stac_mandatory_list_reports_missing():
    anomalies = []
    stac = {}  # fully empty

    check_stac_mandatory_list(stac, anomalies, None)

    # must raise one anomaly per mandatory STAC attr
    assert len(anomalies) == len(MANDATORY_STAC_ATTR)


##########################################
# STAC geometry
##########################################


@pytest.mark.unit
def test_check_stac_geometry_polygon_open_ring():
    anomalies = []
    stac = {
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[0, 0], [1, 1], [2, 2]]],  # not closed
        },
    }

    check_stac_geometry(stac, anomalies, None)
    assert len(anomalies) == 1
    assert "not closed" in anomalies[0].description


@pytest.mark.unit
def test_check_stac_geometry_polygon_ok():
    anomalies = []
    stac = {
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[0, 0], [1, 1], [2, 2], [0, 0]]],
        },
    }
    check_stac_geometry(stac, anomalies, None)
    assert anomalies == []


##########################################
# STAC validity entry point
##########################################


@pytest.mark.unit
def test_check_stac_validity_no_stac_discovery():
    anomalies = []
    product = DataTree()  # missing key

    check_stac_validity(product, anomalies, None)

    assert len(anomalies) == 1
    assert "No stac_discovery" in anomalies[0].description


@pytest.mark.unit
def test_check_stac_validity_bad_type():
    anomalies = []
    product = DataTree()
    product.attrs.update({"stac_discovery": 123})  # not a dict

    check_stac_validity(product, anomalies, None)

    assert len(anomalies) == 1
    assert "not a dict" in anomalies[0].description


##########################################
# Top-level attribute categories
##########################################


@pytest.mark.unit
def test_check_attributes_top_category_missing():
    anomalies = []
    product = DataTree()
    product.attrs.update({"only_one": 1})

    check_attributes_top_category(product, anomalies, None)

    assert len(anomalies) == 1
    for key in MANDATORY_TOP_ATTR_CATEGORY:
        assert key in anomalies[0].description
