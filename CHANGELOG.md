
EOPF-CPM changelog file
=======================


All notable changes to the EOPF-CPM are documented in this file. 


# Future/unreleased milestones

## Milestone 2.0.3 - Due date: 2024-04-30


| id | state | title |
|-----|-----|-----|
| 454 | closed | get back dask graph feature |
| 453 | closed | Remove add_group/add_variable calls |
| 452 | closed | ProductType should come from eopf:type attribute on EOProduct |
| 446 | closed | Upgrade `eopf[docs]` dependencies |
| 444 | closed | ADF dataclass should now have `path: AnyPath` in eopf-cpm >= 2.0.1 |
| 431 | closed | EOZarrStore has asymetric API within OPEN/CREATE |
| 430 | closed | set_type/short_names needs an actual product to be applied |
| 388 | closed | Homogeneize accessor chunk parameters |



## Milestone 2.1.0 - Due date: 2024-04-30


| id | state | title |
|-----|-----|-----|
| 417 | opened | Simple arithmetic operations with EOVariables are incorrect |
| 393 | opened | Write/complete apidoc for each accessor |
| 372 | opened | Add EOPF container structure to wrap EOProducts |
| 362 | opened | Managing cpm compatibility with Windows |
| 356 | opened | Unexpected dims and missing coords for user_data with a S3 SLSTR L0 Product |
| 322 | opened | Issue when converting a S2 L0 SAFE Product to Zarr (1.3.0) |
| 198 | opened | size of created zarr is different from convert and from write |
| 128 | opened | Thread leak in fsspec |



## Milestone 2.2.0 - Due date: 2024-05-31


| id | state | title |
|-----|-----|-----|
| 408 | opened | Read file from unzipped S3 product with rasterio is either very long or crashing |
| 299 | opened | S3 L0 ALT is failling integration tests due to history |
| 136 | opened | EOPF-CPM-US-READ-2154-SPR_001 S1 L1 cannot be converted back to SAFE |
| 268 | closed | Enable the copy of EOProduct or EOGroup or EOVariables |



## Milestone 2.3.0 - Due date: 2024-07-01


| id | state | title |
|-----|-----|-----|
| 381 | opened | Add the possibility to dirclty write an EOProduct to Safe without convert() |
| 360 | opened | Investigate compatibility with zarr version3.0 |
| 341 | opened | EOCog conversions in 1.5.0 are either deselected or failing |
| 266 | opened | To COG conversion high memory leak with Dask |
| 254 | opened | Product validation |
| 252 | opened | Refactor netcdfaccessor |
| 233 | opened | Add Mapping/Product versioning system |
| 176 | opened | NCDF files in COG conversion |



## Milestone 2.0.2 - Due date: Unknown


| id | state | title |
|-----|-----|-----|
| 455 | opened | test.zarr file inside output.zarr directory |



## Milestone 1.5.3 - Due date: Unknown


| id | state | title |
|-----|-----|-----|
| 405 | closed | On main branch the zarr conversion produces zarrs with no data into variables |
| 404 | closed | CI gitlab : deps-sec failed |



# Past releases

## Milestone 2.0.2 - Release date: 21/04/2024


| id | state | title |
|-----|-----|-----|
| 455 | opened | test.zarr file inside output.zarr directory |



## Milestone 2.0.1 - Release date: 15/04/2024


| id | state | title |
|-----|-----|-----|
| 428 | closed | EOP Structure  not written correctly by zarr store |
| 427 | closed | Sentinel-2 products conversion not working any more in EOPF CPM 2.0.0 |
| 424 | closed | S2 L1C Angles Grid: Incorrect offset is applied |
| 422 | closed | StoreMissingAttr: Unrecognized eopf:timeline attribute, should be NRT/24H/STC/NTC |
| 420 | closed | Issue in S02MSIL2A mapping |
| 418 | closed | Modify product type S03SYNL2_ into S03SYNSDR |



## Milestone 2.0.0 - Release date: 03/04/2024


| id | state | title |
|-----|-----|-----|
| 413 | closed | Correction of conversion snippet with s3 data in documentation |
| 409 | closed | CI/CD Python Project Template : updating black formatter |
| 407 | closed | Create high-level roadmap for CPM in the documentation |
| 406 | closed | `EOProduct.tree()` prints nothing |
| 403 | closed | Can't retrieve attributes from EOProduct |
| 402 | closed | Unable to trigger the whole of a processing unit when it imports a processing step with a non-importable module |
| 396 | closed | coordinates management with DataArray and DataSet |
| 392 | closed | Unable to read Zarr EOProduct on S3: `botocore.exceptions.NoCredentialsError: Unable to locate credentials` |
| 390 | closed | Unable to retrieve products from S3 |
| 386 | closed | eopf.exceptions.errors.EOStoreProductAlreadyExistsError: Product ... already exists and open mode doesn't allow overwriting |
| 383 | closed | Metadata consistency |
| 382 | closed | Cannot plot EOvariable without coords/dims anymore |
| 380 | closed | Mask and scale is not using the information from the mapping, but the one from the legacy data |
| 379 | closed | S3A_OL_1_EFR not converted correctly |
| 378 | closed | S2B_MSIL2A not converted correctly |
| 377 | closed | Incorrect Fill Value handling in the Zarr Store |
| 371 | closed | Remove eopf.numerical |
| 367 | closed | Remove add_variable and add_group to have only __set_item__ |
| 365 | closed | Description for checking out a target branch is misleading |
| 359 | closed | EOPF remove coordinates group |
| 358 | closed | Re-factor the EOSafeStore |
| 346 | closed | Populate the EOVar short_name and dimensions attrs from already existing fields in the mappings |
| 343 | closed | Increased conversion time to zarr for S3 L1 SLSTR and S3 L2 OLCI for version 1.5.0 |
| 332 | closed | Fix integration tests |
| 325 | closed | unzipping results to be homogeneous between zarr and cog |
| 324 | closed | MappingMissingError when using S3 protocol |
| 321 | closed | Ability to pass a custom JSON mapping when converting SAFE to ZARR |
| 301 | closed | S2 L0 html representation can not be generated |
| 257 | closed | Remove SafeHierarchy from the accessors |
| 190 | closed | Encaspulate fsspec calls |
| 150 | closed | filtering using geo_region ROI is not accurate |



## Milestone 1.5.2 - Release date: 16/02/2024


| id | state | title |
|-----|-----|-----|
| 363 | closed | EOPF + Dask Diagnostics |
| 345 | closed | Rename the mappings as per the eopf:type |
| 335 | closed | EOProduct attributes should be separated into two groups "stac_discovery" and "other_metadata" |
| 333 | closed | add one character inthe EOPF product file name convention |
| 323 | closed | Using custom mapping with the triggering |
| 310 | closed | The triggering opens the output product with url set in the joborder/payload file |
| 283 | closed | Add the possibility to output multiple EOProducts from a processing unit |



## Milestone 1.5.1 - Release date: 11/02/2024


| id | state | title |
|-----|-----|-----|
| 364 | closed | Document and update DaskContext |
| 361 | closed | Problem reading attributes with version 1.4.1 |
| 353 | closed | Full compute with dask arrays using `.concatenate()` as a final operation |
| 351 | closed | Issue when opening a product with `1.5.0` |
| 349 | closed | Put back the normal behaviour of the coordinates group |
| 348 | closed | Change "ancilliary" to "auxiliary" in S03SLSLST_mapping.json |
| 340 | closed | Test fail on rasterio >=1.3.3 and dask 2022.6.1 |
| 339 | closed | Investigate problems with cfgrib version 0.9.10.4 |
| 338 | closed | To investigate tests and remove/update them |
| 330 | closed | problem with add_variable |
| 313 | closed | Working example of a toy Processing Chain using Units and Steps |
| 298 | closed | Conversion of L0 products from SAFE to Zarr fails (v1.3.0) |
| 292 | closed | Plotting an EOVariable do not use the coordinates |
| 287 | closed | Unable to index by label an EOVariable |
| 242 | closed | remove non-standard variable attributes |
| 223 | closed | CPM does not update array attributes fields properly |
| 189 | closed | add dimensions in variable attributes |



## Milestone 1.5.0 - Release date: 09/01/2024


| id | state | title |
|-----|-----|-----|
| 329 | closed | Upgrade to newer versions of xarray |
| 328 | closed | CogStore extension to be changed from "cogs" to "cog" |
| 320 | closed | EOLogging import error (v1.4.0) |
| 319 | closed | MappingMissingError: while converting S2 L2A tile to Zarr format (v1.4.0) |
| 318 | closed | EOConfiguration singleton not accessible (v1.4.0) |
| 315 | closed | Add an exception with an  explicit message when opening a EOproduct (in OPEN mode) with the wrong file type |
| 309 | closed | Check/Warn if multiple mappings defined for same product type |
| 308 | closed | Writing EOProduct create additional group v1.4.0 |
| 307 | closed | Add BP members as reporters in CPM gitlab |
| 306 | closed | Product conversion issue from a legacy SAFE `S2._MSIL1C_.*SAFE`  to Zarr (1.4.0) |
| 302 | closed | SonarQube fails on 1.4.0 due %comments |
| 300 | closed | convert_file from eopf.store.conveniences has issues |
| 297 | closed | Rich Display shows nothing for Zarr opened with EOProduct (cpm version 1.3.0) |
| 296 | closed | Dangerous behaviour when writing breakpoints |
| 295 | closed | Loggers stop working after first instanciation of an EOProduct |
| 293 | closed | Infinite loop observed in a dask.delayed context when initializing an EOProduct |
| 290 | closed | Persist to Zarr and EOProduct created from scratch |
| 288 | closed | Bug in EOProduct display in notebook |
| 276 | closed | masking array fails if valid_min/valid_max not defined |
| 275 | closed | the link provided in the https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/blob/develop/README.rst?ref_type=heads are not working |
| 270 | closed | Setting EOProduct.product_type, using EOProduct.product_type features |
| 260 | closed | GitPython security issue |
| 179 | closed | Improve test coverage on tracing and product |
| 137 | closed | the short_name attribute of an EOProduct obtained via a subset is empty |
| 91 | closed | Test may randomly fail as dask threads are not yet finished |



## Milestone 1.4.0 - Release date: 16/11/2023


| id | state | title |
|-----|-----|-----|
| 284 | closed | Remove Github references for the previous CSC-DPR from the docs/website |
| 272 | closed | More explicit message for mapping errors |
| 271 | closed | More explicit message when trying to open invalid zarr path |
| 269 | closed | Strange behaviour with open eoproduct/close store |
| 261 | closed | deprecated module pkg_resources |
| 251 | closed | Issue on sliceProductFlag for S1 L2 OCN IW and SM |
| 249 | closed | FixedMemMap strange use |
| 248 | closed | Determine a way to saveguard cpm dependencies |
| 245 | closed | add the list of supported product types in the CPM documentation |
| 244 | closed | manage and detail debug mode with intermediate outputs |
| 243 | closed | Data and CI changes |
| 241 | closed | Add coding rule on documentation dev guide |
| 240 | closed | Accessor refactoring to provide dask arrays with chunks |
| 235 | closed | High memory usage for S1 conversion |
| 227 | closed | Refactor the unit testing |
| 183 | closed | S1 OCN two variables to be reshaped |
| 163 | closed | High memory usage for conversions |
| 107 | closed | Metadata after conversion violates STAC standard |



## Milestone 1.3.0 - Release date: 21/09/2023



## Milestone 1.1.0 - Release date: 13/02/2023


