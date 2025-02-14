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
Starting with version 2.2 we also support Windows based installations; Windows 10 and 11.


.. note::

   For now, eopf-cpm is not compatible out of the box (meaning that a "pip install" will not work without some other manipulations)
   with Windows Operating Systems because some Pypi Windows repositories do not contain sufficient dependencies
   (e.g. `ecmwflibs <https://pypi.org/project/ecmwflibs/>`_).

Necessary OS packages
---------------------

You will first need to install os packages (e.g. `libnetcdf-c++4-dev <https://packages.debian.org/sid/libnetcdf-c++4-dev>`_ ) to be able to install
eopf-cpm.

If you are using linux type OS, type the necessary commands on a shell if needed:

.. code-block:: bash

   $ apt-get update
   $ apt-get -y install pip git
   $ apt-get -y install libnetcdf-c++4-dev
   $ libgdal-dev
|

To install eopf-cpm, you can use a virtual environment or create a Docker container: if you want to use a Docker image, please follow
the section below. However, if you want to install eopf-cpm with a virtual environment, use the next section.


Get Docker image
----------------

eopf-cpm also provides docker images with the eopf-cpm library already installed. You can download the the eopf-cpm image from the
`Docker registry  <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/container_registry/28>`_

with the following steps:

- Install Docker if not already done

- Log in with your EOPF Copernicus account:

  .. code-block:: bash

     $ docker login registry.eopf.copernicus.eu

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

Let's now create a virtual environment using venv.


**Create a virtual environment with Venv/Conda:**

.. tab:: Venv

   **Create a virtual environment with venv:**

   #. Go to the folder where you want to save your environment:

      .. code-block:: bash

         $ cd path/to/folder

   #. Create a virtual environment:

      .. parsed-literal::

         $ python |python_supported_version| -m venv cpm_env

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

- Install the eopf-cpm package using Pypi
- Clone the eopf-cpm gitlab repository.

You can proceed with one of the following installations.

Installation with the pip package
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
Once your virtual environment is created and activated, you can now install the eopf-cpm library with all required dependencies using pip.

To install the last version of eopf-cpm, type the following:

.. code-block:: bash

   $ pip install eopf --no-cache-dir --extra-index-url https://__token__:<your_personal_token>@gitlab.eopf.copernicus.eu/api/v4/projects/14/packages/pypi/simple

The ``--extra-index-url`` option allows to help pip retrieving necessary dependencies. In order to generate your access tokens, read
the following tutorial:  `Generate your personal API token  <https://sde.pages.eopf.copernicus.eu/sde/main/user-manual/gitlab-setup.html>`_


If you want to install a specific version of eopf-cpm, first use ``eopf==`` syntax to read all available versions of eopf-cpm:

.. code-block:: bash

   pip install eopf== --no-cache-dir --extra-index-url https://__token__:\<your_personal_token>@gitlab.eopf.copernicus.eu/api/v4/projects/14/packages/pypi/simple

You can then select the version that you want to use (for example 1.5.2):

.. code-block:: bash

   pip install eopf==1.5.1 --no-cache-dir --extra-index-url https://__token__:\<your_personal_token>@gitlab.eopf.copernicus.eu/api/v4/projects/14/packages/pypi/simple


Installation by cloning the eopf-cpm GitLab repository
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

- Clone the GitLab repository:

  .. code-block:: bash

     $ git clone https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm

  **Remarks:**

  - To clone the project, you need the login and password for the EOPF Copernicus platform. If you do not have access to the platform,
    please contact the development team.)
  - If you want to install a specific version/tag of eopf-cpm, you can consult available tags on page
    `eopf-cpm tags <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/tags>`_

- Go to the path of the cloned repo:

  .. code-block:: bash

      $ cd path/to/the/cloned/eopf-cpm/repo

- Activate your previously created virtual environment:

  .. code-block:: bash

      $ source cpm_env/bin/activate

- To install eopf-cpm with the minimum dependencies, use the following command :

  .. code-block:: bash

      $ pip install -e . --no-cache-dir

  Depending on your use of eopf-cpm, you can select a given tag (that are available in pyproject.toml file in the
  ``[project.optional-dependencies]`` section) in order to install additional libraries :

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

  - If you want to use the notebooks to discover eopf-cpm:

    .. code-block:: bash

       $ pip install -e ".[notebook]" --no-cache-dir

  Others tags are used for development environment:

  * **tests**: install test dependencies to run pytest test
  * **linter**: install linter to check code style
  * **typing**: install typing tool and library to check code typing
  * **formatter**: install formatter tool to be check code formatting
  * **security**: install tool to analyse security issue
  * **doc**: install library to build the documentation
  * **complexity**: install tool to analyse cyclomatic complexity
  * **doc-cov**: install tool to analyse documentation coverage
  * **cluster-plugin**: install packages for managed dask cluster to run test


  You can combine several tags, as in the example below:

  .. code-block:: bash

     $ pip install eopf[doc,notebook] --extra-index-url --no-cache-dir


  |br| You can find all the other tags in the ``pyproject.toml`` file (at the root folder of eopf-cpm).


Check your installation
^^^^^^^^^^^^^^^^^^^^^^^

To check that your installation was successful, let's try an eopf-cpm import:
  - Launch a Python console by typing the following in your cmd:

    .. code-block:: bash

       $ python

  - Try to import the :py:class:`~eopf.product.eo_product.EOProduct` class:

    .. jupyter-execute::

       from eopf.product import EOProduct

    If this line doesn't generate any error, the library should be well installed.


Uninstall
---------

To uninstall, type the following:

.. code-block:: bash

    $ pip uninstall eopf


Update version
--------------

To update eopf-cpm, type the following:

.. code-block:: bash

   $ pip install -U eopf

.. _GDAL: https://www.lfd.uci.edu/~gohlke/pythonlibs/#gdal
.. _rasterio: https://www.lfd.uci.edu/~gohlke/pythonlibs/#rasterio
.. _pip: https://pip.pypa.io/en/stable/


.. |br| raw:: html

      <br>
