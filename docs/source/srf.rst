Software Reuse File
===================

This section constitutes the Software Reuse File for the eopf-cpm.

It lists the direct dependencies that materially define CPM runtime
capabilities, data interoperability, service interfaces, validation, and
documentation production.

.. The parameters in the below tables need some special attention.
   Mainly, the names of the libraries are ignored by the spell checker.

.. spelling:word-list::

    applehelp
    async
    asyncio
    beautifulsoup
    cffi
    cfgv
    charset
    clib
    cogeo
    dateutil
    devhelp
    distlib
    docstr
    docutils
    dotenv
    eval
    exceptiongroup
    filelock
    fonttools
    genutils
    grpcio
    htmlhelp
    importlib
    ipython
    jobqueue
    jsmath
    json
    jupyter
    jupyterlab
    kafka
    matplotlib
    mypy
    nodeenv
    oauthlib
    protobuf
    pyasn
    pydata
    pygments
    Pygments
    pytz
    pyzmq
    qthelp
    rfc
    rio
    ruamel
    serializinghtml
    setuptools
    toml
    Unlicense
    uri
    validator
    virtualenv
    websocket

Capability-Defining Runtime Dependencies
========================================

These packages define the main CPM execution model and data model.

.. list-table::
   :widths: 24 12 20 44
   :header-rows: 1

   * - Name
     - Version
     - License
     - URL
   * - dask
     - 2026.3.0
     - BSD-3-Clause
     - https://github.com/dask/dask/
   * - distributed
     - 2026.3.0
     - BSD-3-Clause
     - https://distributed.dask.org
   * - dask-gateway
     - 2026.3.0
     - OSI Approved :: BSD License
     - https://github.com/dask/dask-gateway/
   * - xarray
     - 2026.4.0
     - Apache-2.0
     - https://xarray.dev/
   * - zarr
     - 3.1.6
     - MIT
     - https://github.com/zarr-developers/zarr-python
   * - obstore
     - 0.9.3
     - OSI Approved :: MIT License
     - https://developmentseed.org/obstore
   * - fsspec
     - 2026.3.0
     - BSD-3-Clause
     - https://github.com/fsspec/filesystem_spec
   * - s3fs
     - 2026.3.0
     - BSD
     - http://github.com/fsspec/s3fs/


Earth Observation Format And IO Dependencies
============================================

These packages define the main file-format and geospatial IO support
used by CPM.

.. list-table::
   :widths: 24 12 20 44
   :header-rows: 1

   * - Name
     - Version
     - License
     - URL
   * - netCDF4
     - 1.7.4
     - MIT
     - https://github.com/Unidata/netcdf4-python
   * - h5py
     - 3.16.0
     - BSD-3-Clause
     - https://www.h5py.org/
   * - cfgrib
     - 0.9.15.1
     - Apache License Version 2.0
     - https://github.com/ecmwf/cfgrib
   * - eccodes
     - 2.46.0
     - Apache License Version 2.0
     - https://github.com/ecmwf/eccodes-python
   * - eccodeslib
     - 2.46.2.19
     - -
     - -
   * - rasterio
     - 1.5.0
     - BSD-3-Clause
     - https://github.com/rasterio/rasterio
   * - rioxarray
     - 0.22.0
     - Apache
     - https://corteva.github.io/rioxarray/
   * - rio-cogeo
     - 7.0.2
     - OSI Approved :: BSD License
     - https://github.com/cogeotiff/rio-cogeo


Service And Orchestration Dependencies
======================================

These packages support the CPM service layer, CLI, and messaging
interfaces.

.. list-table::
   :widths: 24 12 20 44
   :header-rows: 1

   * - Name
     - Version
     - License
     - URL
   * - fastapi
     - 0.136.0
     - MIT
     - https://github.com/fastapi/fastapi
   * - starlette
     - 1.0.0
     - BSD-3-Clause
     - https://github.com/Kludex/starlette
   * - uvicorn
     - 0.44.0
     - BSD-3-Clause
     - https://uvicorn.dev/
   * - aiokafka
     - 0.13.0
     - Apache-2.0
     - https://github.com/aio-libs/aiokafka
   * - click
     - 8.3.2
     - BSD-3-Clause
     - https://github.com/pallets/click/


Validation And Configuration Dependencies
=========================================

These packages define the CPM configuration, schema validation, and
structured comparison stack.

.. list-table::
   :widths: 24 12 20 44
   :header-rows: 1

   * - Name
     - Version
     - License
     - URL
   * - pydantic
     - 2.13.2
     - MIT
     - https://github.com/pydantic/pydantic
   * - jsonschema
     - 4.26.0
     - MIT
     - https://github.com/python-jsonschema/jsonschema
   * - xmlschema
     - 4.3.1
     - MIT
     - https://github.com/sissaschool/xmlschema
   * - deepdiff
     - 9.0.0
     - OSI Approved :: MIT License
     - https://zepworks.com/deepdiff/
   * - json5
     - 0.14.0
     - OSI Approved :: Apache Software License
     - https://github.com/dpranke/pyjson5
   * - shapely
     - 2.1.2
     - BSD 3-Clause
     - https://github.com/shapely/shapely
   * - geopandas
     - 1.1.3
     - BSD-3-Clause
     - https://geopandas.org


Documentation Build Dependencies
================================

These packages define the CPM documentation build stack.

.. list-table::
   :widths: 24 12 20 44
   :header-rows: 1

   * - Name
     - Version
     - License
     - URL
   * - Sphinx
     - 9.1.0
     - BSD-2-Clause
     - https://www.sphinx-doc.org/
   * - sphinx-book-theme
     - 1.2.0
     - OSI Approved :: BSD License
     - https://github.com/executablebooks/sphinx-book-theme
   * - jupyter-sphinx
     - 0.5.3
     - -
     - https://jupyter.org
   * - myst-nb
     - 1.4.0
     - BSD-3-Clause
     - https://github.com/executablebooks/myst-nb
   * - nbsphinx
     - 0.9.8
     - MIT
     - https://github.com/spatialaudio/nbsphinx/
   * - sphinxcontrib-mermaid
     - 2.0.1
     - BSD
     - https://github.com/mgaitan/sphinxcontrib-mermaid
   * - sphinxcontrib-apidoc
     - 0.6.0
     - BSD License
     - https://github.com/sphinx-contrib/apidoc
   * - sphinxcontrib-plantuml
     - 0.31
     - BSD
     - https://github.com/sphinx-contrib/plantuml/


Testing Dependencies
====================

These packages define the CPM automated testing stack.

.. list-table::
   :widths: 24 12 20 44
   :header-rows: 1

   * - Name
     - Version
     - License
     - URL
   * - pytest
     - 9.0.3
     - MIT
     - https://docs.pytest.org/en/latest/
   * - pytest-cov
     - 7.1.0
     - MIT
     - https://pytest-cov.readthedocs.io/
   * - pytest-asyncio
     - 1.3.0
     - Apache-2.0
     - https://github.com/pytest-dev/pytest-asyncio
   * - hypothesis
     - 6.152.1
     - MPL-2.0
     - https://hypothesis.works
   * - pytest-error-for-skips
     - 2.0.2
     - MIT
     - https://github.com/jankatins/pytest-error-for-skips
   * - kerchunk
     - 0.2.10
     - MIT
     - https://fsspec.github.io/kerchunk


Typing And Static Analysis Dependencies
=======================================

These packages define the CPM typing and static analysis stack.

.. list-table::
   :widths: 24 12 20 44
   :header-rows: 1

   * - Name
     - Version
     - License
     - URL
   * - mypy
     - 1.20.1
     - MIT
     - https://www.mypy-lang.org/
   * - types-jsonschema
     - 4.26.0.20260408
     - Apache-2.0
     - https://github.com/python/typeshed
   * - types-python-dateutil
     - 2.9.0.20260408
     - Apache-2.0
     - https://github.com/python/typeshed
   * - types-psutil
     - 7.2.2.20260408
     - Apache-2.0
     - https://github.com/python/typeshed
   * - types-pytz
     - 2026.1.1.20260408
     - Apache-2.0
     - https://github.com/python/typeshed
   * - types-setuptools
     - 82.0.0.20260408
     - Apache-2.0
     - https://github.com/python/typeshed
   * - types-toml
     - 0.10.8.20260408
     - Apache-2.0
     - https://github.com/python/typeshed
   * - types-PyYAML
     - 6.0.12.20260408
     - Apache-2.0
     - https://github.com/python/typeshed
   * - types-requests
     - 2.33.0.20260408
     - Apache-2.0
     - https://github.com/python/typeshed
   * - lxml-stubs
     - 0.5.1
     - OSI Approved :: Apache Software License
     - https://github.com/lxml/lxml-stubs


Code Quality And Security Dependencies
======================================

These packages define the CPM linting, complexity, security, and
documentation quality checks.

.. list-table::
   :widths: 24 12 20 44
   :header-rows: 1

   * - Name
     - Version
     - License
     - URL
   * - pylint
     - 4.0.5
     - GPL-2.0-or-later
     - https://github.com/pylint-dev/pylint
   * - ruff
     - 0.15.11
     - MIT
     - https://docs.astral.sh/ruff
   * - bandit
     - 1.9.4
     - Apache-2.0
     - https://bandit.readthedocs.io/
   * - pip_audit
     - 2.10.0
     - OSI Approved :: Apache Software License
     - https://pypi.org/project/pip-audit/
   * - xenon
     - 0.9.3
     - MIT
     - https://xenon.readthedocs.org/
   * - docstr-coverage
     - 2.3.2
     - MIT
     - https://github.com/HunterMcGushion/docstr_coverage
   * - rstcheck
     - 6.2.5
     - MIT
     - https://github.com/rstcheck/rstcheck
   * - rstcheck-core
     - 1.2.2
     - MIT
     - https://github.com/rstcheck/rstcheck-core
   * - pre_commit
     - 4.5.1
     - MIT
     - https://github.com/pre-commit/pre-commit
