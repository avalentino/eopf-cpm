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

import os
from tempfile import TemporaryDirectory

import dask.array as da
import numpy as np
import pytest
import zarr

from eopf.common.constants import OpeningMode
from eopf.product import EOGroup, EOProduct, EOVariable
from eopf.store.mapping_manager import EOPFMappingManager
from eopf.store.zarr import EOZarrStore


def create_test_s2_product() -> EOProduct:
    """Create a test Sentinel-2 L1C product with the expected EOPF structure."""
    # Create root product
    product = EOProduct(name="test_s2_l1c")
    
    # Create measurements group
    measurements = EOGroup(name="measurements")
    product["measurements"] = measurements
    
    # Create reflectance group
    reflectance = EOGroup(name="reflectance")
    measurements["reflectance"] = reflectance
    
    # Create resolution groups with test data
    for res_group, bands in [
        ("r10m", ["b02", "b03", "b04", "b08"]),
        ("r20m", ["b05", "b06", "b07", "b8a", "b11", "b12"]),
        ("r60m", ["b01", "b09", "b10"])
    ]:
        res_group_obj = EOGroup(name=res_group)
        reflectance[res_group] = res_group_obj
        
        # Add test bands
        for band_name in bands:
            # Create test data (small array for testing)
            test_data = da.from_array(
                np.random.randint(0, 4096, (50, 50), dtype=np.uint16),
                chunks=(25, 25)
            )
            
            band_var = EOVariable(
                name=band_name, 
                data=test_data,
                dims=["y", "x"],
                attrs={
                    "long_name": f"Test band {band_name}",
                    "units": "digital_counts"
                }
            )
            res_group_obj[band_name] = band_var
    
    return product


@pytest.mark.unit
def test_zarr_store_group_metadata_application():
    """Test that EOZarrStore applies group metadata when writing."""
    with TemporaryDirectory() as temp_dir:
        # Create test product
        product = create_test_s2_product()
        
        # Create zarr store with mapping manager
        mapping_manager = EOPFMappingManager()
        zarr_path = os.path.join(temp_dir, "test_product.zarr")
        
        store = EOZarrStore(url=temp_dir, mapping_manager=mapping_manager)
        
        # Write product to zarr
        store.open(mode=OpeningMode.CREATE)
        store["test_product"] = product
        store.close()
        
        # Update zarr_path to the actual created path
        zarr_path = os.path.join(temp_dir, "test_product.zarr")
        
        # Verify zarr was created
        assert os.path.exists(zarr_path)
        
        # Open zarr and check for group metadata
        zarr_store = zarr.open(zarr_path, mode='r')
        
        # Check measurements group
        measurements_path = "measurements"
        assert measurements_path in zarr_store
        measurements_group = zarr_store[measurements_path]
        measurements_attrs = dict(measurements_group.attrs)
        
        # Check for expected metadata
        assert "description" in measurements_attrs
        assert "eopf_group_type" in measurements_attrs
        assert measurements_attrs["eopf_group_type"] == "measurement_container"
        
        # Check reflectance group
        reflectance_path = "measurements/reflectance"
        assert reflectance_path in zarr_store
        reflectance_group = zarr_store[reflectance_path]
        reflectance_attrs = dict(reflectance_group.attrs)
        
        assert "measurement_type" in reflectance_attrs
        assert reflectance_attrs["measurement_type"] == "reflectance"
        assert "resolution_groups" in reflectance_attrs


@pytest.mark.unit
def test_zarr_store_resolution_group_metadata():
    """Test that resolution groups contain expected metadata."""
    with TemporaryDirectory() as temp_dir:
        # Create test product
        product = create_test_s2_product()
        
        # Create zarr store with mapping manager
        mapping_manager = EOPFMappingManager()
        
        store = EOZarrStore(url=temp_dir, mapping_manager=mapping_manager)
        
        # Write product to zarr
        store.open(mode=OpeningMode.CREATE)
        store["test_product"] = product
        store.close()
        
        # Update zarr_path to the actual created path
        zarr_path = os.path.join(temp_dir, "test_product.zarr")
        
        # Open zarr and check resolution group metadata
        zarr_store = zarr.open(zarr_path, mode='r')
        
        # Check resolution groups
        for res_group in ["r10m", "r20m", "r60m"]:
            res_path = f"measurements/reflectance/{res_group}"
            assert res_path in zarr_store, f"{res_group} group not found in zarr"
            
            res_group_obj = zarr_store[res_path]
            res_attrs = dict(res_group_obj.attrs)
            
            assert "expected_bands" in res_attrs, f"{res_group} missing 'expected_bands' attribute"
            assert "resolution" in res_attrs, f"{res_group} missing 'resolution' attribute"
            assert "eopf_group_type" in res_attrs, f"{res_group} missing 'eopf_group_type' attribute"
            assert res_attrs["eopf_group_type"] == "resolution_group"
            
            # Check that expected bands are correct
            expected_bands = res_attrs["expected_bands"]
            assert isinstance(expected_bands, list)
            assert len(expected_bands) > 0


@pytest.mark.unit
def test_zarr_store_expected_bands_validation():
    """Test that expected bands in metadata match actual bands in zarr."""
    with TemporaryDirectory() as temp_dir:
        # Create test product
        product = create_test_s2_product()
        
        # Create zarr store with mapping manager
        mapping_manager = EOPFMappingManager()
        
        store = EOZarrStore(url=temp_dir, mapping_manager=mapping_manager)
        
        # Write product to zarr
        store.open(mode=OpeningMode.CREATE)
        store["test_product"] = product
        store.close()
        
        # Update zarr_path to the actual created path
        zarr_path = os.path.join(temp_dir, "test_product.zarr")
        
        # Open zarr and validate expected vs actual bands
        zarr_store = zarr.open(zarr_path, mode='r')
        
        # Test r10m bands
        r10m_path = "measurements/reflectance/r10m"
        r10m_group = zarr_store[r10m_path]
        r10m_attrs = dict(r10m_group.attrs)
        expected_r10m_bands = set(r10m_attrs["expected_bands"])
        actual_r10m_bands = set(r10m_group.array_keys())
        
        # All expected bands should be present
        assert expected_r10m_bands.issubset(actual_r10m_bands), \
            f"Missing bands in r10m: {expected_r10m_bands - actual_r10m_bands}"


@pytest.mark.unit
def test_zarr_store_without_mapping_manager():
    """Test that EOZarrStore works without mapping manager (backward compatibility)."""
    with TemporaryDirectory() as temp_dir:
        # Create test product
        product = create_test_s2_product()
        
        # Create zarr store WITHOUT mapping manager
        store = EOZarrStore(url=temp_dir)  # No mapping_manager
        
        # Should not crash when writing
        store.open(mode=OpeningMode.CREATE)
        store["test_product"] = product
        store.close()
        
        # Update zarr_path to the actual created path
        zarr_path = os.path.join(temp_dir, "test_product.zarr")
        
        # Verify zarr was created
        assert os.path.exists(zarr_path)
        
        # Open zarr and check that it works (but without group metadata)
        zarr_store = zarr.open(zarr_path, mode='r')
        
        # Check that basic structure exists
        measurements_path = "measurements"
        assert measurements_path in zarr_store
        
        # Group metadata may still be present since EOZarrStore creates a default mapping manager
        measurements_group = zarr_store[measurements_path]
        measurements_attrs = dict(measurements_group.attrs)
        
        # The store should work fine even without explicit mapping manager
        # (it creates a default one internally)
        assert isinstance(measurements_attrs, dict)


@pytest.mark.unit
def test_get_group_metadata_for_path():
    """Test the _get_group_metadata_for_path method."""
    mapping_manager = EOPFMappingManager()
    
    with TemporaryDirectory() as temp_dir:
        store = EOZarrStore(url=temp_dir, mapping_manager=mapping_manager)
        
        # Test getting metadata for different paths
        measurements_metadata = store._get_group_metadata_for_path("/measurements")
        assert isinstance(measurements_metadata, dict)
        
        # Test with path without leading slash
        measurements_metadata2 = store._get_group_metadata_for_path("measurements")
        assert measurements_metadata == measurements_metadata2
        
        # Test with non-existent path
        unknown_metadata = store._get_group_metadata_for_path("/unknown/path")
        assert unknown_metadata == {}


@pytest.mark.unit
def test_apply_group_metadata():
    """Test the _apply_group_metadata method."""
    mapping_manager = EOPFMappingManager()
    
    with TemporaryDirectory() as temp_dir:
        store = EOZarrStore(url=temp_dir, mapping_manager=mapping_manager)
        
        # Create a test group
        test_group = EOGroup(name="test_group")
        
        # Apply metadata for measurements group
        store._apply_group_metadata(test_group, "/measurements")
        
        # Check that metadata was applied
        assert "description" in test_group.attrs
        assert "eopf_group_type" in test_group.attrs
        assert test_group.attrs["eopf_group_type"] == "measurement_container"


@pytest.mark.unit
def test_group_metadata_caching():
    """Test that group metadata is cached properly."""
    mapping_manager = EOPFMappingManager()
    
    with TemporaryDirectory() as temp_dir:
        store = EOZarrStore(url=temp_dir, mapping_manager=mapping_manager)
        
        # First call should populate cache
        metadata1 = store._get_group_metadata_for_path("/measurements")
        assert store._group_metadata_cache is not None
        
        # Second call should use cache
        metadata2 = store._get_group_metadata_for_path("/measurements")
        assert metadata1 == metadata2
        
        # Cache should contain the expected data
        assert "/measurements" in store._group_metadata_cache


@pytest.mark.unit
def test_zarr_store_band_descriptions_metadata():
    """Test that band descriptions are included in resolution group metadata."""
    with TemporaryDirectory() as temp_dir:
        # Create test product
        product = create_test_s2_product()
        
        # Create zarr store with mapping manager
        mapping_manager = EOPFMappingManager()
        
        store = EOZarrStore(url=temp_dir, mapping_manager=mapping_manager)
        
        # Write product to zarr
        store.open(mode=OpeningMode.CREATE)
        store["test_product"] = product
        store.close()
        
        # Update zarr_path to the actual created path
        zarr_path = os.path.join(temp_dir, "test_product.zarr")
        
        # Open zarr and check band descriptions
        zarr_store = zarr.open(zarr_path, mode='r')
        
        # Check r10m band descriptions
        r10m_path = "measurements/reflectance/r10m"
        r10m_group = zarr_store[r10m_path]
        r10m_attrs = dict(r10m_group.attrs)
        
        assert "band_descriptions" in r10m_attrs
        band_descriptions = r10m_attrs["band_descriptions"]
        
        # Check that key bands have descriptions with wavelength info
        assert "b02" in band_descriptions
        assert "490 nm" in band_descriptions["b02"]  # Blue wavelength
        assert "b08" in band_descriptions
        assert "842 nm" in band_descriptions["b08"]  # NIR wavelength
