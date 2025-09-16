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
`2.6.1 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/2.6.1>`_,


Software release overview
-------------------------

eopf-cpm last release: `2.6.1 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/2.6.1>`_,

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

Evolutions of 2.6.1

Product related:

- S01:
    - merge GRDM and GRDH product types under one generic GRD product
    - multiple other corrections for Level-1 and Level-2 products
- S02
    - fix eo:cloud_covert and eo:snow_cover retrieval
- S03
    - rename product type S03SRCRL0 to S03SRAL0C
    - rename product type S03SYNVG1 to S03SYNV01
- make EOProduct CRC in hexadecimal
- reduce conversion time
- allow direct streaming of S01 and S03 from s3 storage
- EOProduct processing history revamped

Dask iprovements:

- better management of Dask worker memory on local cluster
- gateway small improvements
- on using Dask config with convert function

Increased overall maintainability due to:

- code refactoring
- pylint integration
- incresed tests' code coverage
- additional checks on SonarQube

Ddocs updated on:

- kafka user info
- correct supported product type table
- processing history

Other:

- add Polygon EOProduct STAC check
- ensure EOPF-ASGARD compatibility via CI job
- implement additional QC checks
- remember execution parameters for a Processing Unit
- fix python logger

Breaking changes:

- id in EOQC checklist and inspection becomes identifier as id in Python has a special meaning
- some function parameters are now named only to improve readability
- remove non-working COGStore and NetCDFStore
- AnyPath.get now returns a new AnyPath
- processing_history is now a separate part of the top metadata and the specifications are documented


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
