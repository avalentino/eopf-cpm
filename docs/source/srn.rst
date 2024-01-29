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


----- TODO -----
For Python:

Regarding Python version; wait at least a year -> because: expect Python vrersion to be mature,
depend on some libraries and release schedule -> all parts of the library

Other libraries:
- versions no later than one year

----- CHANGELOG
- more detailed

SPR = issue

----

Take infomation on link:

https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/releases

with all versions and move it to the doc
-> add links to the issues
-> search

- CHANGELOG
- Meeting -> dev should update the changelog and then someone should write the release not

---------

Future releases:

Currenly, we are working on release 1.5.x

In longer term future, we plan to go on 2.0.0, we change the way coordinates are stroed in EOProducts:
- Coordinates groups: will be accepted that coordinates of the variables are directly in the variable -> for the moment
we except big changes on coordinates (mid-term coopkle of months).
- Add more Sentinel-3 mappings/support more s3 products

------ Limitations

We don't support all sentinel products: just the following -> link
- Link to supported products
- OS: official Debian 11 and Python 3.11: all distributions: debian based os + python 3.11 with the latest release
- Officially worked: 3.11.x

- Windows: some issues with some parts

-> 3.11.7 -> Dockerfile cpm -> see used image


Introduction
------------

This section constitutes the Software release note (SRN) for the EOPF CPM, release
`1.3.0 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/1.3.0>`_.

Software release overview
-------------------------

This Software release note contains release information for the EOPF CPM, providing:

- version of the release: `1.3.0 <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags/1.3.0>`_,
- an overview of the contents of the release,
- status of SPRs, SCRs and SW&D related to the release, and
- advice for use of the release.

Status of the software
----------------------

Evolution since previous version
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. note::

    This section shall

    1. summarise the main information on the software configuration item, and
    2. describe the changes implemented since previous version.

    This section can link to the corresponding section in the CHANGELOG if such a file is used.


Known problems or limitations
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. note::

    The SRelD shall list all the unsolved SPR and approved SW&D related to the version of the software configuration item.

    This section shall provide links to the corresponding issues on the EOPF.


Advice for use of the software configuration item
-------------------------------------------------

.. note::

    This section shall provide advice for the use of this version of the
    software in case of any restrictions and problems.

    For example: Potential problems, and compatibility with other components.


On-going changes
----------------

.. note::

    This section shall provide information on planned evolution of the software.

    Links shall be provided to the corresponding issues on the EOPF.



------------------TODO----------------

Ajouter le contenu du lien suivant:
https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/releases