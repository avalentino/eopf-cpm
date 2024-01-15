.. _setup:


###########################
How to initiate new project
###########################


After creating your project from the template `ProjectTemplate`,
you have to add `eopf` as a dependency depending of the way you choose to manage them:

- **pyproject.toml**: depend of the tool you you choose to build it (`flit`_, `poetry`_, `setuptools`_, etc ...)
- **setup.cfg**: following the `setuptools configuration using setup.cfg`_
- **requirements.txt**: following `managing packages with pip`_
- **Pipfile**: following `Pipenv usage documentation`_

.. _flit: https://flit.pypa.io/en/latest/
.. _poetry: https://python-poetry.org/
.. _setuptools: https://setuptools.pypa.io/en/latest/
.. _setuptools configuration using setup.cfg: https://setuptools.pypa.io/en/latest/userguide/declarative_config.html
.. _managing packages with pip: https://docs.python.org/3/tutorial/venv.html#managing-packages-with-pip
.. _Pipenv usage documentation: https://pipenv.pypa.io/en/latest/
.. _ProjectTemplate: https://gitlab.eopf.copernicus.eu/sde/project-template
