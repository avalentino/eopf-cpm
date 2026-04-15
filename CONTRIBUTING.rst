Install an environment
========================

This part comes in addition of the :ref:`installation` part, please read it before starting here.
One can use any tools to manage the virtual environment (ex: poetry, pipenv, conda, etc ...).

Install eopf as development package
-----------------------------------

After creating the virtual environment, and activate it (ex: ``conda activate`` or ``pipenv shell``),
at the root level of the eopf-cpm project, execute the following installation command::

    $ pip install -e ".[dev]"

the extra ``[dev]`` arguments extract all packages for development

Pre-commit hook
---------------

CPM use `pre-commit`_ to reduce linting and formatting fix at Pull request time, some hooks are defined in .pre-commit-config.yaml
To install `pre-commit`_, after installation and activation of the python environment, execute::

    $ pre-commit install

To use pre-commit out of the git hooks context, execute::

    $ pre-commit run <hook-id>

or::

    $ pre-commit run --all-files


CI/CD
-------
The CI/CD executes a list of tools to ensure that the code is clean. If the CI computation fails, the branch cannot to be merged.

See https://sde.pages.eopf.copernicus.eu/sde/main/user-manual/integration-testing.html


Testing
========

Test are written using `pytest`_ and provided in the ``tests`` folder.
To execute all the tests, be sure to have the needed data or filter them by marks.

CPM use marking to categorise tests, so it is easy to execute unit tests and integration tests.

- to mark unit tests, please mark them with ``@pytest.mark.unit``
- to mark integration tests, please mark them with ``@pytest.mark.integration``
- to mark tests that need an external file, please mark them with ``@pytest.mark.need_files``
- to mark tests that need s3 storage, please mark them with ``@pytest.mark.real_s3``

CPM tests use ``@pytest.fixture``, ``@pytest.mark.parametrize``, `hypothesis`_ decorators to make them configurable.

`pytest`_ uses the ``conftest.py`` file to provide fixtures for all tests without importing them.
CPM also use the plugin ``pytest-lazy-fixture`` to retrieve fixtures inside ``@pytest.mark.parametrize``.

External test data
------------------

CPM test data is managed as ``@pytest.fixture``.

An environment variable ``TEST_DATA_FOLDER`` is used to retrieve them, or in ``/<project-folder>/data`` by default.

Currently, external test data concern legacy products (S1, S2, S3, etc ...).
These data are available in zip archive in the public bucket
s3://dpr-common/cpm-test-data/unit-test-data/ and in s3://dpr-common/cpm-test-data/integration-test-data/.
In order to get the access keys for this public bucket, please open an issue ticket in https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues

The user can setup an output folder, to write data, by setting the ``TEST_OUTPUT_FOLDER`` environment variable.
If it is not set, a temporary folder is used.


unit test data
--------------

Unit test data are kept in a private s3 bucket.

However a public copy is available in this public bucket:
dpr-common (URL : https://dpr-common.s3.sbg.io.cloud.ovh.net/cpm-test-data/unit-test-data/)
Region: sbg

You can then synchronize this s3 folder to a local folder that you should set as TEST_DATA_FOLDER env variables.


.. note::
    In case this copy is not up to date please inform us in a gitlab ticket.


s3 test cases
---------------

Some tests marked as `real_s3` necessitate additional environment variables to be executed.
They use as input the same unit test data folder as other tests but they target the s3 directly.

You also need an output temporary bucket. CPM team has its own dpr-cpm-output but it cannot be public
so you have to provide it yourself.

.. code-block:: bash

    export S3_KEY=*************************
    export S3_REGION=*****************************
    export S3_SECRET=***************************
    export S3_URL=*******************************
    export S3_TEST_DATA_FOLDER=****************/unit_test_data

    export S3_OUTPUT_KEY=*****************************
    export S3_OUTPUT_REGION=*****************************
    export S3_OUTPUT_SECRET=*****************************
    export S3_OUTPUT_URL=*****************************
    export S3_OUTPUT_TEST_DATA_FOLDER=s3://dpr-cpm-output


Also some processors necessitate the AWS version of keys for both input and output:

.. code-block:: bash

    export AWS_S3_ENDPOINT=************
    export AWS_REGION=************
    export AWS_SECRET_ACCESS_KEY=************
    export AWS_ACCESS_KEY_ID=************
    export AWS_ENDPOINT_URL=************




Example
~~~~~~~

* set a TEST_DATA_FOLDER:

    - ``TEST_DATA_FOLDER=local_data/ pytest tests -m unit``
    - ``TEST_DATA_FOLDER=.data/ pytest tests``
    - ``TEST_DATA_FOLDER=/home/user/data/ pytest tests -m integration``

* set a TEST_OUTPUT_FOLDER:

    - ``TEST_OUTPUT_FOLDER=/tmp/output_test pytest tests -m unit``
    - ``TEST_OUTPUT_FOLDER=.output_dir/ pytest tests``
    - ``TEST_OUTPUT_FOLDER=data_out/ pytest tests -m integration``

* set both TEST_OUTPUT_FOLDER and TEST_DATA_FOLDER:

    - ``TEST_OUTPUT_FOLDER=/tmp/output_data TEST_DATA_FOLDER=local_data/ pytest tests -m unit``
    - ``TEST_OUTPUT_FOLDER=output_dir/ TEST_DATA_FOLDER=.data/ pytest tests``
    - ``TEST_OUTPUT_FOLDER=.data_out/ TEST_DATA_FOLDER=/home/user/data/ pytest tests -m integration``

* or using default values (data come from ``data/`` and output folder is a temporary folder ``/tmp/<something>``)

    - ``pytest tests -m unit``
    - ``pytest tests``
    - ``pytest tests -m integration``

Coverage
~~~~~~~~

The coverage is checked using `pytest-cov`_, a pytest plugin for `coverage`_.

Linting and formatting
======================

To ensure that CPM code follows the coding guidelines, CPM use:

* `flake8`_ as linter, to ensure code conventions are respected, with the ``.flake8`` configuration file
* `black`_ as formatter, to ensure PEP8 code compliance, with configuration in the ``pyproject.toml`` (section ``[tool.black]``)
* `isort`_ as ``import`` formatter to reformat the ``import`` order, with configuration in the ``pyproject.toml`` (section ``[tool.isort]``)

Typing
======

Please find a few guidelines for typing:
- If a precise type is not possible for some reason, use keyword ``Any``
- Try to limit the use of keyword ``ignore`` (use it only if it is necessary and if no other type can be used)

To check that your python code is well typed, use `mypy`_, with the configuration provided in the ``.mypy.ini`` file.

Documentation
=============

Documentation files are provided inside the ``docs/source`` folder.
To build the documentation, CPM use `sphinx`_ with many plugins:

* **jupyter-sphinx**: provide command to write jupyter sequence
* **sphinxcontrib-apidoc**: generate API documentation automatically from the source code

For the source code documentation, CPM code follows the `numpydoc`_ style.

Coverage
--------

To check documentation coverage, CPM use `docstr-coverage`_.
It provides a way to specify inherited documentation for classes: ``# docstr-coverage: inherited``


Security Check
==============

Different security checks are made:

* static code analysis: checked with `bandit`_
* dependencies analysis: checked with `safety`_


Method / Function order
=======================

CPM use the following scope order to have a harmonized structure:

* Global attributes
* *__init__* (for classes)
* magic dunders methods (for classes)
* public property/methods/function
* protected property/methods/function
* private property/methods/function
* public staticmethod and classmethod (for classes)
* protected staticmethod and classmethod (for classes)
* private staticmethod and classmethod (for classes)

Each scope follows the alphabetic order.

Git Commit Convention
=====================

For commits, CPM use the `Conventional Commit Specification`_

Type
----

Type must be one from the following list:

* **build**: Changes that affect the build system or external dependencies (example scopes: gulp, broccoli, npm)
* **ci**: Changes to the CI configuration files and scripts (example scopes: Travis, Circle, BrowserStack, SauceLabs)
* **docs**: Documentation changes only
* **feat**: A new feature
* **fix**: An anomaly fix
* **perf**: A code change that improves performance
* **refactor**: A code change that neither fixes an anomaly nor adds a feature
* **style**: Changes that do not affect the meaning of the code (white-space, formatting, missing semi-colons, etc)
* **test**: Changes adding missing tests or correcting existing tests


Creating a changelog file for a new release
===========================================

The first step when preparing a new release is updating the
[change log](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/blob/main/CHANGELOG.md). In order to generate a changelog file from
scratch, one can launch the script "docs/source/_scripts_and_notebooks/generate_changelog_markdown_file.py" which builds a new
markdown file containing information about previous and current releases (the markdown file is generated to the path
eopf_cpm_folder/docs/build/changelog_files/changelog.md folder). To launch this script, one needs to generate a Gitlab token so that
the script can use the Gitlab API to generate the changelog page: follow the instructions of the page
`Generate a personal API token  <https://sde.pages.eopf.copernicus.eu/sde/main/user-manual/gitlab-setup.html>`_ to generate a
Gitlab token.


.. _pre-commit: https://pre-commit.com/
.. _pytest: https://docs.pytest.org/en/7.0.x/
.. _Conventional commits specification: https://www.conventionalcommits.org/en/v1.0.0/
.. _flake8: https://flake8.pycqa.org/en/latest/
.. _mypy: http://www.mypy-lang.org/
.. _bandit: https://bandit.readthedocs.io/en/latest/
.. _safety: https://github.com/pyupio/safety
.. _sphinx: https://www.sphinx-doc.org/en/master/
.. _numpydoc: https://numpydoc.readthedocs.io/en/latest/format.html
.. _coverage: https://coverage.readthedocs.io/en/latest/
.. _docstr-coverage: https://github.com/HunterMcGushion/docstr_coverage
.. _pytest-cov: https://github.com/pytest-dev/pytest-cov
.. _hypothesis: https://hypothesis.readthedocs.io/en/latest/
.. _black: https://pypi.org/project/black/
.. _isort: https://pypi.org/project/isort/
