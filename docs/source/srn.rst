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
`2.5.4 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/2.5.4>`_,


Software release overview
-------------------------

eopf-cpm last release: `2.5.4 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/2.5.4>`_,

If you want to access information on previous releases, please visit the
`release page <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/releases>`_


Status of the software
----------------------

Evolution since previous version
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Content of the release:**

- add additional QC checks: see MR `779 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/779>`_
- fix coordinates association with variables, see issue `653 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/653>`_
- fix dtype conversion with mapping: see issue `652 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/652>`_
- fix support old Sentinel products: see issue `651 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/651>`_
- fix update PyPi packaging infos: see issue `649 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/649>`_
- fix Zarr writing for datetime data: see issue `637 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/637>`_
- update docs on EOProduct Update/Append mode: see issue `647 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/647>`_
- update docs on triggering parameters: see issue `640 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/640>`_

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
