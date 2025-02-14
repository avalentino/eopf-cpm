Install your environment
========================

This part come in addition of the :ref:`installation` part, please read it before starting here.
You can use any tools you want to manage your virtual environment (ex: poetry, pipenv, conda, etc ...).

Install eopf as development package
-----------------------------------

After creating your virtual environment, and activate it (ex: ``conda activate`` or ``pipenv shell``),
at the root level of the eopf-cpm project, run the following installation command::

    $ pip install -e ".[dev]"

the extra ``[dev]`` arguments extract all packages for development

Pre-commit hook
---------------

We use `pre-commit`_ to reduce linting and formatting fix at Pull request time, some hooks are define in .pre-commit-config.yaml
To install `pre-commit`_, after you have install and activate your python environment, run::

    $ pre-commit install

to use pre-commit out of the git hooks context, run::

    $ pre-commit run <hook-id>

or::

    $ pre-commit run --all-files


 CI/CD
-------
The CI/CD will execute a list of tools to ensure that the code is clean. If the CI computation fails the branch won't be able to be merged.

See https://sde.pages.eopf.copernicus.eu/sde/main/user-manual/integration-testing.html


Testing
========

Test are written using `pytest`_ and provided in the ``tests`` folder.
To run all the tests, be sure to have the needed data or filter them by marks (described below).

Also, we use marking to categorise tests, thus we are able to run unit tests and integration tests.

- to mark unit tests, please mark them with ``@pytest.mark.unit``
- to mark integration tests, please mark them with ``@pytest.mark.integration``
- to mark tests that need an external file, please mark them with ``@pytest.mark.need_files``
- to mark tests that need s3 storage, please mark them with ``@pytest.mark.real_s3``

Our tests use ``@pytest.fixture``, ``@pytest.mark.parametrize``, `hypothesis`_ decorators to make them configurable.

`pytest`_ uses the ``conftest.py`` file to provide fixtures for all tests without importing them.
We also use the plugin ``pytest-lazy-fixture`` to retrieve fixtures inside ``@pytest.mark.parametrize``.

External test data
------------------

Our test data is managed as ``@pytest.fixture``.

An environment variable ``TEST_DATA_FOLDER`` is used to retrieve them, or in ``/<project-folder>/data`` by default.

Currently, external test data concerns:
- legacy product (S3, S2, S1, etc ...)

You can setup an output folder to write data to by setting the ``TEST_OUTPUT_FOLDER`` environment variable.
If it is not set, a temporary folder is used.

Example
~~~~~~~

* set a TEST_DATA_FOLDER:

    - ``TEST_DATA_FOLDER=local_data/ pytest tests -m unit``
    - ``TEST_DATA_FOLDER=.data/ pytest tests``
    - ``TEST_DATA_FOLDER=/home/user/data/ pytest tests -m integration``

* set a TEST_OUTPUT_FOLDER:

    - ``TEST_OUTPUT_FOLDER=/tmp/ouput_test pytest tests -m unit``
    - ``TEST_OUTPUT_FOLDER=.output_dir/ pytest tests``
    - ``TEST_OUTPUT_FOLDER=data_out/ pytest tests -m integration``

* set both TEST_OUTPUT_FOLDER and TEST_DATA_FOLDER:

    - ``TEST_OUTPUT_FOLDER=/tmp/output_data TEST_DATA_FOLDER=local_data/ pytest tests -m unit``
    - ``TEST_OUTPUT_FOLDER=output_dir/ TEST_DATA_FOLDER=.data/ pytest tests``
    - ``TEST_OUTPUT_FOLDER=.data_out/ TEST_DATA_FOLDER=/home/user/data/ pytest tests -m integration``

* or using default values (data comes from ``data/`` and output folder is a temporary folder ``/tmp/<something>``)

    - ``pytest tests -m unit``
    - ``pytest tests``
    - ``pytest tests -m integration``

Coverage
~~~~~~~~

The coverage is checked using `pytest-cov`_, a pytest plugin for `coverage`_.

Linting and formatting
======================

To ensure that our code follows the coding guide lines, we use:

* `flake8`_ as linter, to ensure code conventions are respected, with the ``.flake8`` configuration file
* `black`_ as formatter, to ensure PEP8 code compliance, with configuration in the ``pyproject.toml`` (section ``[tool.black]``)
* `isort`_ as ``import`` formatter to reformat the ``import`` order, with configuration in the ``pyproject.toml`` (section ``[tool.isort]``)

Typing
======

Please find a few guidelines for typing:
- If you can't use a precise type for some reason, use keyword ``Any``
- Try to limit the use of keyword ``ignore`` (use it only if it is necessary and if no other types can be used)

To check that your python code is well typed, use `mypy`_, with the configuration provided in the ``.mypy.ini`` file.

Documentation
=============

Documentation files are provided inside the ``docs/source`` folder.
To build the documentation, we use `sphinx`_ with many plugins:

* **jupyter-sphinx**: provide command to write jupyter sequence
* **sphinxcontrib-apidoc**: generate API documentation automatically from the source code.

For the source code documentation, our code follows the `numpydoc`_ style.

Coverage
--------

To check documentation coverage, we use `docstr-coverage`_.
It provides a way to specify inherited documentation for classes: ``# docstr-coverage: inherited``


Security Check
==============

Different security checks are made:

* static code analysis: checked with `bandit`_
* dependencies analysis: checked with `safety`_


Method / Function order
=======================

We follow the following scope order to have a harmonized structure:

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

For commits, we use the `Conventional commits specification`_

Type
----

Must be one of the following:

* **build**: Changes that affect the build system or external dependencies (example scopes: gulp, broccoli, npm)
* **ci**: Changes to our CI configuration files and scripts (example scopes: Travis, Circle, BrowserStack, SauceLabs)
* **docs**: Documentation only changes
* **feat**: A new feature
* **fix**: A bug fix
* **perf**: A code change that improves performance
* **refactor**: A code change that neither fixes a bug nor adds a feature
* **style**: Changes that do not affect the meaning of the code (white-space, formatting, missing semi-colons, etc)
* **test**: Adding missing tests or correcting existing tests


Creating a changelog file for a new release
===========================================

The first step when preparing a new release is updating the
[change log](https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/blob/main/CHANGELOG.md). If you want to generate a changelog file from
scratch, you can launch the script "docs/source/_scripts_and_notebooks/generate_changelog_markdown_file.py" which will build a new
markdown file containing information about previous and current releases (the markdown file is generated to the path
eopf_cpm_folder/docs/build/changelog_files/changelog.md folder). To launch this script, you will need to generate a Gitlab token so that
the script can use the Gitlab API to generate the changelog page: follow the instructions of the page
`Generate your personal API token  <https://sde.pages.eopf.copernicus.eu/sde/main/user-manual/gitlab-setup.html>`_ to generate your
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
