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



------ TODO

- Ajouter aussi les infos sur les anciennes releases

-----


Software release note
=====================

Introduction
------------

This section constitutes the Software release note (SRN) for the EOPF CPM, release
`1.5.0 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/1.5.0>`_,


Software release overview
-------------------------

EOPF-CPM last release: `1.5.0 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/1.5.0>`_,

If you want to access information on previous releases, please visit the
`release page <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/releases>`_


Status of the software
----------------------

Evolution since previous version
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Content of the release:**

- Upgrade to Python 3.11, i.e. Python 3.11.7
- Upgrade of dependecies to recent versions
- Masking and scaling mechanism has been re-written, now under EOVariable
- Documentation corections/updates
- Added warning for defining multiple mappings for the same product type
- S2 MSIL1C, S2 MSIL2A, S3 L0, S3 OL 1, S3 SL 1, S3 SL 2, S3 OL 2 and S3 SY 2 mappings were updated:

- Corrected long_name
- Fill_Value corrections
- Add dtype attributes
- Add short_name attributes
- Add dimensions attributes
- Target_path corrections

- Reduced complexity for L0 writers
- Refactoring of EOConfiguration


Please find the technical changes since the previous version in the :ref:`changelog` file.


Known problems or limitations
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Remaining issues:**

- Conversions to EOCog format via EOCogStore need corrections (issue `341 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/341>`_)
- S3 L2 OL conversion to zarr takes a long time ~2400s (issue `343 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/343>`_)
- S3 L1 SL conversion to zarr takes a long time ~2500s (issue `343 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/343>`_)


**General limitations:**

In its current state, eopf-cpm has a few limitations:

- It doesn't support all kinds of products. You can find the list of suppported products in the section
  :ref:`supported_formats`
- EOPF-CPM is successfully executed on Debian based system (Ubuntu,Debian...). Other OS might not be compatible.
  We tested on Windows and the pip repository doesn't offer all the required dependencies, some manual install
  of the modules might be needed.


Advice for use of the software configuration item
-------------------------------------------------

No particular advices for the latest release.


On-going changes
----------------

- One important on-going change is to make more products compatible with eopf-cpm (new mapping files)
- On-going updates on the triggering functionnality (modification in progress on the triggering file structure)
- Refactor processing units to generate multiple output products
- Standardize file management functionalities (such as opening or indexing a product) for all types of products
