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


Design justification file
=========================

The Design justification file (DJF) includes analysis and trade-offs performed during the design
and implementation of the eopf-cpm.

Usage of :code:`pip`
--------------------

`pip <https://docs.python.org/3/installing/index.html>`_ has been chosen for the eopf-cpm
as it is the default Python package manager.

It is also compatible with most other Python ecosystems.

Pinned dependency versions
--------------------------

:code:`pip` can be used to create `repeatable installs  <https://pip.pypa.io/en/stable/topics/repeatable-installs/#repeatable-installs>`_.
This approach have been chosen for the eopf-cpm to assure a common set of dependencies for the
EO data processors developed in the scope of the Data Processors Re-engineering project.

A REDIGER
----------------

- Section Dask: avantage: est directement intégré dans Python,
  sans Dask: a nous de couper la donnée, l'envoyer....

- Pourquoi utilisation de kerchunk pour ouvrir Netcdf en mode zarr (au lieu de xarray)
ticket:
https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/252




--------- Meeting Alexandru

- Advantages of using eopf-cpms

- Define general ideas of the design

- Exemple zarr accessor
zarr.py accessor:
  if dask_array.name.startswith("concatenate") or dask_array.name.startswith("reshape"): (line 264)

- Wait text from Alexandru


---- TODO weekly

- High level choice
- Keep it pragmatic
- explain for example why use Dask for parallelization ?
- explain pinned vs opened dependencies ?
