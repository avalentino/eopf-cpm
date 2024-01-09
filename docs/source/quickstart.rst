.. _quickstart:

#############################
How to use EOPF-CPM ?
#############################

EOPF-CPM installation
=====================

Requirements
------------

.. warning::

    Supported OS: **TODO**
    To install the last version of eopf (cpm 1.5.0 or bigger), you must use:

      * **Python 3.11.0 supported (Python 3.11.4 tested)**
      * **pip 23.3.1** or higher (``$ pip install -U pip`` to update `pip <https://pypi.org/project/pip/>`_)

Create a virtual environment
----------------------------

The first step is to create a virtual environment in which to install the CPM library. 

You can use any tools you want to manage your virtual environment (ex: poetry, pipenv, pyenv, conda, etc ...).


**Create a virtual environment with conda:**

#. Install conda or Miniconda
#. Create your environment with the command::

    conda create --name cpm_environment python=3.10.0
    
   (here the environment is named 'cpm_env' but you can change the name)
#. Once created, activate your environment::

     conda activate cpm_env

   (when you want to deactivate your environment, type 'conda deactivate')

**Create a virtual environment with venv:**

#. Go to the folder where you want to save your environment::

     cd path/to/folder

#. Install virtualenv::

    pip install virtualenv


#. Create a virtual environment::

    python3.10.0 -m venv cpm_env


#. Once created, activate your environment::
    
    source env/bin/activate

   (if you want to deactivate your environment, type 'deactivate')


Install CPM
------------

Once your virtual environment is created and activated, you can now install the CPM library with all required dependencies. 

#. First go to the eopf-cpm folder::

     cd path/to/eopf-cpm/folder

#. If you want to install eopf-cpm without any extra dependencies, type the following::

     pip install --no-cache-dir -e .

   However, depending on your use of eopf-cpm, you can select a given tag (that are available in pyproject.toml file in the 
   [project.optional-dependencies] section) in order to install additional libraries. If you need to use a tag, type::

      pip install --no-cache-dir -e ".[YOUR_TAG]"
   
   For example:

   - If you are a developper, use::
    
       pip install --no-cache-dir -e ".[dev]"

   - If you want to use the notebooks to discover eopf-cpm::
     
       pip install --no-cache-dir -e ".[notebook]"

   You can find all the other tags in the pyproject.toml file.


EOPF-CPM notebooks
==================