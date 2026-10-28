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
`3.1.0rc2 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/3.1.0rc2>`_,


Software release overview
-------------------------

EOPF-CPM latest release: `3.1.0rc2 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/3.1.0rc2>`_,

If you want to access information on previous releases, please visit the
`release page <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/releases>`_


Status of the software
----------------------

This version continue to fix issues reported from version 3.0.0. The jump to  version 3.0.0 for users already using
versions 3.0.0rcX or 3.0.0 should be smooth, no major changes, mainly corrections.

Nevertheless, for first time users or users of version 3.X.Y a (re)-visiting the documentation is necessary.

Some issues still exists, and will be addressed in the future releases:
- Sentinel-1 and Sentinel-2 L0 can be converted, nevertheless some corrections and updates are expected.

For a global overview of mappings' status see `supported formats <./eoproduct-user-guide/supported_formats.rst>`_

Evolution since previous version
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Content of the release:**

Evolutions of 3.0.0rc1:

- Payload validator tool introduced: see issue `1202 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1202>`_
- Enhance working with GIT: see issues `1176 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1176>`_ and `1175 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1175>`_
- Added  models for S01*NRB products: see `1039 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1039>`_

Corrections:
- Time related: see issues `1199 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1199>`_ and `1192 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1192>`_
- Model related: see issues `1211 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1211>`_ , `1183 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1183>`_ and `1211 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1211>`_
- Dependency related: see issues `1171 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1171>`_ and `1177 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1177>`_
- Documentation related: see issues `1157 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1157>`_ , `1163 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1163>`_ and `1173 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1173>`_
- Product related:

    - Mapping SR_1_LAN_RD doesn't work in case acquisition.nc missing: see issue `1149 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1179>`_
    - Chunking related: see issues `1146 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1146>`_ and `1195 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1195>`_
    - Can not read Sentinel-1 WV SAFE products: see issue `1110 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1110>`_
    - Removed/reduced warning when reading products: see issues `1073 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1073>`_ and `1095 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1095>`_
- Dask related: see issue `1135 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1135>`_


Please find the technical changes since the previous version in the :ref:`changelog` file.


Known problems or limitations
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Remaining issues:**

- Conversions of Sentinel-1 and Sentinel-2 Level-0 products is working but some improvements are expected.

**General limitations:**

In its current state, eopf-cpm has a few limitations:

- EOPF-CPM is successfully executed on Debian based system (Ubuntu,Debian...). We are doing our best to keep Windows compatibility, however issues might arise due to dependencies.
- Due to rasterio library limitations direct streaming (from s3 storage) of Sentinel 2 products is not possible. Products are downloaded in temporary folder for Sentinel 2.
- Legacy (SAFE) product conversion for Sentinel-1 and Sentinel-2 Level-0 require installing the L0 Processor.

Advice for use of the software configuration item
-------------------------------------------------

Internally we use "uv" for configuration and installation, we recommend users to revisit the installation documentation and try using uv.
Also, note that EOPF-CPM 3.X.Y. is more permissive in defining dependencies' versions. Nevertheless, we also provide a pinned versions of dependecies, for which we guarantee software stability.
For more details see: `supported formats <./quickstart/installation.rst>`_.

On-going changes
----------------

- STAC validation for all products
