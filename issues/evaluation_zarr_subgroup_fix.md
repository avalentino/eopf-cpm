# Evaluation: Is the Zarr Subgroup Fix an Ad-Hoc Solution?

## Executive Summary

This document evaluates whether the fix implemented in xarray-eopf for accessing Zarr subgroups via HTTPS paths constitutes an "ad-hoc solution" as suggested by emmanuelmathot. **The assessment confirms that this is indeed an ad-hoc solution** that addresses symptoms rather than root causes, requiring similar workarounds across the entire ecosystem.

## Background

The issue originated from EOPF STAC items containing Zarr assets that pointed to subgroups within Zarr stores (e.g., `https://.../.../product.zarr/measurements/reflectance/r10m`). When these assets were opened directly as `xarray.Dataset` objects, they returned empty datasets with 0 bytes and 0 dimensions.

## The Problem

### STAC Structure
EOPF STAC items contain two types of Zarr assets:
- **Product asset**: Points to the full Zarr store (`https://.../.../product.zarr`)
- **Subgroup assets**: Point to logical paths within the store (`https://.../.../product.zarr/measurements/reflectance/r10m`)

### Core Issue
The subgroup URLs don't correspond to actual HTTP resources - they're logical paths within a Zarr store that cannot be accessed independently without proper metadata.

## The Fix Implementation

The solution was implemented in PR #53 through the `normalize_source_path()` function in `xarray_eopf/source.py`:

```python
def normalize_source_path(source: Any) -> tuple[Any, str] | tuple[Any, None]:
    path = get_source_path(source)
    
    if isinstance(path, (str, Path)):
        path_parts = str(path).split(".zarr/", maxsplit=1)
        if len(path_parts) == 2:
            zarr_root = path_parts[0] + ".zarr"
            subgroup = path_parts[1]
        else:
            zarr_root = path_parts[0]
            subgroup = ""
        
        return source, subgroup
    
    return source, None
```

The backend then uses this to redirect subgroup requests to the root Zarr store and access the subgroup via xarray's `group` parameter.

## Assessment: Why This Is an Ad-Hoc Solution

### 1. **Zarr Specification Violation**
- STAC assets point to non-existent HTTP resources
- Subgroup paths don't correspond to downloadable entities
- Violates the principle that asset hrefs should be accessible resources

### 2. **Library-Specific Workaround**
- Solution is implemented only in xarray-eopf backend
- Every consuming library needs similar workarounds
- Problem persists for other tools (QGIS, R's Rarr package, etc.)

### 3. **Missing Metadata Infrastructure**
- Subgroup assets lack proper `.zmetadata` files
- Fix relies on consolidated metadata at root level
- No standardized way for tools to discover subgroup structure

### 4. **Ecosystem-Wide Impact**
Evidence from the research documents shows this affects multiple tools:
- **QGIS**: Cannot properly load subgroup assets, requires complex workarounds
- **R Rarr**: Cannot provide metadata overview for subgroups
- **General tools**: Any tool expecting standard Zarr group metadata fails

### 5. **Technical Debt Creation**
- Masks underlying data model issues
- Creates dependency on xarray-eopf specific logic
- Requires maintenance of workaround code across ecosystem

## Evidence from Integration Issues

The broader impact is documented in the QGIS integration research:

> "The QGIS STAC plugin expects STAC item asset href properties to identify data sources that can be loaded as layers into QGIS. It cannot currently handle self-describing data stores that themselves support sub-datasets, such as Zarr stores and groups."

This demonstrates that the problem extends beyond xarray and affects the entire geospatial tooling ecosystem.

## The Proper Solution

emmanuelmathot's assertion that this should be "integrated directly into the data model and reported at the CPM level" is correct. The proper solution would involve:

### 1. **EOPF-CPM Level Changes**
- Generate proper `.zmetadata` files for each subgroup exposed as STAC assets
- Ensure subgroups can be accessed independently with complete metadata
- Follow emerging GeoZarr specifications for spatial reference metadata

### 2. **STAC Structure Improvements**
Either:
- Only expose the root Zarr store as a STAC asset with tools discovering subgroups
- Ensure subgroup assets have proper metadata and can be accessed independently
- Provide clear documentation of which assets represent groups vs arrays

### 3. **Standardization**
- Align with GeoZarr specification development
- Establish consistent patterns for exposing hierarchical data in STAC
- Ensure compatibility across the broader geospatial ecosystem

## Conclusion

**This fix is definitively an ad-hoc solution.** While it successfully resolves the immediate issue for xarray-eopf users, it:

- ✗ Doesn't solve broader ecosystem compatibility problems
- ✗ Requires similar workarounds in every consuming library  
- ✗ Masks underlying data structure and metadata issues
- ✗ Creates technical debt requiring future remediation
- ✗ Violates the principle that STAC asset hrefs should be accessible resources

The solution represents a **tactical fix rather than a strategic solution** to the underlying data model and metadata structure problems. While pragmatically necessary for immediate functionality, it should be considered a temporary measure pending proper resolution at the data model and CPM level.

## References

- **Issue #26**: [Zarr assets are empty when opened as xarray.Dataset](Zarr%20assets%20are%20empty%20when%20opened%20as%20xarray.Dataset%20·%20Issue%20#26%20·%20EOPF-Sample-Service_eopf-stac.pdf)
- **Issue #29**: [Metadata file for grouped Zarr assets](Metadata%20file%20for%20grouped%20Zarr%20assets%20·%20Issue%20#29%20·%20EOPF-Sample-Service_eopf-stac.pdf)
- **PR #53**: [Support for accessing sub-groups within a Zarr DataTree via HTTPS paths](Support%20for%20accessing%20sub-groups%20within%20a%20Zarr%20DataTree%20via%20HTTPS%20paths%20by%20konstntokas%20·%20Pull%20Request%20#53%20·%20EOPF-Sample-Service_xarray-eopf.pdf)
- **QGIS Integration Research**: [QGIS STAC EOPF Integration Summary](eopf-tooling-guide_research_qgis-stac-eopf-integration_summary.md%20at%2029-qgis-stac-eopf%20·%20eopf-toolkit_eopf-tooling-guide.pdf)

---

*Assessment conducted by analyzing source code in xarray-eopf repository, integration tests, and related issue documentation.*
