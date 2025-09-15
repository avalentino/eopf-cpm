.. Copyright 2022 ESA

   Licensed under the Apache License, Version 2.0 (the "License");
   you may not use this file except in compliance with the License.
   You may obtain a copy of the License at

     http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.


Software release note
=====================

Introduction
------------

This section constitutes the Software release note (SRN) for the eopf-cpm, release
`2.6.0 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/2.6.0>`_,


Software release overview
-------------------------

eopf-cpm last release: `2.6.0 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/2.6.0>`_,

If you want to access information on previous releases, please visit the
`release page <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/releases>`_


Status of the software
----------------------

This version focuses on releasing more mature mappings for conversion:
- S01 L1 (GRD/SLC) and L2 products (OCN)
- S02 L1C and L2A products
- S03 majority of products.

For a more detailed status see `supported formats <./eoproduct-user-guide/supported_formats.rst>`_

Note, further corrections are still possible. Nevertheless, we expect them to be minor corrections or evolutions related
to the structure and not to the conversion functionality.

Evolution since previous version
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Content of the release:**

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
- ProductStore get a cancel parameter on the close call to cancel all ongoing operations (mostly dask stuff but can be any async)
- Not a real API change but the exit code on the triggering can vary depending on the exception raised. Still 0 in case of no error
- Processors have to provide their input and output validation schemas. It can be empty json if no rule
- Processors now have an optional mode parameter on the run method
- triggering always uses run_validating but the validation mode is turned to STRUCTURE if triggering__validate is false
- EOProduct.shortnames returns a Mapping, i.e the user can't change the content directly it has to use the setters of shortnames of EOProduct
- EOQCProcessor takes a list of config folder. If it is none it will uses the qualitycontrol__folder only
- EOQCProcessor no longer allows to specify checklist, always uses the type search mecanism except it default config builder is replaced
- default_filename_convention 3 digits CRC is now computed on the attrs dict hash, thus it gives the same value at each consecutive calls with    the same product

Deprecated:

- remove EOProduct and EOGroup add_group methods, they are deprecated
- remove EOSafeStore, EOZarrStore, EONetCDFStore, EOCogStore load_container methods, they are deprecated
- remove EOPRoduct set_type, deprecated
- remove enter and exit on EOProduct as it is not a context manager
- remove update_attrs and replace_attrsfrom eo_abstract
- ProcessingStep :CPM no longer enforce a specific API for function calls for algorithm as it doesn't add anything but constraints. Free choice on xarray/numpy function signature
- Conveniences.get_product_type and set_product_type set as deprecated, one should directly use the EOProduct/EOcontainer methods to avoid circular dependencies
- parameter dask__compute__step is no longer needed as the dask computation flow has been corrected

Please find the technical changes since the previous version in the :ref:`changelog` file.


Known problems or limitations
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Remaining issues:**

- Conversions to EOCog format via EOCogStore should not be used, EOCogStore is under a design review and update
- Conversions to EONetCDF format via EONetCDFStore should not be used, EONetCDFStore is in a refactoring processing
- Conversion of old Sentinel (reprocessed) products can fail; see issue  `620 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/620>`_


**General limitations:**

In its current state, eopf-cpm has a few limitations:

- It doesn't support all kinds of products. You can find the list of supported products in the section
  :ref:`supported_formats`
- EOPF-CPM is successfully executed on Debian based system (Ubuntu,Debian...). We are doing our best to keep Windows compatibility, however issues might arise due to dependencies. Note that an automated solution to test Windows compatibility is underway, see issue `601 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/601>`_

- Due to the use sentinel-toolbox for Sentinel 2 and Sentinel 3 conversions, as temporary solution, streaming of products from s3 storage is not working; to be reinstated once sentinel-toolbox is removed
- EOProduct template generation is still under development; hence, issues might arise.


Advice for use of the software configuration item
-------------------------------------------------

No particular advice for the latest release.


On-going changes
----------------

- One important on-going change is to make more products compatible with eopf-cpm (new mapping files)
- On-going updates on the triggering functionality (modification in progress on the triggering file structure)
