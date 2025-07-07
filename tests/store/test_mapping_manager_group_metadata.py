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

import pytest

from eopf.store.mapping_manager import EOPFMappingManager


@pytest.mark.unit
def test_get_group_metadata_s02msil1c():
    """Test that mapping manager can retrieve group metadata for Sentinel-2 L1C."""
    mapping_manager = EOPFMappingManager()
    
    # Test retrieving group metadata for Sentinel-2 L1C
    group_metadata = mapping_manager.get_group_metadata(
        product_type="S02MSIL1C",
        processing_version="05.00"
    )
    
    assert group_metadata is not None
    assert isinstance(group_metadata, dict)
    
    # Check that expected groups are present
    expected_groups = [
        "/measurements",
        "/measurements/reflectance",
        "/measurements/reflectance/r10m",
        "/measurements/reflectance/r20m",
        "/measurements/reflectance/r60m"
    ]
    
    for group_path in expected_groups:
        assert group_path in group_metadata, f"Missing group: {group_path}"


@pytest.mark.unit
def test_group_metadata_content_validation():
    """Test that group metadata contains expected content structure."""
    mapping_manager = EOPFMappingManager()
    group_metadata = mapping_manager.get_group_metadata(
        product_type="S02MSIL1C",
        processing_version="05.00"
    )
    
    assert group_metadata is not None
    
    # Test measurements group metadata
    measurements_metadata = group_metadata.get("/measurements", {})
    assert "description" in measurements_metadata
    assert "eopf_group_type" in measurements_metadata
    assert measurements_metadata["eopf_group_type"] == "measurement_container"
    
    # Test reflectance group metadata
    reflectance_metadata = group_metadata.get("/measurements/reflectance", {})
    assert "description" in reflectance_metadata
    assert "measurement_type" in reflectance_metadata
    assert "resolution_groups" in reflectance_metadata
    assert reflectance_metadata["measurement_type"] == "reflectance"
    
    # Test resolution group metadata
    for res_group in ["r10m", "r20m", "r60m"]:
        res_metadata = group_metadata.get(f"/measurements/reflectance/{res_group}", {})
        assert "description" in res_metadata, f"Missing description in {res_group}"
        assert "expected_bands" in res_metadata, f"Missing expected_bands in {res_group}"
        assert "resolution" in res_metadata, f"Missing resolution in {res_group}"
        assert "eopf_group_type" in res_metadata, f"Missing eopf_group_type in {res_group}"
        assert res_metadata["eopf_group_type"] == "resolution_group"


@pytest.mark.unit
def test_group_metadata_expected_bands():
    """Test that resolution groups contain correct expected bands."""
    mapping_manager = EOPFMappingManager()
    group_metadata = mapping_manager.get_group_metadata(
        product_type="S02MSIL1C",
        processing_version="05.00"
    )
    
    assert group_metadata is not None
    
    # Test r10m expected bands
    r10m_metadata = group_metadata.get("/measurements/reflectance/r10m", {})
    expected_r10m_bands = ["b02", "b03", "b04", "b08"]
    actual_r10m_bands = r10m_metadata.get("expected_bands", [])
    assert set(expected_r10m_bands) == set(actual_r10m_bands)
    
    # Test r20m expected bands
    r20m_metadata = group_metadata.get("/measurements/reflectance/r20m", {})
    expected_r20m_bands = ["b05", "b06", "b07", "b8a", "b11", "b12"]
    actual_r20m_bands = r20m_metadata.get("expected_bands", [])
    assert set(expected_r20m_bands) == set(actual_r20m_bands)
    
    # Test r60m expected bands
    r60m_metadata = group_metadata.get("/measurements/reflectance/r60m", {})
    expected_r60m_bands = ["b01", "b09", "b10"]
    actual_r60m_bands = r60m_metadata.get("expected_bands", [])
    assert set(expected_r60m_bands) == set(actual_r60m_bands)


@pytest.mark.unit
def test_group_metadata_band_descriptions():
    """Test that resolution groups contain band descriptions."""
    mapping_manager = EOPFMappingManager()
    group_metadata = mapping_manager.get_group_metadata(
        product_type="S02MSIL1C",
        processing_version="05.00"
    )
    
    assert group_metadata is not None
    
    # Test r10m band descriptions
    r10m_metadata = group_metadata.get("/measurements/reflectance/r10m", {})
    band_descriptions = r10m_metadata.get("band_descriptions", {})
    
    assert "b02" in band_descriptions
    assert "b03" in band_descriptions
    assert "b04" in band_descriptions
    assert "b08" in band_descriptions
    
    # Check that descriptions contain wavelength information
    assert "490 nm" in band_descriptions["b02"]  # Blue
    assert "560 nm" in band_descriptions["b03"]  # Green
    assert "665 nm" in band_descriptions["b04"]  # Red
    assert "842 nm" in band_descriptions["b08"]  # NIR


@pytest.mark.unit
def test_get_group_metadata_unknown_product_type():
    """Test that get_group_metadata returns None for unknown product types."""
    mapping_manager = EOPFMappingManager()
    
    # Test with non-existent product type
    group_metadata = mapping_manager.get_group_metadata(
        product_type="UNKNOWN_PRODUCT_TYPE",
        processing_version="01.00"
    )
    
    assert group_metadata is None


@pytest.mark.unit
def test_get_group_metadata_no_group_metadata_section():
    """Test behavior when mapping has no group_metadata section."""
    mapping_manager = EOPFMappingManager()
    
    # Test with a product type that might not have group metadata
    # This should return None gracefully
    group_metadata = mapping_manager.get_group_metadata(
        product_type="S01GRDH",  # Assuming this doesn't have group metadata yet
        processing_version="01.00"
    )
    
    # Should return None or empty dict, not crash
    assert group_metadata is None or group_metadata == {}


@pytest.mark.unit
def test_parse_group_metadata_method():
    """Test the _parse_group_metadata method directly."""
    mapping_manager = EOPFMappingManager()
    
    # Test with sample group metadata
    sample_group_metadata = {
        "/test_group": {
            "description": "Test group",
            "test_field": "test_value"
        }
    }
    
    parsed_metadata = mapping_manager._parse_group_metadata(sample_group_metadata)
    
    assert parsed_metadata is not None
    assert "/test_group" in parsed_metadata
    assert parsed_metadata["/test_group"]["description"] == "Test group"
    assert parsed_metadata["/test_group"]["test_field"] == "test_value"


@pytest.mark.unit
def test_group_metadata_conditions_groups():
    """Test that conditions groups have proper metadata."""
    mapping_manager = EOPFMappingManager()
    group_metadata = mapping_manager.get_group_metadata(
        product_type="S02MSIL1C",
        processing_version="05.00"
    )
    
    assert group_metadata is not None
    
    # Test conditions group metadata
    conditions_metadata = group_metadata.get("/conditions", {})
    assert "description" in conditions_metadata
    assert "eopf_group_type" in conditions_metadata
    
    # Test geometry group metadata
    geometry_metadata = group_metadata.get("/conditions/geometry", {})
    assert "description" in geometry_metadata
    assert "eopf_group_type" in geometry_metadata
    
    # Test meteorology groups
    ecmwf_metadata = group_metadata.get("/conditions/meteorology/ecmwf", {})
    assert "description" in ecmwf_metadata
    assert "data_source" in ecmwf_metadata
    assert ecmwf_metadata["data_source"] == "ECMWF"


@pytest.mark.unit
def test_group_metadata_quality_groups():
    """Test that quality groups have proper metadata."""
    mapping_manager = EOPFMappingManager()
    group_metadata = mapping_manager.get_group_metadata(
        product_type="S02MSIL1C",
        processing_version="05.00"
    )
    
    assert group_metadata is not None
    
    # Test quality group metadata
    quality_metadata = group_metadata.get("/quality", {})
    assert "description" in quality_metadata
    assert "eopf_group_type" in quality_metadata
    
    # Test quality mask resolution groups
    for res_group in ["r10m", "r20m", "r60m"]:
        quality_res_metadata = group_metadata.get(f"/quality/mask/{res_group}", {})
        assert "description" in quality_res_metadata, f"Missing description in quality/{res_group}"
        assert "resolution" in quality_res_metadata, f"Missing resolution in quality/{res_group}"
        assert "eopf_group_type" in quality_res_metadata, f"Missing eopf_group_type in quality/{res_group}"
