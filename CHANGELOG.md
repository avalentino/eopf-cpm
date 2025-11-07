EOPF-CPM changelog file
=======================


All notable changes to the EOPF-CPM are documented in this file.

# Current release

## Release 2.6.3 - Due date: 28/10/2025

### Description

Only a minor patch of the 2.6.2 correcting the dask context Gateway issue

### Issues

| id  | state  | title                                                                                                                     |
|-----|--------|---------------------------------------------------------------------------------------------------------------------------|
| 878 | closed | replace processing:expression with processing:lineage in all mapping models                                               |
| 847 | closed | Test/Merge Altimetry mappings                                                                                             |
| 840 | closed | Impossibility to install recent Xarray in CPM due to dependency restrictions                                              |
| 735 | closed | Ambiguous EOPF product identifier for Sentinel-3 product SY_2_VG1                                                         |
| 873 | closed | [2.6.0][Code] Incorect ISP Array Dimension Handling in EOSafeStore Conversion (SAFE->ZARR)                                |
| 864 | closed | Add eopf --version and version in help                                                                                    |
| 858 | closed | Add in doc how to set S3 credentials for test and doc generation                                                          |
| 855 | closed | Failed to convert S2 L1C and L2A with version 2.6.1                                                                       |
| 853 | closed | Reformat metadata                                                                                                         |
| 852 | closed | Unknown product type S01SIVSLC for converted S1A_IW_SLC products                                                          |
| 842 | closed | Script to create product_type pydantic models                                                                             |
| 839 | closed | Add unit tests on xml_accessor                                                                                            |
| 836 | closed | Coordinate Validation Bug in Zarr Store Implementation                                                                    |
| 834 | closed | Incorrect value of STAC property processing:software for S1 SLC and GRD                                                   |
| 833 | closed | Wrong type of STAC property instruments                                                                                   |
| 801 | closed | The stac_discovery and other_metadata attributes are wrongly traced to top EOContainer and not to the underlying products |
| 800 | closed | EOProduct.attrs may have different values when converted                                                                  |
| 795 | closed | meteo data to be optional                                                                                                 |
| 794 | closed | Make pypi push work                                                                                                       |
| 767 | closed | Missing "short_name" attribute when converting xr.DataTree to EOProduct                                                   |
| 738 | closed | AttributeError: noise_range when converting S-1 IWGRDH product with CPM 2.5.7                                             |
| 708 | closed | Invalid geometry in converted S1 products                                                                                 |
| 704 | closed | Invalid STAC item id for converted S1 products                                                                            |
| 683 | closed | rvl_zero_doppler_time issue                                                                                               |

# Future/unreleased milestones

## Milestone 3.0.0 - Due date: Unknown

### Description

Templates mechanism for mappings

### Issues

| id  | state  | title                                                                |
|-----|--------|----------------------------------------------------------------------|
| 846 | opened | Release version 3.0.0                                                |
| 838 | opened | RecursionError when writing performance_report_file                  |
| 826 | opened | Move to Ruff                                                         |
| 802 | opened | pip-tools version 7.5.0 issues                                       |
| 753 | opened | New strategy for CPM dependencies' versioning                        |
| 614 | opened | Zarr V3 switch                                                       |
| 585 | opened | Python 3.13 update                                                   |
| 827 | closed | Replace safety                                                       |
| 788 | closed | Improve profiling/tracing within CPM                                 |
| 456 | closed | Arbitrary number of input products for the same triggering.yaml file |

# Past releases

## Release 2.6.1 - Release date: 15/09/2025

### Description

### Issues

| id  | state  | title                                                                                           |
|-----|--------|-------------------------------------------------------------------------------------------------|
| 837 | closed | Python logger is disabled after using eopf                                                      |
| 830 | closed | Implement memory_per_worker for localcluster                                                    |
| 824 | closed | Increase code coverage in unit tests                                                            |
| 819 | closed | Docs: add kafka user info                                                                       |
| 818 | closed | rename product type S03SRAL0C to S03SRAL0C                                                      |
| 817 | closed | Sentinel-1 hardcoded processing:software 2.5.8 in metadata                                      |
| 814 | closed | Add Polygon EOProduct STAC check                                                                |
| 812 | closed | Longer data conversion time in version 2.6.0                                                    |
| 809 | closed | Inconsistent publication of eopf stac extension fields across all product types                 |
| 806 | closed | correct product type table                                                                      |
| 793 | closed | make CRC in hexadecimal (0...9,A...F)                                                           |
| 792 | closed | mistakes in description of file name creation                                                   |
| 789 | closed | Overall maintainability refactor  + pylint integration                                          |
| 787 | closed | Miscellaneous S1 mapping issues                                                                 |
| 785 | closed | Properties `eo:cloud_cover` and `eo:snow_cover` missing in Sentinel-2 metadata                  |
| 781 | closed | triggering with use_datatree return numpy arrays instead of dask arrays (version 2.5.9)         |
| 778 | closed | Dask Config when using eopf.store.convert                                                       |
| 776 | closed | Dask gateway small improvements                                                                 |
| 774 | closed | Add SonarQube quality gate result check in CI + add missing checks ( duplication code)          |
| 744 | closed | Add asgard install step in CI to validate compatibility                                         |
| 737 | closed | incorrect output product naming for S1 EW GRDM product after conversion using CPM version 2.5.7 |
| 712 | closed | No burst id in metadata of converted S1 SLC product                                             |
| 696 | closed | Issue using to_lower_str formatter in mapping                                                   |
| 628 | closed | implement additional common QC checks                                                           |
| 625 | closed | Streaming of the conversion between safe product and Zarr ?                                     |
| 582 | closed | EOPF Processing Unit Feature - Remember execution parameters                                    |
| 437 | closed | Move history out of other_metadata                                                              |

## Release 2.6.0 - Release date: 03/08/2025

### Description

Evolutions of 2.6.0

- mapping updates for S01 L1 (GRD/SLC) and L2 products (OCN)
- mapping updates for S02 L1C and L2A products
- mapping updates for S03 products with the exception of Altimetry L1 and L2
- real delayed computation in triggering: write a product while continuing the workflow
- detect dask computation error and exit cleanly
- add ErrorPolicy management: FAIL_FAST, FAIL_ON_CRITICAL and BEST_EFFORT
- add exit code on exception to be able to set the CLI exit code in the triggering : calibration mode, errors
- add dask_config settings in the triggering to set dask parameters and clean them at the end of execution
- add STAC validation on EOProduct
- add STAC validation in EOQCValidCheck
- intermediate product cache
- EOTemporaryDirectory shared with workers
- DaskClusterMonitor
- EOProduct validation ( STRUCTURE / STAC / MODEL )
- Regex/Folder product search -> List of products in ProcessingUnit
- possible external module load
- convert is now available also as a CLI command
- merging tool for Sentinel-2 L1C/L2A tiles (with no meteo data)
- same name for coordinates and dimensions is now possible
- improvements of nominal product type mapping models

API Breaking changes:

- Dask context gateway "workers" params become "n_workers" to be in accordance with the localCluster n_worker param
- ProductStore get a cancel parameter on the close call to cancel all ongoing operations (mostly dask stuff but can be
  any async)
- Not a real API change but the exit code on the triggering can vary depending on the exception raised. Still 0 in case
  of no error
- Processors have to provide their input and output validation schemas. It can be empty json if no rule
- Processors now have an optional mode parameter on the run method
- triggering always uses run_validating but the validation mode is turned to STRUCTURE if triggering__validate is false
- EOProduct.shortnames returns a Mapping, i.e the user can't change the content directly; it has to use the setters of
  shortnames of EOProduct
- EOQCProcessor takes a list of config folders. If it is none it will uses the qualitycontrol__folder only
- EOQCProcessor no longer allows specifying a checklist, always uses the type search mechanism, except it default config
  builder is replaced
- default_filename_convention 3 digits CRC is now computed on the attrs dict hash, thus it gives the same value at each
  consecutive calls with the same product

Deprecated:

- remove EOProduct and EOGroup add_group methods, they are deprecated
- remove EOSafeStore, EOZarrStore, EONetCDFStore, EOCogStore load_container methods, they are deprecated
- remove EOPRoduct set_type, deprecated
- remove enter and exit on EOProduct as it is not a context manager
- remove update_attrs and replace_attrsfrom eo_abstract
- ProcessingStep :CPM no longer enforce a specific API for function calls for the algorithm, as it doesn't add anything
  but constraints. Free choice on xarray/numpy function signature
- Conveniences.get_product_type and set_product_type set as deprecated; one should directly use the
  EOProduct/EOcontainer methods to avoid circular dependencies
- parameter dask__compute__step is no longer needed as the dask computation flow has been corrected

Please find the technical changes since the previous version in the file.

### Issues

| id  | state  | title                                                                                           |
|-----|--------|-------------------------------------------------------------------------------------------------|
| 786 | closed | Group attribute with problematic character                                                      |
| 784 | closed | EOZarrStore cannot load zarr if there's a coordinate with 'time' dimension and duplicate values |
| 783 | closed | Mappings do not supports dot in subproduct names                                                |
| 780 | closed | Sentinel-2 EOPF Metadata Type Inconsistency in XML-to-Zarr Transformation                       |
| 775 | closed | Missing parameters in Sentinel-3 SLSTR/OLCI metadata                                            |
| 772 | closed | Implement fixed CRC computation on filename                                                     |
| 771 | closed | mappings: to_str_lower doesn't work if multiple elements                                        |
| 768 | closed | External accessor load in mappings                                                              |
| 765 | closed | CPM documentation                                                                               |
| 763 | closed | Same name of a 2D coordinate and a 1D dimension in Sentinel-1 GRD product                       |
| 759 | closed | SRAL and MWR L0 product type maps for conversion                                                |
| 757 | closed | Add default configuration file load on processors                                               |
| 756 | closed | Define chunking on Sentinel 1 L1 products                                                       |
| 755 | closed | Overall complexity refactor                                                                     |
| 754 | closed | EOQC on unique dimension name                                                                   |
| 749 | closed | remove deprecation related to eopf_category                                                     |
| 746 | closed | EOContainer checks in EOQC                                                                      |
| 745 | closed | Mypy checks fail on cryptography library                                                        |
| 727 | closed | Invalid UTM zone id in L1C Mapping                                                              |
| 719 | closed | Implement attribute merging mecanism                                                            |
| 716 | closed | GRD converted products - various issues                                                         |
| 710 | closed | duration in EOproduct name can be longer than 9999 s                                            |
| 707 | closed | Bug in function EOProduct.get_default_file_name_no_extension                                    |
| 706 | closed | Some stac_discovery properties are not set correctly for converted S1 SLC and GRD products      |
| 701 | closed | Pass store params from triggering to the store input/output, also on breakpoints                |
| 697 | closed | Outdated eopf on PyPi (2.5.2)                                                                   |
| 689 | closed | Mismatch between eopf-stac-extension properties in stac_discovery and specification             |
| 686 | closed | Update documentation on Converter                                                               |
| 681 | closed | Triggering : Add global s3 secret direclty in the payload + resolve secret VENV                 |
| 680 | closed | `DaskContext::_setup_gateway_cluster` should fail if the `reuse_cluster` cluster does not exist |
| 678 | closed | Update dask context documentation                                                               |
| 677 | closed | Offuscate s3 credentials in logs                                                                |
| 675 | closed | mapping: error converting some meteo variables                                                  |
| 672 | closed | Mapping issue when converting old met_tx variable (2019)                                        |
| 671 | closed | Get back the classic 'r','w','a' possibilities                                                  |
| 670 | closed | Computing: get the validate input fonction from S2MSI projects                                  |
| 668 | closed | New EOContainer naming convention                                                               |
| 665 | closed | Triggering/ZarrStore : parallel writings of products                                            |
| 664 | closed | product conversion: encoding information lost for products comming from init_function ?         |
| 662 | closed | Triggering: refactor payload parsing to dataclasses/from dict                                   |
| 641 | closed | variable attribute standard_name should not appear as "unknown"                                 |
| 639 | closed | Unable to open product samples from EOPF website with CPM 2.5.2                                 |
| 629 | closed | Remove deprecated add_group and load_container methods                                          |
| 606 | closed | Fill STAC asset dictionary when writing EOProduct                                               |
| 597 | closed | Merging tool                                                                                    |
| 594 | closed | Update/Enhance short_names retrieval mechanism                                                  |
| 441 | closed | Needs for substituting an existing Processing Unit                                              |
| 254 | closed | Product validation                                                                              |

## Release 2.5.9 - Release date: 27/07/2025

### Description

Minor patch on numpy version to unblock Asgard install

### Issues

| id  | state  | title                                                                          |
|-----|--------|--------------------------------------------------------------------------------|
| 752 | closed | Incompatibility between CPM > 2.5.5 and TensorFlow due to strict NumPy pinning |

## Release 2.5.8 - Release date: 19/05/2025

### Description

This release introduces mappings for S02 L1C/L2A as well as S03 SLS RBT/LST/FRP. However, this should be treated as a
beta release. Further corrections to the mappings are underway and will be released in subsequent versions, 2.5.9 and
2.6.0.

### Issues

| id  | state  | title                                                                                           |
|-----|--------|-------------------------------------------------------------------------------------------------|
| 742 | closed | Zarr version is not compatible with asgard                                                      |
| 739 | closed | Add changelog in pypi page                                                                      |
| 736 | closed | Missing `add_offset` `scale_factor` `fill_value` and `units` for AOT and WVP in S2 L2A products |
| 734 | closed | Monitor dask cluster health                                                                     |
| 732 | closed | Add external path to import in payload external modules                                         |
| 731 | closed | Conversion of Sentinel-3 SLSTR L2 FRP fails                                                     |
| 713 | closed | Add proper testing on the to_datatree and from_datatree feature                                 |
| 676 | closed | Publish to pytest pypi in CI/CD for tags                                                        |
| 643 | closed | Datetime value of 'null' must be without double quotes                                          |
| 620 | closed | S1 OCN and S2 L1C conversions error                                                             |

## Release 2.5.7 - Release date: 28/04/2025

### Description

### Issues

| id  | state  | title                                                      |
|-----|--------|------------------------------------------------------------|
| 724 | closed | define mandatory STAC metadata                             |
| 721 | closed | Triggering : handle exit codes + error handling strategy   |
| 720 | closed | Add license header in all files                            |
| 709 | closed | Error of missing RFI annotation data  in S-1 IW GRDH scene |
| 702 | closed | Move back merging tools to CPM                             |
| 700 | closed | Misconceptions Regarding Cloud Optimized GeoTIFF (COG)     |
| 688 | closed | Insert verifications with official STAC schemas in EOQC    |
| 674 | closed | Investigate why flit doesn't find the version from git     |

## Release 2.5.6 - Release date: 21/03/2025

### Description

- update numpy to version 2, and related dependencies upgrades: see
  MR [825](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/825)
- mask and scale updates to match Xarray: see issue [695](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/695)
- Triggering: add as_datatree switch also for output writing; see
  issue [703](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/703)
- Triggering: setup a temporary working folder; see
  issue [659](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/659)
- Triggering: input folder with a regex selector; see
  issue [656](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/656)
- write some specifications on intermediate product naming convention in PDFS; see
  issue [613](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/613)

### Issues

| id  | state  | title                                                                      |
|-----|--------|----------------------------------------------------------------------------|
| 703 | closed | Add as_datatree switch also for output writing in triggering               |
| 695 | closed | Scaling/unscaling when writing                                             |
| 679 | closed | Inconsistency of the EOZarrStore in CPM 2.5.4                              |
| 659 | closed | Triggering: setup a temporary working folder                               |
| 657 | closed | Computing: Allows list of products/container in PU input dicts             |
| 656 | closed | Triggering: input folder with a regex selector                             |
| 613 | closed | write some specification on intermediate product naming convention in PDFS |

## Release 2.5.5 - Release date: 01/03/2025

### Description

- update uvicorn: see issue #648
- move Ipython depency to notebooks tag: see issue #630
- handle specific SCALE_FACTORS: see issue #547
- handle masked arrays as Xarray: see issue #534
- EOObject tree method was refactored: see MR !811
- temporary fix for Sentinel 1 OCN product: see MR !809
- allow additional attributes under Xarray attributes: see MR !808

### Issues

| id  | state  | title                                                   |
|-----|--------|---------------------------------------------------------|
| 669 | closed | Changes in PFSD                                         |
| 648 | closed | Update uvicorn                                          |
| 630 | closed | Remove IPython dependecy from base eopf-cpm dependecies |
| 547 | closed | Handle specific SCALE_FACTORS                           |
| 534 | closed | Why the EOPF-CPM opens arrays as masked arrays?         |

## Release 2.5.4 - Release date: 18/02/2025

### Description

- add additional QC checks: see MR [779](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/779)
- fix coordinates association with variables, see
  issue [653](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/653)
- fix dtype conversion with mapping: see issue [652](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/652)
- fix support old Sentinel products: see issue [651](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/651)
- fix update PyPi packaging infos: see issue [649](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/649)
- fix Zarr writing for datetime data: see issue [637](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/637)
- update docs on EOProduct Update/Append mode: see
  issue [647](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/647)
- update docs on triggering parameters: see issue [640](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/640)

### Issues

| id  | state  | title                                                                        |
|-----|--------|------------------------------------------------------------------------------|
| 673 | closed | CI : use tagged version of Python Build Env Docker instead of CPM build ones |
| 667 | closed | Docs: Update doc according to public gitlab + pypi                           |
| 653 | closed | Coordinates not associated to variables                                      |
| 652 | closed | Mapping: final variable dtype is wrong.                                      |
| 651 | closed | Open Sentinel-3 Zarr products fails with EOZarrStore (CPM 2.5.2)             |
| 649 | closed | Update PyPi pckaging infos                                                   |
| 647 | closed | Update Docs on EOProduct Update/Append mode                                  |
| 640 | closed | Add all the triggering parameters possible in docs                           |
| 637 | closed | Conflict with units Attribute in EOZarrStore Writing Using eopf_2.5.2        |
| 493 | closed | Jinja2 security issue                                                        |

## Release 2.5.3 - Release date: 03/02/2025

### Description

### Issues

| id  | state  | title                                                       |
|-----|--------|-------------------------------------------------------------|
| 626 | closed | EOContainer Restriction to Same Product Types in EOPF 2.5.1 |

## Release 2.5.2 - Release date: 16/01/2025

### Description

- refactoring of quality control ; see MR !692
- refactoring of EOZarrStore.load() to address container loading problems; see issues #604, #612 and #623
- stac_discovery corrections; see issue #624
- conversions within pytest are now working; see issue #621
- added missing dependencies, i.e. bs4 and IPython; see issue #618
- added EOPF-CPM version in the pyproject.toml; see issue #616
- add a temporary fix to support DataTree.to_zarr(), when the DataTree is obtained from an EOProduct; see issue #608
- add support for automatic decoding of datetime EOVariables for the EOZarrStore; see issue #611
- upgrade dependencies to avoid security issues, i.e. python-multipart and aiohttp; see MR !769

### Issues

| id  | state  | title                                                                                                                                         |
|-----|--------|-----------------------------------------------------------------------------------------------------------------------------------------------|
| 624 | closed | STAC definition in metadata (stac_discovery)                                                                                                  |
| 623 | closed | Issues with Product Structure and Coordinate Format in EOZarrStore for Version eopf 2.5.1                                                     |
| 621 | closed | Conversion Error only with pytest and only with S1 OCN products                                                                               |
| 618 | closed | Missing dependencies : BS4 + IPython ...                                                                                                      |
| 617 | closed | Update https://cpm.pages.eopf.copernicus.eu/eopf-cpm/main/srn.html                                                                            |
| 616 | closed | Add Version of CPM in the pyproject file ?                                                                                                    |
| 612 | closed | converting to zarr format bug                                                                                                                 |
| 611 | closed | How to decode read data to datetime?                                                                                                          |
| 608 | closed | Error with `EOProduct.to_datatree()` upon writing to Zarr: ValueError: 'coordinates' found in both attrs and encoding for variable 'aod1240'. |
| 604 | closed | Container structure distorted when stored in zarr                                                                                             |
| 523 | closed | Triggering for EOQC                                                                                                                           |

## Release 2.5.1 - Release date: 02/12/2024

### Description

Features:

- Added support for S02 L1A and L1B conversions to zarr #598
- Mappings developed till version 2.4.5 were added to `eopf/store/legacy_mapping`. One can switch between mappings by
  changing the `eopf.toml` under `eopf/config/default` !749
- EOObject can be directly comparend as `__eq__` and `__ne__` have been implemented for EOContainer, EOProduct, EOGroup
  and EOVariable !754

Fixes:

- add overrides package as a dependency #596
- spelling corrections !757
- updates of libraries due to security issues !756
- removed several `eopf:` metadata, no longer part of the eopf stac extension !752
- corrected the EOVariable assignment of dimensions !750
- fixed altering of EOVariable by some fill_value !745

### Issues

| id  | state  | title                                                     |
|-----|--------|-----------------------------------------------------------|
| 599 | closed | Add legacy mappings in version 2.5.1                      |
| 598 | closed | Integrate S02 MSI L1A/L1B in eopf from sentineltoolbox    |
| 596 | closed | overrides package missing in pyproject                    |
| 581 | closed | Upgrade xarray to latest version when upgrading the EOPF. |

## Release 2.5.0 - Release date: 10/11/2024

### Description

Major updates to converted products structure for Sentinel 1 L1 and L2, Sentinel 2 L1C and L2A, Sentinel 3 L1 and L2 (
except SRAL)

Features:

- Sentinel 2 L1C and L2A products now follow the product definition envisioned by Best Practices
- Setntine 3 L1 and L2 products now follow the product definition envisioned by Best Practices; except S03AHRL1B and
  S03AHRL2B which are not currently supported

Fixes:

- Sentinel 1 L1 and L2 products have been updated, conversion will output EOContainers as top level, and corrected.

Regression:

- Access to EOVariables via short names is currently not working; to be corrected with future releases.

### Issues

| id  | state  | title                                                                                                                                                               |
|-----|--------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 593 | closed | Failure during Conversion of S1A_IW_OCN__2S Products: "eopf.exceptions.errors.StoreLoadFailure: Url is requested with this mapping to apply formatters : S01SIWOCN" |
| 575 | closed | Sentinel-1 L12 Mapping                                                                                                                                              |

## Release 2.4.5 - Release date: 07/11/2024

### Description

### Issues

| id  | state  | title                                                                                                                                                         |
|-----|--------|---------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 592 | closed | S3A_SY_2_VG1 (EUROPE) Failure During Product Conversion to ZARR. "Missing one required property in product to generate default filename : sat:relative_orbit" |
| 590 | closed | S3A_SY_2_SYN Failure During Product Conversion to ZARR. "Missing one required property in product to generate default filename : sat:relative_orbit"          |
| 583 | closed | S3B_SL_2_LST failure during conversion to ZARR 'sequence item 0: expected str instance, NoneType found'                                                       |

## Release 2.4.4 - Release date: 22/10/2024

### Description

Fixes

- S3 SLC LST corrections
- Stac discovery corrections for all mappings
- Removed Scipy dependency, no longer used

### Issues

| id  | state  | title                                                                                                                                                      |
|-----|--------|------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 584 | closed | S3A_SL_2_FRP conversion to ZARR fails 'eopf.exceptions.errors.StoreLoadFailure: cannot access local variable 'ds' where it is not associated with a value' |
| 580 | closed | Dependency Conflict Issue: pyrugged and eopf with scipy Version Requirements                                                                               |

## Release 2.4.3 - Release date: 15/10/2024

### Description

Features:

- Sentinel L1 and L2 mapping updates

## Release 2.4.2 - Release date: 14/10/2024

### Description

Fixes:

- Mask and Scale correction on the EOZarrSTore
- S2 L1C support for PSD 15

Feature:

- Processing Units with Self-Descriptive Static Methods for Enhanced Orchestration

### Issues

| id  | state  | title                                                         |
|-----|--------|---------------------------------------------------------------|
| 565 | closed | mask_and_scale not working with EOZarrStore                   |
| 541 | closed | Sentinel-2 MSIL1C Store load failure due to invalid xml xpath |

## Release 2.4.1 - Release date: 08/10/2024

### Description

Fixes:

- EOPF-CPM formatter raises exception when data value is NaN #577
- Sentinel L1C and L2A Zarr naming incorrect #572
- Downgrade eccodes to avoid test issues

Features:

- S2 L1C support for PSD 15 #541
- POC : Use function to initialize EOProduct in SafeStore

Docs:

- Update of Mapping documentation

### Issues

| id  | state  | title                                                      |
|-----|--------|------------------------------------------------------------|
| 577 | closed | eopf-cpm formatter raises exception when data value is NaN |
| 572 | closed | Sentinel2 L1C and L2A Zarr naming incorrect                |

## Release 2.4.0 - Release date: 25/09/2024

### Description

2.4.0

# Features:

- Introduced product versioning in the mappings, i.e. same product with different baselines. Mapping are now uniquely
  identified by << type >> and << processing_version >>. Some changes were necessary in the EOSafeStore,
  EOPFMappingManager, EOPFMappingFactory
- Introduced an alternative method to recognise SAFE products via custom code. Hence, new concepts were introduced:
  EOPFProductRecognitionFactory and EOProductRecognition. Hence, if the regex recognition pattern is not capable of
  recognizing a particular SAFE product type and processing_version, one can develop a custom EOProductRecognition
- EOZarrStore supports updating an existing product
- EOProduct short_names can be set via a custom dictionary or by providing the product type and processing_version
- EOSafeStore
    - << load >> method supports only retrieving product metadata via <<metadata_only>> parameter
    - can << load >> EOContainers
- Add new formatters for product metadata: auto, to_number

# Fixes:

- AnyPath
    - << basename >> method corrected for Windows
    - << glob >> method correctly identifies zip protocol
- Git repository broken on Windows corrected
- S3 LST & RBT are not missing product attributes
- S2 L2A
    - support old reprocessed products
    - products respecting PSD14 and PSD15 are now supported
    - b03_10m was re-added to the product
- EOContainer, EOProduct, EOGroup, EOVariable string representation improved
- upgrade of some internal dependencies to avoid security issues
- DataTree returned by Processing Units is now supported

# API changes

- With the new EOPFMappingFactory it is easier to register custom mappings or mapping folder; one can directly pass the
  file or directory path at initialization without needing to modify the EOConfiguration file.
- With the introduction of productversioning mechanism, all functionalities using mappings need also to pass the  <<
  processing_version >>
- As EOSafeStore supports loading containers, all mappings should contain the <<eopf_category>> attribute in the <<
  other_metadata >> section for each EOProduct and EOContainer described

# Deprecation warnings:

- << load_container >> method from EOSafeStore and EOZarrStore are now deprecated; their functionality is incapsulated
  in the << load >> method.

### Issues

| id  | state  | title                                                                                        |
|-----|--------|----------------------------------------------------------------------------------------------|
| 570 | closed | AnyPath.basename doesn't work correclty on windows                                           |
| 568 | closed | Git repository broken on windows                                                             |
| 567 | closed | Using mapping factory broken between 2.3.0 and "main"                                        |
| 558 | closed | Missing metadata using EOSafeStore                                                           |
| 557 | closed | CPM doesn't convert Sentinel -2  L2A   old SAFE Products to EOPF Zarr i.e from  2019         |
| 555 | closed | Size of converted S2  L2A ZARR  products deviates significantly from S2 L2A  and S2 L1C SAFE |
| 554 | closed | AnyPath.glob() does not identify zip protocol                                                |
| 448 | closed | ZarrStore should support Update an existing product                                          |
| 443 | closed | EOVariable short names  and EOProduct mappings dependency.                                   |

## Release 2.3.2 - Release date: 26/08/2024

### Description

### Issues

| id  | state  | title                                                                                                        |
|-----|--------|--------------------------------------------------------------------------------------------------------------|
| 548 | closed | Some metadata are not extracted correctly                                                                    |
| 546 | closed | EOVariables retrieving grib data persist legacy coordinates                                                  |
| 545 | closed | Issue using ZarrStore in mode=OpeningMode.CREATE                                                             |
| 542 | closed | Move out `ADF` class from `eopf.computing.abstract` to `eopf`                                                |
| 540 | closed | Typing: use Mapping instead of dict for typing the `ProcessingUnit.run` method.                              |
| 538 | closed | Update in signature of ProcessingUnit breaks all interfaces (typing-wise) when upgrading from 2.2.1 to 2.3.0 |
| 535 | closed | Migrate from `datatree` to `xarray.core.datatree`                                                            |
| 504 | closed | Support: assign coordinates on group dimensions                                                              |
| 387 | closed | Bad exception raised when missing coordinates group in mapping                                               |

## Release 2.3.1 - Release date: 07/08/2024

### Description

### Issues

| id  | state  | title                                                                                                          |
|-----|--------|----------------------------------------------------------------------------------------------------------------|
| 543 | closed | Coordinates attributes are lost during creation of EOProduct                                                   |
| 539 | closed | Migration from 2.2.1 to 2.3.0 -> `TypeError: 'EOProduct' object does not support the context manager protocol` |

## Release 2.3.0 - Release date: 19/07/2024

### Description

### Issues

| id  | state  | title                                                                                     |
|-----|--------|-------------------------------------------------------------------------------------------|
| 524 | closed | Incorrect conversion nanometer <-> micrometer in the mappings                             |
| 518 | closed | Unable to open S1 IW_OCN__2S Products with EOZarrStore after conversion from SAFE to ZARR |
| 516 | closed | Upgrade Mypy dependency 1.7.0 -> 1.10.0                                                   |
| 501 | closed | STAC change : eopf:type becomes product:type                                              |
| 433 | closed | Update/Enhance breakpoints mechanism                                                      |
| 372 | closed | Add EOPF container structure to wrap EOProducts                                           |

## Release 2.2.1 - Release date: 25/06/2024

### Description

### Issues

| id  | state  | title                                                      |
|-----|--------|------------------------------------------------------------|
| 461 | closed | Being able to use xarray "Datatree/Dataset" Data Structure |

## Release 2.2.0 - Release date: 17/06/2024

### Description

* Upgrade of xarray and dask dependencies
* Improvement of some warning messages
* Possibility to copy EOvariable, EOGroup and EOProduct
* Conversion of all common ADF into xarray datasets
* Creation of the CADU store
* Creation of map_overlap function for xarray dataset
* Compatibility with xarray datatree

### Issues

| id  | state  | title                                                                                 |
|-----|--------|---------------------------------------------------------------------------------------|
| 494 | closed | Dep vulnerability for Authlib & jupyter_server_proxy                                  |
| 488 | closed | Replace Python warning with eopf.logging.warning                                      |
| 481 | closed | Upgrade xarray dependency                                                             |
| 462 | closed | Streaming mode for the L0 CADU processing component.                                  |
| 442 | closed | Add a `map_overlap` function that accepts Xarray data structures instead of Dask ones |
| 438 | closed | ADFs Management                                                                       |
| 373 | closed | Suspicious gps_time_days coordinates in S3 SLSTR L0 product                           |
| 356 | closed | Unexpected dims and missing coords for user_data with a S3 SLSTR L0 Product           |
| 299 | closed | S3 L0 ALT is failling integration tests due to history                                |
| 268 | closed | Enable the copy of EOProduct or EOGroup or EOVariables                                |
| 198 | closed | size of created zarr is different from convert and from write                         |

## Release 2.1.0 - Release date: 31/05/2024

### Description

### Issues

| id  | state  | title                                                       |
|-----|--------|-------------------------------------------------------------|
| 475 | closed | CPM build environment for some versions                     |
| 469 | closed | Test s3 and zip files within accessors + document accessors |
| 459 | closed | Zarr eoproduct are no longer consolidated                   |
| 440 | closed | EOVariable attributes handling regarding xarray attributes  |
| 417 | closed | Simple arithmetic operations with EOVariables are incorrect |
| 410 | closed | Open EOProduct in raw mode, without applying scale and mask |
| 397 | closed | EOVariable drop some attributes                             |
| 393 | closed | Write/complete apidoc for each accessor                     |
| 322 | closed | Issue when converting a S2 L0 SAFE Product to Zarr (1.3.0)  |

## Release 2.0.3 - Release date: 30/04/2024

### Description

* Compatibility with windows
* Dask graph function restored
* Upgrade `eopf[docs]` dependencies
* Deprecated set_type
* A product is no longer needed to get shortnames from mappings, use parse_shortnames on EOPFMappingManager
* Enable copy() and deep_copy on EOProduct/EOGroup/EOVariables

Internal changes:

* ProductType is no longer stored in the EOProduct but in the Attributes of EOProduct in eopf:type ( this was implicitly
  the case as we automatically set type=eopf:type)
* Removed add_variable/add_group internal calls
* Homogeneize chunks settings in accessors

### Issues

| id  | state  | title                                                              |
|-----|--------|--------------------------------------------------------------------|
| 454 | closed | get back dask graph feature                                        |
| 453 | closed | Remove add_group/add_variable calls                                |
| 452 | closed | ProductType should come from eopf:type attribute on EOProduct      |
| 446 | closed | Upgrade `eopf[docs]` dependencies                                  |
| 444 | closed | ADF dataclass should now have `path: AnyPath` in eopf-cpm >= 2.0.1 |
| 431 | closed | EOZarrStore has asymetric API within OPEN/CREATE                   |
| 430 | closed | set_type/short_names needs an actual product to be applied         |
| 388 | closed | Homogeneize accessor chunk parameters                              |

## Release 2.0.2 - Release date: 21/04/2024

### Description

- Documentation updates
- EOVariable.data now points to Xarray
- Resolve regression in breakpoints and triggering
- Update Sentinel 1 Level 1 GRDH maps
- Corrected issues on impeding the load of Sentinel 1 Level 0 products
- Correction on displaying EOProduct.tree in Jupyter notebooks
- Resolve EOZarrStore has asymmetric open API OPEN/CREATE

### Issues

| id  | state  | title                                       |
|-----|--------|---------------------------------------------|
| 455 | closed | test.zarr file inside output.zarr directory |

## Release 2.0.1 - Release date: 15/04/2024

### Description

Corrections on version 2.0.0, mainly related to Sentinel 2 conversions
EOVariable Xarray DataArray can now be accessed as EOVariable.data (previously it was ._data)
EOVariable Dask Array can be accessed via EOVariable.data.data

### Issues

| id  | state  | title                                                                             |
|-----|--------|-----------------------------------------------------------------------------------|
| 428 | closed | EOP Structure  not written correctly by zarr store                                |
| 427 | closed | Sentinel-2 products conversion not working any more in EOPF CPM 2.0.0             |
| 424 | closed | S2 L1C Angles Grid: Incorrect offset is applied                                   |
| 422 | closed | StoreMissingAttr: Unrecognized eopf:timeline attribute, should be NRT/24H/STC/NTC |
| 420 | closed | Issue in S02MSIL2A mapping                                                        |
| 418 | closed | Modify product type S03SYNL2_ into S03SYNSDR                                      |

## Release 2.0.0 - Release date: 03/04/2024

### Description

Synopsis:

- Coordinates of EOVariables are no longer stored separately under the coordinates EOGroup, they are now moved within
  the EOVariables.

- Support `Xarray` and `Zarr` libraries reading of EOVariables written on disk as zarr.

Major changes:

- `EOSafeStore` and `EOZarrStore` were rewritten to support coordinate changes & simplify functionality.

- Introduced dynamic mappings handled by `EOPFMappingManager`. That is, mappings can expand eo_obj_descriptions and
  values of eo_obj_descriptions based on the legacy products provided.

- All mappings were updated to support the move of coordinates and dynamic mappings.

- Stores and accessors now use the common file utilities, i.e. `AnyPath`

- Delegated EOVariable sub-setting/selection/filtering to `Xarray` functionalities

- add_variable and add_group are deprecated, replaced by standard \[\] set_item function

Corrections:

- Mask & Scale corrections for EOVariables

- S03OLCEFR and S02MSIL2A conversion corrections

- S02MSIL0_ html tree representation generation corrected

- Documentation updates and corrections

- S3 product retrieval corrections

- Metadata harmonization

- CI/CD corrections

Removal:

- Numerical module was removed

- SafeHierarchy was removed

### Issues

| id  | state  | title                                                                                                                       |
|-----|--------|-----------------------------------------------------------------------------------------------------------------------------|
| 413 | closed | Correction of conversion snippet with s3 data in documentation                                                              |
| 409 | closed | CI/CD Python Project Template : updating black formatter                                                                    |
| 407 | closed | Create high-level roadmap for CPM in the documentation                                                                      |
| 406 | closed | `EOProduct.tree()` prints nothing                                                                                           |
| 403 | closed | Can't retrieve attributes from EOProduct                                                                                    |
| 402 | closed | Unable to trigger the whole of a processing unit when it imports a processing step with a non-importable module             |
| 396 | closed | coordinates management with DataArray and DataSet                                                                           |
| 392 | closed | Unable to read Zarr EOProduct on S3: `botocore.exceptions.NoCredentialsError: Unable to locate credentials`                 |
| 390 | closed | Unable to retrieve products from S3                                                                                         |
| 386 | closed | eopf.exceptions.errors.EOStoreProductAlreadyExistsError: Product ... already exists and open mode doesn't allow overwriting |
| 383 | closed | Metadata consistency                                                                                                        |
| 382 | closed | Cannot plot EOvariable without coords/dims anymore                                                                          |
| 380 | closed | Mask and scale is not using the information from the mapping, but the one from the legacy data                              |
| 379 | closed | S3A_OL_1_EFR not converted correctly                                                                                        |
| 378 | closed | S2B_MSIL2A not converted correctly                                                                                          |
| 377 | closed | Incorrect Fill Value handling in the Zarr Store                                                                             |
| 371 | closed | Remove eopf.numerical                                                                                                       |
| 367 | closed | Remove add_variable and add_group to have only __set_item__                                                                 |
| 365 | closed | Description for checking out a target branch is misleading                                                                  |
| 359 | closed | EOPF remove coordinates group                                                                                               |
| 358 | closed | Re-factor the EOSafeStore                                                                                                   |
| 346 | closed | Populate the EOVar short_name and dimensions attrs from already existing fields in the mappings                             |
| 343 | closed | Increased conversion time to zarr for S3 L1 SLSTR and S3 L2 OLCI for version 1.5.0                                          |
| 332 | closed | Fix integration tests                                                                                                       |
| 325 | closed | unzipping results to be homogeneous between zarr and cog                                                                    |
| 324 | closed | MappingMissingError when using S3 protocol                                                                                  |
| 321 | closed | Ability to pass a custom JSON mapping when converting SAFE to ZARR                                                          |
| 301 | closed | S2 L0 html representation can not be generated                                                                              |
| 257 | closed | Remove SafeHierarchy from the accessors                                                                                     |
| 190 | closed | Encaspulate fsspec calls                                                                                                    |
| 150 | closed | filtering using geo_region ROI is not accurate                                                                              |

## Release 1.5.2 - Release date: 16/02/2024

### Description

* Mappings are renamed to correspond with EOProduct types
* STAC metadata are clearly separated in "stac_discovery" and "other_metadata"
* Triggering configuration is improved
* Multiple outputs are now possible in the triggering configuration

### Issues

| id  | state  | title                                                                                          |
|-----|--------|------------------------------------------------------------------------------------------------|
| 363 | closed | EOPF + Dask Diagnostics                                                                        |
| 345 | closed | Rename the mappings as per the eopf:type                                                       |
| 335 | closed | EOProduct attributes should be separated into two groups "stac_discovery" and "other_metadata" |
| 333 | closed | add one character inthe EOPF product file name convention                                      |
| 323 | closed | Using custom mapping with the triggering                                                       |
| 310 | closed | The triggering opens the output product with url set in the joborder/payload file              |
| 283 | closed | Add the possibility to output multiple EOProducts from a processing unit                       |

## Release 1.5.1 - Release date: 11/02/2024

### Description

Fixes & Updates

- update and document DaskContext
- mapping updates:
    - update S1 L0 mappings with new mechanism for finding files based on patterns with regex
    - update S1 L1 mappings by allowing RFI variables to be optional
    - update S3 L1 and L2 mappings based on ACRI mappings
    - add S3 L2 SLSTR FRP mapping
    - add S3 L2 OLCI ERR mapping
- correct Zarr writing with chunks under Dask concatenate operations
- add a new common mechanism to treat file/folder locations
- EOVariable now uses coordinates for the following functions:
    - loc()
    - sel()
    - plot()
- add detailed representation of EOProduct.tree() under CLI

API changes:

- No longer possible to call "coordinates" on EOVariable to retrieve the list of coordinates groups associated to this
  variable, instead call "coordinates_dict" to retrieve the dictionary of associated coordinate group

### Issues

| id  | state  | title                                                                     |
|-----|--------|---------------------------------------------------------------------------|
| 364 | closed | Document and update DaskContext                                           |
| 361 | closed | Problem reading attributes with version 1.4.1                             |
| 353 | closed | Full compute with dask arrays using `.concatenate()` as a final operation |
| 351 | closed | Issue when opening a product with `1.5.0`                                 |
| 349 | closed | Put back the normal behaviour of the coordinates group                    |
| 348 | closed | Change "ancilliary" to "auxiliary" in S03SLSLST_mapping.json              |
| 340 | closed | Test fail on rasterio >=1.3.3 and dask 2022.6.1                           |
| 339 | closed | Investigate problems with cfgrib version 0.9.10.4                         |
| 338 | closed | To investigate tests and remove/update them                               |
| 330 | closed | problem with add_variable                                                 |
| 313 | closed | Working example of a toy Processing Chain using Units and Steps           |
| 298 | closed | Conversion of L0 products from SAFE to Zarr fails (v1.3.0)                |
| 292 | closed | Plotting an EOVariable do not use the coordinates                         |
| 287 | closed | Unable to index by label an EOVariable                                    |
| 242 | closed | remove non-standard variable attributes                                   |
| 223 | closed | CPM does not update array attributes fields properly                      |
| 189 | closed | add dimensions in variable attributes                                     |

## Release 1.5.0 - Release date: 09/01/2024

### Description

Features:

- upgrade to Python 3.11, i.e. Python 3.11.7
- upgrade of dependecies to recent versions
- masking and scaling mechanism has been re-written, now under EOVariable
- documentation corections/updates
- added warning for defining multiple mappings for the same product type
- S2 MSIL1C, S2 MSIL2A, S3 L0, S3 OL 1, S3 SL 1, S3 SL 2, S3 OL 2 and S3 SY 2 mappings were updated:
    - corrected long_name
    - Fill_Value corrections
    - add dtype attributes
    - add short_name attributes
    - add dimensions attributes
    - target_path corrections
- reduced complexity for L0 writers
- refactoring of EOConfiguration

Known issues:

- Conversions to EOCog format via EOCogStore need corrections (issue 341)
- S3 L2 OL conversion to zarr takes a long time ~2400s (issue 343)
- S3 L1 SL conversion to zarr takes a long time ~2500s (issue 343)

### Issues

| id  | state  | title                                                                                                                            |
|-----|--------|----------------------------------------------------------------------------------------------------------------------------------|
| 329 | closed | Upgrade to newer versions of xarray                                                                                              |
| 328 | closed | CogStore extension to be changed from "cogs" to "cog"                                                                            |
| 320 | closed | EOLogging import error (v1.4.0)                                                                                                  |
| 319 | closed | MappingMissingError: while converting S2 L2A tile to Zarr format (v1.4.0)                                                        |
| 318 | closed | EOConfiguration singleton not accessible (v1.4.0)                                                                                |
| 315 | closed | Add an exception with an  explicit message when opening a EOproduct (in OPEN mode) with the wrong file type                      |
| 309 | closed | Check/Warn if multiple mappings defined for same product type                                                                    |
| 308 | closed | Writing EOProduct create additional group v1.4.0                                                                                 |
| 307 | closed | Add BP members as reporters in CPM gitlab                                                                                        |
| 306 | closed | Product conversion issue from a legacy SAFE `S2._MSIL1C_.*SAFE`  to Zarr (1.4.0)                                                 |
| 302 | closed | SonarQube fails on 1.4.0 due %comments                                                                                           |
| 300 | closed | convert_file from eopf.store.conveniences has issues                                                                             |
| 297 | closed | Rich Display shows nothing for Zarr opened with EOProduct (cpm version 1.3.0)                                                    |
| 296 | closed | Dangerous behaviour when writing breakpoints                                                                                     |
| 295 | closed | Loggers stop working after first instanciation of an EOProduct                                                                   |
| 293 | closed | Infinite loop observed in a dask.delayed context when initializing an EOProduct                                                  |
| 290 | closed | Persist to Zarr and EOProduct created from scratch                                                                               |
| 288 | closed | Bug in EOProduct display in notebook                                                                                             |
| 276 | closed | masking array fails if valid_min/valid_max not defined                                                                           |
| 275 | closed | the link provided in the https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/blob/develop/README.rst?ref_type=heads are not working |
| 270 | closed | Setting EOProduct.product_type, using EOProduct.product_type features                                                            |
| 260 | closed | GitPython security issue                                                                                                         |
| 179 | closed | Improve test coverage on tracing and product                                                                                     |
| 137 | closed | the short_name attribute of an EOProduct obtained via a subset is empty                                                          |
| 91  | closed | Test may randomly fail as dask threads are not yet finished                                                                      |

## Release 1.4.0 - Release date: 16/11/2023

### Description

**API impact:**

* EOProduct no longer accepts a store in storage but a ProductStore class to handle internaly the lifetime of the
  store : storage_driver and url to be used instead of storage

**non-API impact:**

* Store must no be manually instantiated but the storeFactory should be used
* Store have an Open static function to create a product initialized with the correct Store class
* Imports in module are reworked

**Product-specific changes:**

* S1 Reduce high memory consumption
* S1 EW/IW/SM/WV minor mapping corrections
* S1 L1 GRD/SLC:
* major mapping corrections
* conversion from zarr to safe added
* S1 L2 OCN IW/SM: major mapping corrections and sliceProductFlag corrected
* S3 SL: mapping updates to avoid naming EOGroups as python reserved words, e.g., in -> inadir
* S3: corrected scale_factor to be as per legacy products

**General changes:**

* Replace deprecated pkg_resources
* Fix EOProduct tree function for command line interfaces
* Refactoring of accessor recovering EOP attributes from .dat files
* Refactoring accessors to provide dask array with chunks
* Refactoring of unit testing
* Add more explicit errors for mapping and zarr path
* Test for filenotfound before opening a file

**Docs updates:**

* Add a table on supported legacy products
* Add coding rule on documentation dev guide

### Issues

| id  | state  | title                                                                   |
|-----|--------|-------------------------------------------------------------------------|
| 284 | closed | Remove Github references for the previous CSC-DPR from the docs/website |
| 272 | closed | More explicit message for mapping errors                                |
| 271 | closed | More explicit message when trying to open invalid zarr path             |
| 269 | closed | Strange behaviour with open eoproduct/close store                       |
| 261 | closed | deprecated module pkg_resources                                         |
| 251 | closed | Issue on sliceProductFlag for S1 L2 OCN IW and SM                       |
| 249 | closed | FixedMemMap strange use                                                 |
| 248 | closed | Determine a way to saveguard cpm dependencies                           |
| 245 | closed | add the list of supported product types in the CPM documentation        |
| 244 | closed | manage and detail debug mode with intermediate outputs                  |
| 243 | closed | Data and CI changes                                                     |
| 241 | closed | Add coding rule on documentation dev guide                              |
| 240 | closed | Accessor refactoring to provide dask arrays with chunks                 |
| 235 | closed | High memory usage for S1 conversion                                     |
| 227 | closed | Refactor the unit testing                                               |
| 183 | closed | S1 OCN two variables to be reshaped                                     |
| 163 | closed | High memory usage for conversions                                       |
| 107 | closed | Metadata after conversion violates STAC standard                        |

## Release 1.3.0 - Release date: 21/09/2023

### Description

- Security updates
- Documentation updates
- Improve RAM usage on conversions
- Improve time on Sentinel-1 Level-1 products
- Add design justification mechanism
- Add release note mechanism
- Fixes on EOZarrStore and EOCogStore
- Refactoring:
    - configuration module
    - logging module
    - accessors
    - ProcessingStep
- Major map updates
    - Sentinel-1 Level-0 maps
    - Sentinel-1 Level-1 maps
    - Sentinel-1 Level-2 maps
- Minor Map fixes:
    - Sentinel 3 Level-1 SLSTR & Level-2 SLSTR maps

## Release 1.1.0 - Release date: 13/02/2023

### Description

- Full Python 3.10 support
