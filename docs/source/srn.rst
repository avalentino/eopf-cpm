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
`2.5.8 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/2.5.8>`_,


Software release overview
-------------------------

eopf-cpm last release: `2.5.8 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/2.5.8>`_,

If you want to access information on previous releases, please visit the
`release page <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/releases>`_


Status of the software
----------------------

Current release should be treated as a beta release, since futher corrections on the mappings are in progress; to be released in 2.5.9 and 2.6.0.

Evolution since previous version
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Content of the release:**

- update of Sentinel-1 mappings, including STAC, for all Level-1 and Level-2 products: see MR `844 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/844>`_
- update of Sentinel-2 conversion code, including STAC, for all Level-1 and Level-2 products: see MR `844 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/844>`_
- update of Sentinel-3 mappings, including STAC, for all OLCI Level-1 and Level-2 products: see MR `844 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/844>`_
- define mandatory STAC metadata: see issue `724 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/724>`_
- triggering : handle exit codes + error handling strategy: see issue `721 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/721>`_
- add license header in all files: see issue `720 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/720>`_
- provide retro-compatibility for products created with version 2.5.1: see issue `717 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/717>`_
- error of missing RFI annotation data in S-1 IW GRDH scene: see issue `709 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/709>`_
- move back merging tools to CPM: `702 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/702>`_
- correct misconceptions regarding Cloud Optimized GeoTIFF (COG): see issue `700 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/700>`_
- insert verifications with official STAC schemas in EOQC: see issue `688 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/688>`_
- investigate why flit doesn't find the version from git: see issue `674 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/674>`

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
