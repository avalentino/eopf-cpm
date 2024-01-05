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
        * **Python 3.11 supported (Python 3.11.4 tested)**
        * **pip 22.0.0** or higher (``$ pip install -U pip`` to update `pip`_)

Create a virtual environment
----------------------------

The first step is to create a virtual environment in which to install the CPM library. 

You can use any tools you want to manage your virtual environment (ex: poetry, pipenv, pyenv, conda, etc ...).


**Create a virtual environment with conda:**

1. Install conda or Miniconda
2. Create your environment with the command:

    conda create --name cpm_environment python=3.10.0
    
    (here the environment is named 'cpm_env' but you can change the name)
3. Once created, activate your environment:

    conda activate cpm_env


    (if you want to deactivate your environment, type 'conda deactivate')

**Create a virtual environment with venv:**

1. Go to the folder where you want to save your environment:

    cd path/to/folder


2. Install virtualenv:

    pip install virtualenv


3. Create a virtual environment:

    python3.10.0 -m venv cpm_env


4. Once created, activate your environment:
    
    source env/bin/activate
    (if you want to deactivate your environment, type 'deactivate')


Install CPM
---------------


EOPF-CPM notebooks
==================

Part 3
======