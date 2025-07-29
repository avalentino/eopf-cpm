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


- fix Sentinel-1 L2 OCN conversion: see MR `854 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/854>`_
- update of Sentinel-3 SLSTR RBT/FRP/LST mappings: see MR `853 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/853>`_
- update of Sentinel-2 L1C/L2A mappings: see MR `849 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/849>`_
- Update product types table in PDFS: see MR `847 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/847>`_
- align Zarr library version with Asgard: see issue `742 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/742>`_
- add changelog in pypi page: `739 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/739>`_
- missing `add_offset` `scale_factor` `fill_value` and `units` for AOT and WVP in S2 L2A products: see issue `736 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/736>`_
- monitor dask cluster health: see issue `734 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/734>`_
- add external path to import in payload external modules: see issue `732 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/732>`_
- add proper testing on the to_datatree and from_datatree feature: see issue `713 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/713>`_
- datetime value of 'null' must be without double quotes: see issue `643 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/643>`_
- Publish to pytest pypi in CI/CD for tags: see issue `676 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/676>`_
- S1 OCN and S2 L1C conversions error: see issue `620 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/620>`_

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
