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
`2.6.2 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/2.6.2>`_,


Software release overview
-------------------------

eopf-cpm last release: `2.6.2 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/2.6.2>`_,

If you want to access information on previous releases, please visit the
`release page <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/releases>`_


Status of the software
----------------------

This version focuses on corrective updates for version 2.6.X

Moreover, new mappings were introduced:

- S03 SRAL L1 and L2 products: S03ALTL1A, S03ALTL1R, S03ALTL2H, S03ALTL2L, S03ALTL2S;
- S03 MWR L1 products: S03MWRL1\_;

For a more detailed status see `supported formats <./eoproduct-user-guide/supported_formats.rst>`_

Evolution since previous version
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Content of the release:**

Evolutions of 2.6.2

- upgrade of Xarray to 2025.9.0
- upgrade to EOPF-asgard 1.3.0
- CLI QualityControl handles EOContainers
- fix missing "short_name" attribute when converting Xarray.DataTree to EOProduct
- update of product-type pydantic models

Product related:
- set meteo variables optional
- S01:

    - correct zero doppler time decoding for S01 L2 OCN products
    - add support for old Level-1 and Level-2 products

- S03:

    - new SRAL L1 and L2 products: S03ALTL1A, S03ALTL1R, S03ALTL2H, S03ALTL2L, S03ALTL2S;
    - new MWR L1 products: S03MWRL1\_;

- STAC related:

    - fix STAC instruments attribute
    - fix STAC processing:software
    - replace of STAC processing:expression with processing:lineage


Dask improvements:

- fix dask_gateway dependency


Please find the technical changes since the previous version in the :ref:`changelog` file.


Known problems or limitations
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Remaining issues:**

- Conversions to EOCog format via EOCogStore should not be used, EOCogStore is under a design review and update
- Conversions to EONetCDF format via EONetCDFStore should not be used, EONetCDFStore is in a refactoring processing
- Conversion of old Sentinel 1 products can fail; see issue  `738 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/738>`_


**General limitations:**

In its current state, eopf-cpm has a few limitations:

- It doesn't support all kinds of products. You can find the list of supported products in the section
  :ref:`supported_formats`
- EOPF-CPM is successfully executed on Debian based system (Ubuntu,Debian...). We are doing our best to keep Windows compatibility, however issues might arise due to dependencies. Note that an automated solution to test Windows compatibility is underway, see issue `601 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/601>`_

- Due to rasterio library limitations direct streaming (from s3 storage) of Sentinel 2 products is not possible. Products are downloaded in temporary folder for Sentinel 2.


Advice for use of the software configuration item
-------------------------------------------------

No particular advice for the latest release.


On-going changes
----------------

- One important on-going change is to make more products compatible with eopf-cpm (new mapping files)
- On-going updates on the triggering functionality (modification in progress on the triggering file structure)
