.. Copyright 2022 CS Group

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
`2.8.0 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/2.8.0>`_,


Software release overview
-------------------------

EOPF-CPM latest release: `2.8.0 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/2.8.0>`_,

If you want to access information on previous releases, please visit the
`release page <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/releases>`_


Status of the software
----------------------

This version focuses on correcting/updating several mappings and improving testing procedures.

A last minute patch was added to correct datetime64 variable dtype conversion, issue might arise.

For a global overview of mappings' status see `supported formats <./eoproduct-user-guide/supported_formats.rst>`_

Evolution since previous version
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Content of the release:**

Evolutions of 2.8.0:

- Add guidance for accessing test data: see MR `956 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/956>`_
- New integration tests added: see MR `620 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/620>`_
- Add proj stac extension: see MR `1140 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1140>`_
- Replace pytest lazy-fixture with lazy-fixtures: see MR `1142 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1142>`_
- Update of product pydantic models: see MR `1164 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1164>`_
- Patch to correct datetime64 variable conversion: see commit `7217d76aa4a9aeadd1f7af8c0f82e4abf62519d4 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1158/diffs?commit_id=7217d76aa4a9aeadd1f7af8c0f82e4abf62519d4>`_
- Multiple corrections to product mappings, as detailed below.

Product related:

- S01 (only Level-1 and Level-2):

    - fix azimuth noise annotation: see MR `1146 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1146>`_
    - SLC add missing burst geometry polygon: see MR `1136 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1136>`_
    - add STAC metadata at product level: see MR `1069 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1069>`_

- S02:

    - L1A, L1B add pydantic models: : see MR `1151 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1151>`_
    - L2A remove masking and scale for SCL: see MR `1144 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1144>`_
- S03:

    - SRAL mappings updates: see MR `1166 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1166>`_ and MR `1133 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1133>`_
    - S03SLSFRP mapping update: see MR `1159 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1159>`_ and commit `1dce64e65010394356d856a33eee1246dd7cb156 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1158/diffs?commit_id=1dce64e65010394356d856a33eee1246dd7cb156>`_
    - SYN mappings updates: see MRs `1141 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1141>`_, `1132 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1132>`_, `1101 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1101>`_
    - S03OLCEFR mapping update: see MR `1137 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1137>`_

Dask improvements:

Default local cluster configuration changed to 2 workers and 2 threads per worker, as it was empirically determined
to better generic configuration for EOPF-CPM activities: see commit `9d91a1c0136e0770a512a4642a7fc1fb6ddb8a78 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1158/diffs?commit_id=9d91a1c0136e0770a512a4642a7fc1fb6ddb8a78>`_


Please find the technical changes since the previous version in the :ref:`changelog` file.


Known problems or limitations
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Remaining issues:**

- Conversions of Sentinel-1 and Sentinel-2 Level-0 products are known to have issues, to be corrected in upcoming releases.
- Conversions of Sentinel-1 products from s3 buckets might fail, to be correct in upcoming releases.
- Conversions to EOCog format via EOCogStore should not be used, EOCogStore is under a design review and update,
- Conversions to EONetCDF format via EONetCDFStore should not be used, EONetCDFStore is in a refactoring processing.


**General limitations:**

In its current state, eopf-cpm has a few limitations:

- It doesn't support all kinds of products. You can find the list of supported products in the section
  :ref:`supported_formats`
- EOPF-CPM is successfully executed on Debian based system (Ubuntu,Debian...). We are doing our best to keep Windows compatibility, however issues might arise due to dependencies.

- Due to rasterio library limitations direct streaming (from s3 storage) of Sentinel 2 products is not possible. Products are downloaded in temporary folder for Sentinel 2.
- Legacy (SAFE) product conversion for Sentinel-1 and Sentinel-2 Level-0 require installing the L0 Processor.

Advice for use of the software configuration item
-------------------------------------------------

No particular advice for the latest release.


On-going changes
----------------

- Make more products compatible with EOPF-CPM (new mapping files)
- Updates on the triggering functionality (modification in progress on the triggering file structure)
