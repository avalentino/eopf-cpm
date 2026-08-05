.. Copyright 2026 CS - SOPRA STERIA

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
`3.0.0rc4 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/3.0.0rc4>`_,


Software release overview
-------------------------

EOPF-CPM latest release: `3.0.0rc4 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/3.0.0rc4>`_,

If you want to access information on previous releases, please visit the
`release page <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/releases>`_


Status of the software
----------------------

This version focuses on aligning mappings of CPM version 3.X.Y with the last version of 2.X.Y (2.8.1).

Nevertheless, some issues still exists, and will be corrected in the next release:
- Sentinel-1 and Sentinel-2 L0 products can not be converted
- Sentinel-1 L1 and L2 mappings are not yet mature, major changes are still to be expected.

For a global overview of mappings' status see `supported formats <./eoproduct-user-guide/supported_formats.rst>`_

Evolution since previous version
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Content of the release:**

Evolutions of 3.0.0rc4:

- sxgeo installation via public address: see MR `1215 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1215>`_
- triggering allows writing to local disk and then pushing to s3: see MR `1212 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1212>`_
- EORunner retrieves the output products after running a processor : see MR `1211 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1211>`_
- Trigerring exposes metrics : see MR `1206 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1206>`_
- Upon receiving SIGINT CPM now clearns everything and kills the running processor: see MR `1205 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1205>`_
- Triggering refactor: see MR `1198 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1198>`_

Product related:

All product mappings were aligned with the last version of CPM 2.X.Y, i.e., 2.8.1. No specific changes were done for this release.

Dask improvements:

No specific dask improvement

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
