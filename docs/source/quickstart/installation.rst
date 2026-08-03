.. _installation:

#########################
How to install eopf-cpm ?
#########################


Requirements
------------

.. note::

    To install the last version of eopf-cpm (|version| or bigger), you have to use:

    * python |python_supported_version| supported (python |python_tested_version| tested)
    * pip |pip_supported_version| or higher (``$ pip install -U pip`` to update `pip <https://pypi.org/project/pip/>`_)


Supported Operating Systems
---------------------------

eopf-cpm was developed and tested on the "Debian 11 bullseye" Operating System.
Hence, you can install eopf-cpm on any Debian (e.g., Ubuntu) based Operating System that can install Python and pip packages.
Moreover, we are aware that eopf-cpm works on multiple UNIX-like operating systems, e.g., MacOs, Fedora; however, we do not ensure compatibility in any formal way.
Starting with version 2.2 we also support (not-guaranteed) Windows based installations; Windows 10 and 11.


.. note::

   For now, eopf-cpm is not compatible out of the box (meaning that a "pip install" will not work without some other manipulations)
   with Windows Operating Systems because some PyPI Windows repositories do not contain sufficient dependencies
   (e.g. `ecmwflibs <https://pypi.org/project/ecmwflibs/>`_).

Necessary OS packages
---------------------

You will first need to install os packages (e.g. `libnetcdf-c++4-dev <https://packages.debian.org/bullseye/libnetcdf-c++4-dev>`_ ) to be able to install
eopf-cpm.

If you are using Debian type OS, type the necessary commands on a shell if needed:

.. code-block:: bash

   $ apt-get update
   $ apt-get -y install pip git
   $ apt-get -y install libnetcdf-c++4-dev libgdal-dev


To install eopf-cpm, you can use a virtual environment or create a Docker container: if you want to use a Docker image, please follow
the section below. However, if you want to install eopf-cpm with a virtual environment, use the next section.


Get Docker image
----------------

eopf-cpm also provides docker images with the eopf-cpm library already installed. You can download the the eopf-cpm image from the
`Docker registry  <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/container_registry/28?sort=desc>`_

with the following steps:

- Install Docker if not already done

- No need to log in, the repository is public

- Pull the Docker image:

  .. code-block:: bash

     $ docker image pull registry.eopf.copernicus.eu/cpm/eopf-cpm

- Create and a new container from the pulled image and launch it in interactive mode:

  .. code-block:: bash

     $ docker run -it registry.eopf.copernicus.eu/cpm/eopf-cpm bash

- You can now use eopf-cpm inside your container:

  .. code-block:: bash

     $ python

  .. code-block:: python

    import eopf

Create a virtual environment
----------------------------

**Create a virtual environment with uv/Venv/Conda:**

.. tab:: uv

    **Create a virtual environment with uv**

    If uv is not already installed, please install it.

      .. code-block:: bash

           $ pip install uv

   #. Go to the folder where you want to save your environment:

      .. code-block:: bash

         $ cd path/to/folder

   #. Create a virtual environment:

      .. code-block:: bash

         $ uv venv --clear

   #. Once created, activate your environment:

      .. code-block:: bash

        $ source .venv/bin/activate

      (if you want to deactivate your environment, type 'deactivate')


Let's now create a virtual environment using venv.

**Create a virtual environment with Venv/Conda:**

.. tab:: Venv

   **Create a virtual environment with venv:**

   #. Go to the folder where you want to save your environment:

      .. code-block:: bash

         $ cd path/to/folder

   #. Create a virtual environment:

      .. parsed-literal::

         $ python -m venv cpm_env

   #. Once created, activate your environment:

      .. code-block:: bash

        $ source cpm_env/bin/activate

      (if you want to deactivate your environment, type 'deactivate')

.. tab:: Conda

   **Create a virtual environment with conda:**

   #. Install conda or Miniconda
   #. Create your environment with the command:

      .. parsed-literal::

         $ conda create --name cpm_env |python_name_and_supported_version|


      (here the environment is named ``cpm_env`` but you can change the name)
   #. Once created, activate your environment:

      .. code-block:: bash

         $ conda activate cpm_env

      (when you want to deactivate your environment, type 'conda deactivate')


Install eopf-cpm
----------------

There are two ways to install eopf-cpm:

- Install the eopf-cpm package using PyPI
- Clone the eopf-cpm gitlab repository.

You can proceed with one of the following installations.

Installation with the pip package
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Once your virtual environment is created and activated, you can now install the eopf-cpm library with all required
dependencies using you package manager. We recommend using uv (starting from version 3), nevertheless pip or other package managers will work.

.. note::

   The project is named eopf-cpm, but the package is distributed on PyPI under the name eopf: https://pypi.org/project/eopf/


.. tab:: uv

    To install the last version of eopf-cpm via pip, type the following command:

    .. code-block:: bash

       $ uv pip install eopf

.. tab:: pip

    To install the last version of eopf-cpm via pip, type the following command:

    .. code-block:: bash

       $ pip install eopf --no-cache-dir

You select the version that you want to use (for example with version 1.5.2):

.. tab:: uv

    .. code-block:: bash

       uv pip install eopf==3.0.0

.. tab:: pip

    .. code-block:: bash

       pip install eopf==1.5.2 --no-cache-dir

.. warning::

    Not all version have been pushed to the PyPI repository as the code was made public in January 2025. If you need a particular version let us know

Installation by cloning the eopf-cpm GitLab repository
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

- Clone the GitLab repository:

  .. code-block:: bash

     $ git clone https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm

  **Remarks:**

  - Repository is public in read only mode. You don't need account to clone yet if you want to submit issues or contribute you have to request a formal account.
    In this case contact the developers https://eopf.copernicus.eu/contact-us/ .
  - If you want to install a specific version/tag of eopf-cpm, you can consult available tags on page
    `eopf-cpm tags <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags>`_

- Go to the path of the cloned repo:

  .. code-block:: bash

      $ cd path/to/the/cloned/eopf-cpm

- Activate your previously created virtual environment:

  .. code-block:: bash

      $ source cpm_env/bin/activate

- To install eopf-cpm with the minimum dependencies, use the following command :

  .. tab:: uv

      .. code-block:: bash

          $ uv sync

  .. tab:: pip

      .. code-block:: bash

          $ pip install -e . --no-cache-dir

  Depending on your use of eopf-cpm, you can select a given tag (that are available in pyproject.toml file in the
  ``[project.optional-dependencies]`` section) in order to install additional libraries :

  .. tab:: uv

      .. code-block:: bash

         $ uv sync --extra [YOUR_TAG]

      For example:

      - If you are a contributor to eopf-cpm , use:

        .. code-block:: bash

           $ uv sync --extra [dev]

  .. tab:: pip

      .. code-block:: bash

         $ pip install -e ".[YOUR_TAG]" --no-cache-dir

      For example:

      - If you are a contributor to eopf-cpm , use:

        .. code-block:: bash

           $ pip install -e ".[dev]" --no-cache-dir

  .. note::

    If you are a standard eopf-cpm user, don't use any tags.

    Use the ``[dev]`` tag only if  you want to contribute to eopf-cpm project: the latter will install a bunch of additional
    dependencies that you only need if you want to contribute to eopf-cpm project.

    If you want to use the notebooks to discover eopf-cpm use "notebook".
    If you want Dask arrays, Dask dataframe transformations, or distributed execution use "parallel".

  Others tags are used for development environment:

  * **parallel**: install optional Dask and distributed dependencies
  * **telemetry**: install packages for telemetry reporting
  * **cluster-plugin**: install packages for managed Dask Gateway clusters
  * **tests**: install test dependencies to run pytest test
  * **tests-parallel**: install test dependencies to run pytest distributed/parallel tests
  * **linter**: install linter to check code style
  * **typing**: install typing tool and library to check code typing
  * **formatter**: install formatter tool to be check code formatting
  * **security**: install tool to analyse security issue
  * **visualize**: install packages for visualization purposes
  * **doc**: install library to build the documentation
  * **complexity**: install packages to check code complexity
  * **doc-cov**: install packages to check documentation coverage
  * **doc-check**: install packages to check documentation sources
  * **dev**: install all optional tags listed above


  You can combine several tags, as in the example below:

  .. tab:: uv

      .. code-block:: bash

         $ uv sync --extra doc --extra notebook


  .. tab:: pip

      .. code-block:: bash

         $ pip install eopf[doc,notebook] --extra-index-url --no-cache-dir


  |br| You can find all the other tags in the ``pyproject.toml`` file (at the root folder of eopf-cpm).


Check your installation
^^^^^^^^^^^^^^^^^^^^^^^

To check that your installation was successful, let's try an eopf-cpm import:
  - Launch a Python console by typing the following in your cmd:

    .. code-block:: bash

       $ python

  - Try to import eopf-cpm APIs :

    .. jupyter-execute::

       import eopf

    If this line doesn't generate any error, the library should be well installed.


Uninstall
---------

To uninstall, type the following:

.. tab:: uv

    .. code-block:: bash

        $ uv pip uninstall eopf

.. tab:: pip

    .. code-block:: bash

        $ pip uninstall eopf


Update version
--------------

To update eopf-cpm, type the following:

.. tab:: uv

    .. code-block:: bash

        $ uv sync --upgrade-package eopf

.. tab:: pip

    .. code-block:: bash

        $ pip install -U eopf


Dependencies management
---------------------------

Starting with eopf-cpm version 3.0, the dependencies versions' are relaxed to allow more flexibility in the usage of
eopf-cpm. Thus, dependencies specified under `pyproject.toml` are now only restricted to major version
changes, >=X.Y.Z and <X+1; e.g.  `zarr >=2, <3`. However, it can not guaranteed that all functionalities will work.
CPM team recommends installing the eopf-cpm from pyproject.toml only for exploring it's functionalities and creating demonstrations.
This installation option is called the eopf-cpm **explorer version**.

For the users who require stability and all functionalities, the precise versions of dependencies are specified in the following files:

- **requirements.txt**, containing pinned versions of the mandatory dependencies
- **requirements-dev.txt**, containing pinned versions of all optional dependencies; see dev tag.
- **uv.lock**, containing pinned versions of all optional dependencies; similar to pyproject.toml

Thus, depending on the package managers you are working with, you can use either requirements... or uv.
This installation option is called the eopf-cpm **production version**.
Some examples on how to use these files to install eopf-cpm are

.. note::

   As an alternative to pip, conda, or poetry, users may choose to use **uv** as a dependency
   manager and installer. `uv <https://docs.astral.sh/uv/>`_ is a fast, modern Python package
   manager that supports lock files and reproducible environments.
   Using uv is entirely optional and does not change the supported installation workflows
   described above; it is mainly provided for advanced users who are already familiar with it
   or who want to rely on the provided ``uv.lock`` file for fully reproducible installations.


presented below:

.. code-block:: bash

    $ pip install -r requirements.txt

.. code-block:: bash

    $ conda install --yes --file requirements.txt

.. code-block:: bash

    $ cat requirements.txt | xargs poetry add

.. code-block:: bash

    $ pixi init --import requirements.txt
    $ pixi install

.. code-block:: bash

    $ uv sync

The uv.lock options exists as internally we use it for development. Nevertheless, this is just
a justified preference and the requirements files can be used with all major package managers, as exemplified above.



.. _GDAL: https://www.lfd.uci.edu/~gohlke/pythonlibs/#gdal
.. _rasterio: https://www.lfd.uci.edu/~gohlke/pythonlibs/#rasterio



.. |br| raw:: html

      <br>
