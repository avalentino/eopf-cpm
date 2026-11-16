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
`3.1.0rc3 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/3.1.0rc3>`_,


Software release overview
-------------------------

EOPF-CPM latest release: `3.1.0rc3 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/3.1.0rc3>`_,

If you want to access information on previous releases, please visit the
`release page <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/releases>`_


Status of the software
----------------------

This version focuses on implementing functionalities for the future minor release 3.1.0. Two features stand out:
- removal of SAFE/Legacy Sentinel-1/2/3 functionalities, which are now under `EOPF-SAFE <https://gitlab.eopf.copernicus.eu/cpm/eopf-safe/>`_
- adding Zip-Zarr capabilities, i.e., automatically zip and upload a Zarr product

Nevertheless, for first time users or users of version 3.X.Y a (re)-visiting the documentation is mandatory.

Some issues still exists, and will be addressed in the future releases:
- Sentinel-1 and Sentinel-2 L0 can be converted, nevertheless some corrections and updates are expected.

For a global overview of mappings' status see `supported formats <./eoproduct-user-guide/supported_formats.rst>`_

Evolution since previous version
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Content of the release:**

Evolutions of 3.1.0rc3:
- Lazy discovery of writers and readers via Python Entrypoints: see issues `1248 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1248>`_ and `1206 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1206>`_
- SAFE/Legacy support was removed and placed under EOPF-SAFE: see issue `1206 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1206>`_
- Zip-Zarr output implementation: see issues `1235 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1235>`_ and `1236 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1236>`_

Corrections:
- Reduce memory usage when uploading staged products: see issue `1251 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1251>`_
- Inconsistent consolidated-metadata handling for zarr_format=3: see issue `1250 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1250>`_
- Mission specific attributes are now present: see issue `1246 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1246>`_


Documentation:
- on how to contribute as an external user: see issue `1185 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1185>`_
- on the compression algorithms used with Zarr: see issue `1142 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1142>`_
- on the triggering payload: see issue `1243 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1243>`_
- on the alignment with other CPM 3.0.0 feature: see issue `1245 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1245>`_

Please find the technical changes since the previous version in the :ref:`changelog` file.


Known problems or limitations
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Remaining issues:**

- Conversions of Sentinel-1 and Sentinel-2 Level-0 products is not yet supported.

**General limitations:**

In its current state, eopf-cpm has a few limitations:

- EOPF-CPM is successfully executed on Debian based system (Ubuntu,Debian...). We are doing our best to keep Windows compatibility, however issues might arise due to dependencies.
- Due to rasterio library limitations direct streaming (from s3 storage) of Sentinel 2 products is not possible. Products are downloaded in temporary folder for Sentinel 2.

Advice for use of the software configuration item
-------------------------------------------------

Internally we use "uv" for configuration and installation, we recommend users to revisit the installation documentation and try using uv.
Also, note that EOPF-CPM 3.X.Y. is more permissive in defining dependencies' versions. Nevertheless, we also provide a pinned versions of dependecies, for which we guarantee software stability.
For more details see: `supported formats <./quickstart/installation.rst>`_.

On-going changes
----------------

- STAC validation for all products
