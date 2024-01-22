.. _configuration:

###############################
How to configure the EOPF CPM ?
###############################

EOPF-CPM configuration allows you to set all the necessary configuration parameters to use eopf-cpm features.

The main steps are:

#. Create/edit your configuration files
#. Load your configuration
#. Clear your configuration
#. Use example

Before starting, define the necessary import and variables:

.. jupyter-execute::
   
   import os
   from eopf.config.config import EOConfiguration
   import os.path as osp
   from pathlib import Path

   # Edit the following path
   PATH_TO_EOPF_CPM  = osp.abspath(os.path.join(os.getcwd(), 'docs','source','quickstart'))

Create/edit your configuration files
------------------------------------

Default configuration file
~~~~~~~~~~~~~~~~~~~~~~~~~~

Before using the different features of eopf-cpm, you'll need to configure it by defining a several input parameters in a configuration file.
Here are some examples of parameters you can find in a configuation file:
- General information concerning your application
- Logging folder and level
- Masking and scaling parameters
- Dask parameters to connect to a remote cluster
- Technical parameters (specific to the used products and processors)
- ...

All these parameters must be entered in a configuration file (with the  ``TOML``, ``INI`` or ``JSON`` extension).
EOPF-CPM provides a default configuration file located in path ``<eopf_cpm_install_folder>/config/default/eopf.toml``. 
This is what the file looks like::

    # Example TOML Configuration File

    [general]
    title = "My Application"
    version = 1.0
    description = "An example configuration file with complex structures."

    [logging]
    level = "INFO"

    [accessors.memmap]
    packet_cache_size = 5000

    [product]
    mask_apply = true
    scale_apply = true


You can find here a few rules on how to write input parameters in a new configuration file:

- ``-`` will be replaced by ``_`` (example: new parameter 'band-name' will become 'band_name')
- ``.`` will be replaced by ``__`` (example: new parameter 'band.name' will become 'band__name')
- Dictionaries (for configuration format allowing them ) will be flatten out and each key will become a prefix
  with a double _ between levels, for example ``logging__level`` for {"logging" : {"level" = "DEBUG"} }

.. note::

    You can change the default configuration folder by editing the ``EOPF_CONFIGURATION_FOLDER`` environment variable:

    .. code-block:: bash

       export EOPF_CONFIGURATION_FOLDER = '/path/to/your/default/configuration/folder'


Set an additional configuration files
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The default configuration file ``eopf.toml`` will always be loaded, but you can choose to add your own configurations. 
There are several ways to do it:

#. **Use an additional configuration file**
   
   You can create a new  ``TOML``, ``INI`` or ``JSON`` configuration file and register it to the configuration module with the load_file 
   method. For example in the  `S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_, we defined a 
   basic configuration file (``eopf_conf/conf_s2_msi_basic.toml``) to define all common parameters for an eopf-cpm application (e.g. general 
   parameters on the application, logging,...) and an expert/technical configuration file (``eopf_conf/conf_s2_msi_expert.toml``) to define 
   all technical parameters which are specific to the implemented processors or to the products you want to use (for example in the s2 prototype,
   we defined technical spectral band parameters: ``band_name``, ``band_vertical_resolution``,``band_horizontal_resolution``,...). 

   To create an additional configuration file: 

   * Create a new ``TOML``, ``INI`` or ``JSON`` file inside your configuration folder (by default ``<eopf_cpm_install_folder>/config``)
     You can find below an example of how to set a parameter in such files:
     
     - ``INI`` file

       .. code-block:: ini

        [logging]
        level = "DEBUG"

     - ``TOML`` file

       .. code-block:: toml

        [logging]
        level = "DEBUG"


   * Edit your configuration (as in the example above): for example, you can add your hard-coded variables which will
     inputs of the processor you will be using. Please find below an exemple of the expert/technical configuration file used in additional
     to the default configuration file in  the `S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_ ::

        # S2 msi expert configuration File
        [radiometric_correction]

        band_name = ["B01", "B02", "B03", "B04", "B05", "B06", "B07", "B08", "B8A", "B09", "B10", "B11", "B12"]

        # HORIZONTAL and VERTICAL resolution should be in the same order than band name
        band_vertical_resolution = [60, 10, 10, 10, 20, 20, 20, 10, 20, 60, 60, 20, 20]

        # Note : 60m bands have 20m horizontal resolution
        band_horizontal_resolution = [20, 10, 10, 10, 20, 20, 20, 10, 20, 20, 20, 20, 20]

   * Register the configuration in the code with the following command:
      
     .. jupyter-execute::
        
        # Edit the path to your configuration file
        EOConfiguration().load_file(osp.join(PATH_TO_EOPF_CPM,"demo","conf_s2_msi_expert.toml"))

#. **Use any dictionary with the load_dict method:** 

   Any additional configuration dictionary can be registered like that:

   .. jupyter-execute::
     
      EOConfiguration().load_dict({"logging" : {"level":"DEBUG"}}) # Use this line only

#. **Use environment variable:** 

   You can also set a configuration parameter using an environment variable by setting the variable 
   name in upper case and prefixing it with ``EOPF_``. For example if you want to set a new variable ``logging_level``, set the following environment
   variable:

   .. code-block:: bash

      EOPF_LOGGING_LEVEL="DEBUG"


   **Remark:** Environment variable prevails on any other configuration as it is the most dynamic way to configure.


Set your secret file
~~~~~~~~~~~~~~~~~~~~

If you are using a S3 bucket to store your data (for instance your products), you can store and load your secret data such as 
your access information to the s3 bucket. To do this, apply the following steps:

- Create a secrets.json file (in the ``<eopf_cpm_install_folder>/config/default/`` folder) to store some secret data such as 
  your access information to the s3 bucket.

- Below is an example of an S3 store configuration for the common s3 alias in the file ``secrets.json``:
  you can paste the following in your json file and edit it with the information about your S3 bucket:

  .. code-block:: json

     {
      "common": {
          "key": "YOUR_S3_BUCKET_ACCESS_KEY",
          "secret": "YOUR_S3_BUCKET_SECRET_KEY",
          "endpoint_url": "URL",
          "region_name": "REGION"
      }
     }

  The ``common`` term is an alias that is used to identify this bucket and to recover the secret information (you can change the name of this alias): 
  this alias will then be used later in the triggering functionality (:ref:`triggering-usage`) that allows to chain the different components of a processor.


- In your Python code, load a secret file in the configuration you have to launch the following command:

  .. jupyter-execute::
     
     # Edit the path to your secret file
     EOConfiguration().load_secret_file(osp.join(PATH_TO_EOPF_CPM, "demo", "secrets.json"))
  
  Your secrets information are now loaded in EOPF-CPM configuration.

- You can then retrieve this configuration parameters by calling the following in your Python code:
    
  .. jupyter-execute::

     EOConfiguration().secrets("common")


Load your EOPF-CPM configuration
--------------------------------

**Remark:** EOConfiguration is called a **singleton**: it means that it can only be instanciated once duriny the entire application.

Once the singleton is imported, we need to initialize it with the configuration file(s) previously created. If we have an additional
configuration file, use the following:
 
.. jupyter-execute::
   :hide-output:

       EOConfiguration().load_file(osp.join(PATH_TO_EOPF_CPM,"demo","conf_s2_msi_expert.toml"))


**Retrieving parameters:**

Once the configuration is registered, you can load a parameter (for example ``logging_level``) from your configuration singleton with :

.. jupyter-execute::

   EOConfiguration().logging__level


Requesting a non existent parameter will trigger a :py:class:`~eopf.exceptions.errors.MissingConfigurationParameterError` that can be handled 
by your software.

You can also call :

.. jupyter-execute::


   # If throws=False -> returns the value or None
   # If throws=True -> returns the value or raise an exception
   EOConfiguration().get("logging__level", throws=False) # will return the value or None

Additionally you can check if a parameter is available in the configuration with the following line :

.. jupyter-execute::

   EOConfiguration().has_value("logging__level")

Registering requested parameters
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In order to validate that all needed parameters are available in the configuration files, you can register, at the beginning of your module 
file at import level, the parameters that need to be defined in the configuration file. For example, with the following lines in your Python code,
you request parameters ``logging__level`` to be defined in the configuation file :

.. jupyter-execute::
   
   EOConfiguration().register_requested_parameter(name = "logging_folder", default_value = "your_logging_folder", param_is_optional = False) # will be optional with DEBUG default value
   EOConfiguration().register_requested_parameter(name = "logging__level", default_value = "DEBUG", param_is_optional = True) # will be optional with DEBUG default value
   
Thus before executing the critical code (for example the part of the processor that needs this specific parameter) you can verify that all requested parameters 
have been provided by the configuration files:

.. jupyter-execute::
 
   # Validate that all the mandatory parameters with "prefix" have a value in the configuration
   EOConfiguration().validate_mandatory_parameters()

This call will raise :py:class:`~eopf.exceptions.errors.MissingConfigurationParameterError` in case one mandatory parameter haven't been provided 
in the configuration.

Listing the available/requested parameters
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In order to list the available parameters you can call :

.. jupyter-execute::
   
   EOConfiguration().param_list_available

In order to list the mandatory or optional parameters for a given prefix, for example ``logging__``, you can call :

.. jupyter-execute::

   EOConfiguration().mandatory_list(prefix="")
  
and :
  
.. jupyter-execute::
   
   EOConfiguration().optional_list("logging__")


Exporting the list of requested
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The list of requested mandatory and optional configuration parameters can be exported to a ``.toml`` file :

.. jupyter-execute::

   EOConfiguration().export_list_of_requested("my_eopf_config_param_list.toml")


Clear the configuration
-----------------------

There are two different ways to clean the configuration:

.. jupyter-execute::

    # The following line will clear all the configuration and stats, 
    # clear all registered parameters and default
    EOConfiguration.reset()
    # The following line will clear the loaded configurations, but will keep the registered parameters and default values
    EOConfiguration().clear_loaded_configurations()

Use example
-----------

You can also check `S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_  for a concrete example of 
eopf-cpm configuration use.
