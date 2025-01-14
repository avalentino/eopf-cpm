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
`2.5.2 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/2.5.2>`_,


Software release overview
-------------------------

eopf-cpm last release: `2.5.2 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/2.5.2>`_,

If you want to access information on previous releases, please visit the
`release page <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/releases>`_


Status of the software
----------------------

Evolution since previous version
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Content of the release:**

- refactoring of quality control ; see MR `692 https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/692`_
- refactoring of EOZarrStore.load() to address container loading problems; see issues `604 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/604>`_, `612 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/612>`_ and `623 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/623>`_
- stac_discovery corrections; see issue `624 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/624>`_
- conversions within pytest are now working; see issue `621 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/621>`_
- added missing dependencies, i.e. bs4 and IPython; see issue `618 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/618>`_
- added EOPF-CPM version in the pyproject.toml; see issue `616 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/616>`_
- add a temporary fix to support DataTree.to_zarr(), when the DataTree is obtained from an EOProduct; see issue `608 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/608>`_
- add support for automatic decoding of datetime EOVariables for the EOZarrStore; see issue `611 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/611>`_
- upgrade dependencies to avoid security issues, i.e. python-multipart and aiohttp; see MR `769 https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/merge_requests/769`_
- removed deprecated add_group() functionality, replaced by EOObject[path] = EOGroup(...)
- removed deprecated load_container() functionality, as it is encapsulated into load()

Please find the technical changes since the previous version in the :ref:`changelog` file.


Known problems or limitations
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Remaining issues:**

- Products of different kids are not allowed to be store in the same container as per design, this is likely to change in the future; see issue `626 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/626>`_
- Upgrade to xarray 2024.11 is blocked due to some issues with EOPF Dask Cluster; see issue `622 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/622>`_
- Conversions to EOCog format via EOCogStore should not be used, EOCogStore is under a design review and update
- Conversions to EONetCDF format via EONetCDFStore should not be used, EONetCDFStore is in a refactoring processing
- Conversion of old Sentinel (reprocessed) products can fail; see issue  `620 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/620>`_


**General limitations:**

In its current state, eopf-cpm has a few limitations:

- It doesn't support all kinds of products. You can find the list of supported products in the section
  :ref:`supported_formats`
- EOPF-CPM is successfully executed on Debian based system (Ubuntu,Debian...). We are doing our best to keep Windows comaptibiliy, however issues might arise due to dependencies. Note that an automated solution to test Windows compatibility is underway, see issue `601 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/601>`_

- due to the use sentinel-toolbox for Sentinel 2 and Sentinel 3 conversions, as temporary solution, streaming of products from s3 storage is not working; to be reinstated once sentinel-toolbox is removed


Advice for use of the software configuration item
-------------------------------------------------

No particular advice for the latest release.


On-going changes
----------------

- One important on-going change is to make more products compatible with eopf-cpm (new mapping files)
- On-going updates on the triggering functionality (modification in progress on the triggering file structure)
