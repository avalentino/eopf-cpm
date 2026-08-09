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
`3.0.0 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/3.0.0>`_,


Software release overview
-------------------------

EOPF-CPM latest release: `3.0.0 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/3.0.0>`_,

If you want to access information on previous releases, please visit the
`release page <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/releases>`_


Status of the software
----------------------

This version is the starting point of a new CPM architecture oriented around Xarray functionalities and Zarr 3 specs.
The jump to  version 3.0.0 for users already using versions 3.0.0rcX should be smooth, no major changes, mainly corrections.
Nevertheless, for first time users or users of version 2.X.Y a (re)-visiting the documentation is necessary.

Some issues still exists, and will be addressed in the future releases:
- Sentinel-1 and Sentinel-2 L0 can be converted, nevertheless some corrections and updates are expected.

For a global overview of mappings' status see `supported formats <./eoproduct-user-guide/supported_formats.rst>`_

Evolution since previous version
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Content of the release:**

Evolutions of 3.0.0:

- Fast Zarr Store serializes nested group attributes as JSON strings instead of structured objects: see MR `1250 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1250>`_
- fixed conversion of input from S3 bucket : see issue `1105 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1105>`_
- treated warnings, mainly appearing during conversion: see issue `823 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/823>`_


Product related:

- add support for Sentinel-1 and Sentinel-2 L0 products, previously only support on version 2.X.Y of EOPF-CPM.
- Sentinel-1 L1 mappings were missing "units" attribute for M8[ns] variables: : see MR `1241 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1241>`_
- add support for Sentinel-1 L2 products IPF4.0: see MR `1241 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/1241>`_
- fixed invalid conversion of some NRT FRP products: see issue `924 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/924>`_
- fixed conversion issues for some S03 altimetry products: see issue `1129 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/1129>`_
- pydantic product models were updated and validated.

Dask related:

- in previous Dask versions (used in EOPF versions before 3.0.0), task names followed a permissive naming contract: identical names could be assigned to different tasks, and name tokenisation was handled internally. With the new Dask version, this behaviour is no longer supported, which led to incorrect results when ambiguous task names were generated.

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

- Updates on the triggering functionality (modification in progress on the triggering file structure)
