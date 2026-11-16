
EOPF-CPM changelog file
=======================


All notable changes to the EOPF-CPM are documented in this file.


# Current release

## Release 3.1.0rc3 - Sprint 14 - 2026-11-18 - Due date: 2026-11-18

### Description


The goals are:
- Provide features for Cristal
- Support CPM V3 migration (RSPY)
- Prepare release 3.1 in December
- Continuing investigation on S3 performance

### Features

| id | state | title |
|-----|-----|-----|
| 1248 | closed | Implement a lazy discovery mechanism for EOPF Writers |
| 1236 | closed | Enable Zip-Zarr with triggering option |
| 1235 | closed | Enable Zip-Zarr output |
| 1206 | closed | Extract Legacy Product Conversion from CPM |
| 1185 | closed | [WOW] External contribution handling |

### Fixes / Anomalies

| id | state | title |
|-----|-----|-----|
| 1251 | closed | High memory usage when uploading staged products to S3 |
| 1250 | closed | Inconsistent consolidated-metadata handling for zarr_format=3 |
| 1246 | closed | EOPF v3 does not include mission_specific in the generated product identifier |
| 1245 | closed | [Documentation] Align doc with 3.0.0 |
| 1243 | closed | Triggering Payload doc example is not compliant to CPM V3 |
| 1214 | closed | [EOPF] duplicates EOProduct when 2 products are set as outputs in a Processing Unit |
| 1142 | closed | EOPF CPM writes zarr without compression |

========================================================================
`
Summary
-   Milestone issues : 12
-   Features         : 5
-   Fixes            : 7
-   Warnings         : 0



# Past releases

## Release 3.1.0rc2 - Due date: 30/10/2026

### Description

This version introduces the obstore writer feature alongside several bug fixes.

### Features

| Issue | State  | Title |
| --- |--------| --- |
| [#1127](https://https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/work_items/1127) | closed |Test obstore writing on OVH (#1127) |

### Fixes / Anomalies

| Issue | State | Title |
| --- | --- | --- |
| [#1252](https://https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/work_items/1252) | closed |Missing SciPy runtime dependency causes Sentinel-1 IW SLC SAFE conversion to fail. (#1252) |
| [#1251](https://https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/work_items/1251) | closed |High memory usage when uploading staged products to S3. (#1251) |
| [#1229](https://https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/work_items/1229) | closed |EOProductError doesn't derive from ExceptionWithExitCode. (#1229) |
| [#1209](https://https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/work_items/1209) | closed |Analyse why staging threshold uses host memory instead of scheduler memory. (#1209) |
| [#1208](https://https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/work_items/1208) | closed |CPM get_utc_str_now() and get_utc_from_datetime() return local time labeled as UTC without UTC conversion. (#1208) |
| [#1186](https://https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/work_items/1186) | closed |docs: inconsistencies between pages for Dask context migration. (#1186) |

========================================================================
`
Summary
-   Milestone issues : 7
-   Features         : 1
-   Fixes            : 6
-   Warnings         : 0



## Release 3.1.0rc1 - Due date: 21/09/2026

### Description

Follow-up version after the release of V3.0.0. Implements all high priority issues that were not delivered in the V3.0.0 release. Also, fixes high priority issues raised with V3.0.0.

### Features

| Issue | State  | Title |
| --- |--------| --- |
| [#825](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/825) | closed |Add CI conditional step to add Integration test coverage files to sonar (#825) |
| [#1042](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1042) | closed |Join polarization along a dimension (#1042) |
| [#1109](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1109) | closed     |Deep testing of new S3 features on a gateway cluster : staging, fast_zarr, sub-datatree writing (#1109) |
| [#1128](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1128) | closed |ESA logo licence (#1128) |
| [#1161](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1161) | closed |EOWriterRegistry cannot resolve two writers that both claim `.zarr` by target (#1161) |
| [#1175](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1175) | closed |[WOW] Simplify GitLab Issue creation workflow (#1175) |
| [#1176](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1176) | closed |[WOW] Adopt Git trunk-based workflow (#1176) |
| [#1183](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1183) | closed |add typed attribute constraints to product models (#1183) |
| [#1202](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1202) | closed |Add payload validator command line tool (#1202) |

### Fixes / Anomalies

| Issue | State | Title |
| --- | --- | --- |
| [#1015](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1015) | opened |Very low performance during S1L0 output product copy to the object storage. (#1015) |
| [#1073](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1073) | closed |Lots of warnings when converting S1_IW_SLC SAFE product to ZARR S01SIWSLC (#1073) |
| [#1095](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1095) | closed |`open_datatree` raises 140 warnings when reading a Sentinel-1 GRD SAFE (#1095) |
| [#1110](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1110) | closed |Can not read Sentinel-1 WV SAFE products (#1110) |
| [#1126](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1126) | closed |CPM 3.0.0rc4 converter fails (#1126) |
| [#1135](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1135) | closed |Dask changed entrypoint names thus crashing docker (#1135) |
| [#1146](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1146) | closed |SLSTR L0 chunking is not preserved when opening products with eopf 3.0 rc4 (#1146) |
| [#1149](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1149) | closed |Mapping SR_1_LAN_RD doesn't work in case acquisition.nc missing (#1149) |
| [#1157](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1157) | closed |Inconsistencies in the documentation (#1157) |
| [#1162](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1162) | closed |`convert()` collapses S3 (and other URL-scheme) targets via `pathlib.Path`, breaking direct remote writes (#1162) |
| [#1163](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1163) | closed |Document two undiscoverable parts of the third-party writer/CLI extension contract (#1163) |
| [#1168](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1168) | closed |Convert CLI functionality does not work with unspecified zarr name (#1168) |
| [#1171](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1171) | closed |Reading SAFE product fails when dask is not installed. (#1171) |
| [#1173](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1173) | closed |Sphinx objects.inv does not contain any py: entries (#1173) |
| [#1174](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1174) | closed |ValueError when opening NetCDF file with attributes containing numpy.ndarray values (#1174) |
| [#1177](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1177) | closed |Missing dependency: defusedxml (#1177) |
| [#1179](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1179) | closed |Zarr v3 OLCI products missing CF _FillValue, so xarray does not mask invalid pixels (#1179) |
| [#1192](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1192) | closed |Error in time without milliseconds reading (#1192) |
| [#1195](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1195) | closed |Change default chunking strategy on product opening to have the storage chunks instead of auto (#1195) |
| [#1199](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1199) | closed |Add datetime.timezone when string date starts with UTC (#1199) |
| [#1211](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1211) | closed |model_to_product output is missing variables (#1211) |

========================================================================
`
Summary
-   Milestone issues : 35
-   Features         : 9
-   Fixes            : 23
-   Warnings         : 3

## Release 3.0.0 - Due date: 07/08/2026

### Description

### Work items


| id | state | title |
|-----|-----|-----|
| 1155 | closed | [CPM V3 RC4] Fast Zarr Store serializes nested group attributes as JSON strings instead of structured objects |
| 1071 | closed | Investigate zarr v3 type incompatibility |
| 1060 | closed | Add support for Sentinel-1 L2 products with IPF v4.0 in October 2025 |
| 1059 | closed | Sentinel-1 L1 mappings are missing "units" attribute for M8[ns] variables |
| 1058 | closed | Verify products compatibility with xarray |
| 1035 | closed | Issue with S02 RAW mappings |
| 1032 | closed | Missing key errors in some s1 l0 conversions |
| 980 | closed | L0 very long conversion time |
| 924 | closed | Converting product with eopf convert outputs invalid NRT FRP products |
| 881 | closed | Update pydantic validation code to fit the need of #880 |
| 880 | closed | Check and correct the products using the Pydantic models |
| 823 | closed | Huge amount of warnings in tests |
| 550 | closed | Status of backward conversion for all product types |
| 1152 | closed | Product model is missing the model_version at creation |
| 1151 | closed | EOProduct empty group validation is wrong |
| 1131 | closed | Incorrect validation range for `relative_orbit` in `COMMON_inspections.json` |
| 1129 | closed | CPM 3.0.0rc4 converter to zarr fails for some altimetry products |
| 1115 | closed | Tests data precision |
| 1114 | closed | Copyright ESA on source files |
| 1113 | closed | Improve license declaration in pyproject.toml |
| 1105 | closed | Conversion of input from S3 bucket |
| 1101 | closed | CRISTAL: error in number of characters by orbit number (naming) |
| 1011 | closed | Function `check_for_subtring` fails when dealing with remote files |
