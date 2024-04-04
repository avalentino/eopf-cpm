
EOPF-CPM changelog file
=======================


All notable changes to the EOPF-CPM are documented in this file.


# Future/unreleased milestones

## Milestone 2.0.0 - Due date: 2024-04-01


| id | state | title |
|-----|-----|-----|
| 397 | opened | EOVariable drop some attributes |
| 396 | opened | coordinates management with DataArray and DataSet |
| 390 | opened | Unable to retrieve products from S3 |
| 388 | opened | Homogeneize accessor chunk parameters |
| 387 | opened | Bad exception raised when missing coordinates group in mapping |
| 380 | opened | Mask and scale is not using the information from the mapping, but the one from the legacy data |
| 377 | opened | Incorrect Fill Value handling in the Zarr Store |
| 372 | opened | Add EOPF container structure to wrap EOProducts |
| 362 | opened | Managing cpm compatibility with Windows |
| 360 | opened | Investigate compatibility with zarr version3.0 |
| 359 | opened | EOPF remove coordinates group |
| 358 | opened | Re-factor the EOSafeStore |
| 346 | opened | Populate the EOVar short_name and dimensions attrs from already existing fields in the mappings |
| 332 | opened | Fix integration tests |
| 325 | opened | unzipping results to be homogeneous between zarr and cog |
| 324 | opened | MappingMissingError when using S3 protocol |
| 321 | opened | Ability to pass a custom JSON mapping when converting SAFE to ZARR |
| 301 | opened | S2 L0 html representation can not be generated |
| 299 | opened | S3 L0 ALT is failling integration tests due to history |
| 198 | opened | size of created zarr is different from convert and from write |
| 402 | closed | Unable to trigger the whole of a processing unit when it imports a processing step with a non-importable module |
| 392 | closed | Unable to read Zarr EOProduct on S3: `botocore.exceptions.NoCredentialsError: Unable to locate credentials` |
| 386 | closed | eopf.exceptions.errors.EOStoreProductAlreadyExistsError: Product ... already exists and open mode doesn't allow overwriting |
| 371 | closed | Remove eopf.numerical |
| 367 | closed | Remove add_variable and add_group to have only __set_item__ |
| 365 | closed | Description for checking out a target branch is misleading |
| 343 | closed | Increased conversion time to zarr for S3 L1 SLSTR and S3 L2 OLCI for version 1.5.0 |



## Milestone 1.5.3 - Due date: Unknown


| id | state | title |
|-----|-----|-----|
| 405 | opened | On main branch the zarr conversion produces zarrs with no data into variables |



# Past releases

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
| 289 | closed | Improve string representation of EOProduct, EOGroup, EOVariable |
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
