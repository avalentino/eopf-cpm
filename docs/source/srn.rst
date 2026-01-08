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
`2.6.4 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/2.6.4>`_,


Software release overview
-------------------------

eopf-cpm last release: `2.6.4 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/2.6.4>`_,

If you want to access information on previous releases, please visit the
`release page <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/releases>`_


Status of the software
----------------------

This version focuses on corrective updates for version 2.6.X

Moreover, new mappings were introduced:

- S01 L0 mappings
- S02 L0 mappings

For a more detailed status see `supported formats <./eoproduct-user-guide/supported_formats.rst>`_

Evolution since previous version
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Content of the release:**

Evolutions of 2.6.4

- Sentinel 1 and Sentinel L0 mappings have been updated/created
- PDF generation of documentation
- Zarr store now handles relative paths
- Triggering payload parser was refactored
- EOContainers can be walked/browsed
- EOProcessing unit validation refactoring

Product related:
- multiple minor corrections for the majority of products
- S01:
    - add support for old Level-0 products
    - Level-1 product corrections
- S02:
    - add support for old Level-0 products
    - L1C product corrections
    - L2A product corrections
- S03:
    - fix error on EOSafeStore
    - fix incorrect fill_value attribute
    - fix Altimetry mappings anomalies
    - fix slant_range_time coordinates
    - update of SLSTR mappings

Dask improvements:

- ...


Please find the technical changes since the previous version in the :ref:`changelog` file.


Known problems or limitations
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Remaining issues:**

- Conversions to EOCog format via EOCogStore should not be used, EOCogStore is under a design review and update
- Conversions to EONetCDF format via EONetCDFStore should not be used, EONetCDFStore is in a refactoring processing


**General limitations:**

In its current state, eopf-cpm has a few limitations:

- It doesn't support all kinds of products. You can find the list of supported products in the section
  :ref:`supported_formats`
- EOPF-CPM is successfully executed on Debian based system (Ubuntu,Debian...). We are doing our best to keep Windows compatibility, however issues might arise due to dependencies. Note that an automated solution to test Windows compatibility is underway, see issue `601 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/601>`_

- Due to rasterio library limitations direct streaming (from s3 storage) of Sentinel 2 products is not possible. Products are downloaded in temporary folder for Sentinel 2.
- Legacy (SAFE) product conversion for Sentine-1 and Sentinel-2 Level-0 require intalling the L0 Processor.

Advice for use of the software configuration item
-------------------------------------------------

No particular advice for the latest release.


On-going changes
----------------

- One important on-going change is to make more products compatible with eopf-cpm (new mapping files)
- On-going updates on the triggering functionality (modification in progress on the triggering file structure)
