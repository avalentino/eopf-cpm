.. _setup:


###########################
How to initiate new project
###########################

As a developer, if you want to implement your own processor, the first step is to build a clean Python project.

If you want to officially publish your processor on the
`Gitlab eopf platform <https://gitlab.eopf.copernicus.eu/>`_, you will need to respect the following
`Processor project template <https://gitlab.eopf.copernicus.eu/cpm/processor-template/>`_ (you can fork this project to
start the implementation of your processor).

You can also consult the `Project template documentation <https://sde.pages.eopf.copernicus.eu/sde/main/user-manual/project-template.html>`_
to have more information on how to create a clean project template.

Once your project is created, you have to add `eopf` as a dependency depending on the way you choose to manage them:

- **pyproject.toml**: depend on the tool you choose to build it (`flit`_, `poetry`_, `setuptools`_, etc ...)
- **setup.cfg**: following the `setuptools configuration using setup.cfg`_
- **requirements.txt**: following `managing packages with pip`_
- **Pipfile**: following `Pipenv usage documentation`_
- **uv.lock** : for UV managed projects

Optional Dask dependency
------------------------

The base ``eopf`` dependency does not install Dask, Distributed or dask-image. This allows projects that do not use
parallel execution to import and use CPM without pulling the Dask stack.

If your processor requires Dask arrays, a Dask scheduler, Distributed clients or dask-image algorithms, declare that
requirement in your own project. For example, depend on ``eopf[parallel]`` or declare explicit dependencies on
``dask``, ``distributed`` and ``dask-image`` as appropriate.

Processor code should fail early with a clear message when a Dask-only feature is used without the required optional
dependency. Generic modules and configuration parsing code should not import Dask at module import time unless the
module itself is explicitly Dask-only.

.. _flit: https://flit.pypa.io/en/latest/
.. _poetry: https://python-poetry.org/
.. _setuptools: https://setuptools.pypa.io/en/latest/
.. _setuptools configuration using setup.cfg: https://setuptools.pypa.io/en/latest/userguide/declarative_config.html
.. _managing packages with pip: https://docs.python.org/3/tutorial/venv.html#managing-packages-with-pip
.. _Pipenv usage documentation: https://pipenv.pypa.io/en/latest/
.. _ProjectTemplate: https://gitlab.eopf.copernicus.eu/sde/project-template
