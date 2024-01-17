.. _configuration:

###############################
How to configure the EOPF CPM ?
###############################

EOPF-CPM configuration allows you to set all the necessary parameter and configuration to use eopf-cpm features.

The main steps are:

#. Set your configuration files
#. Load your configuration
#. Clear your configuration
#. A full code example

Set your EOPF-CPM configuration files
-------------------------------------

Default configuration file
~~~~~~~~~~~~~~~~~~~~~~~~~~

When developing a new processor using eopf-cpm features, you'll need to define a number of input parameters required to launch 
the latter (for example all requested information to launch a remote Dask cluster). All these parameters must be entered in 
a configuration file .
EOPF-CPM provides a default configuration file located in path ``<eopf_cpm_install_folder>/config/default/eopf.toml``. This is what the file looks like::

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

You can change the default configuration folder by editing the ``EOPF_CONFIGURATION_FOLDER`` environment variable::

  export EOPF_CONFIGURATION_FOLDER = '/path/to/your/default/configuration/folder'

The basic configuration contains general information such as the name and the version of the project, but also other parameters such as the
level of the logging and some parameters for the EOProduct.

You can find here a few rules concerning the writing of input parameters in a new configuration file:

- ``-`` will be replaced by ``_`` (example: new parameter 'band-name' will become 'band_name')
- ``.`` will be replaced by ``__`` (example: new parameter 'band.name' will become 'band__name')
- Dictionaries (for configuration format allowing them ) will be flatten out and each key will become a prefix
  with a double _ between levels, for example ``logging__level`` for {"logging" : {"level" = "DEBUG"} }


Set an additional configuration files
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

As stated before, the default configuration file 'eopf.toml' will always be loaded, but you can choose to add your own configurations. 
There are several ways to do it:

#. **Use an additional configuration file**
   
   You can create a new  ``TOML``, ``INI`` or ``JSON`` configuration file and register it to the configuration module with the load_file method.
   For example in the  `S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_, we defined a basic configuration
   file (eopf_conf/conf_s2_msi_basic.toml) to define all common parameters for an eopf-cpm application (e.g. general and info parameters, logging,...) and an
   'expert' configuration file (eopf_conf/conf_s2_msi_expert.toml) to define all technical parameters which are specific to the implemented processors 
   (e.g. spectral band parameters band_name, band_vertical_resolution, band_horizontal_resolution,...). 

   To create an additional configuration file: 

   * Create a new ``TOML``, ``INI`` or ``JSON`` file inside your configuration folder (by default <eopf_cpm_install_folder>/config)
     You can find below an example of how to set a parameter in such files:
     
     - ``INI`` file

       .. code-block:: ini

        [logging]
        level = "DEBUG"

     - ``TOML`` file

       .. code-block:: toml

        [logging]
        level = "DEBUG"


   * Edit your configuration (as in the example above): you can, for example, add your hard-coded variables that are used as 
     input to the processor you wish to implement. You can find below an exemple of an additionnal configuration file used in 
     the `S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_::

        # S2 msi expert configuration File
        [radiometric_correction]

        band_name = ["B01", "B02", "B03", "B04", "B05", "B06", "B07", "B08", "B8A", "B09", "B10", "B11", "B12"]

        # HORIZONTAL and VERTICAL resolution should be in the same order than band name
        band_vertical_resolution = [60, 10, 10, 10, 20, 20, 20, 10, 20, 60, 60, 20, 20]

        # Note : 60m bands have 20m horizontal resolution
        band_horizontal_resolution = [20, 10, 10, 10, 20, 20, 20, 10, 20, 20, 20, 20, 20]

   * Register the configuration in the code with the following command::

        EOConfiguration().load_file("additional_conf_file.toml")


#. **Use any dictionary with the load_dict method:** 

   Any additional configuration dictionary can be registered like that::

    EOConfiguration().load_dict({"logging" : {"level" = "DEBUG"}})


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
    "common" : {
        "key" : <YOUR_S3_BUCKET_ACCESS_KEY>
        "secret" : <YOUR_S3_BUCKET_SECRET_KEY>
        "endpoint_url" : <URL>
        "region_name" : <REGION>
    }
    }

  The ``common`` term is an alias that is used to identify this bucket and to recover the secret information (you can change the name of this alias): 
  this alias will then be used later in the triggering functionality (:ref:`triggering-usage`) that allows to chain the different components of a processor.


- In your Python code, load a secret file in the configuration you have to launch the following command ::

    EOConfiguration().load_secret_file(filename)
  
  Your secrets information are now loaded in EOPF-CPM configuration.

- You can then retrieve this configuration parameters by calling the following in your Python code::

    EOConfiguration().secrets("common")


Load your EOPF-CPM configuration
--------------------------------

To configure your eopf-cpm application, first use the following line in your Python code::

    from eopf.config.config import EOConfiguration

**Remark:** EOConfiguration is called a **singleton**: it means that it can only be instanciated once duriny the entire application.

Once the singleton is imported, we need to initialize it with the configuration file(s) previously created. If we have an additional
configuration file, use the following::

    EOConfiguration().load_file("additional_conf_file.toml")



**Retrieving parameters:**

Once the configuration is registered, you can load a parameter (for example ``logging_level``) from your configuration singleton with ::

    EOConfiguration().logging_level


Requesting a non existent parameter will trigger a :py:class:`~eopf.exceptions.errors.MissingConfigurationParameterError` that can be handled 
by your software.

You can also call ::

    get(param_name, throws=False) # will return the value or none
    get(param_name, throws=True)  # same behaviour as the attribute Python call will raise an exception

Additionally you can check if a parameter is available in the configuration with the following line ::

    EOConfiguration().has_value("logging_level")

Registering requested parameters
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In order to validate that all needed parameters are available in the configuration files, you can register, at the beginning of your module 
file at import level, the parameters that need to be defined in the configuration file. For example, with the following lines in your Python code,
you request parameters ``logging_level``, ``logging_conf_folder`` and ``mapping_folder`` to be defined in the configuation file ::

    EOConfiguration().register_requested_param(param_name = "logging_level", param_default_value = "DEBUG") # will be optional with DEBUG default value
    EOConfiguration().register_requested_param(param_name = "logging_conf_folder") # will be mandatory
    EOConfiguration().register_requested_param(param_name = "mapping_folder", param_is_optional = True) # will be optional, handling of missing to be done by caller

Thus before executing the critical code (for example the part of the processor that needs this specific parameter) you can verify that all requested parameters 
have been provided by the configuration files::
    
    # Validate that all the mandatory parameters with "prefix" have a value in the configuration
    EOConfiguration().validate_mandatory_parameters()

This call will raise :py:class:`~eopf.exceptions.errors.MissingConfigurationParameterError` in case one mandatory parameter haven't been provided 
in the configuration.

Listing the available/requested parameters
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In order to list the available parameters you can call ::

  EOConfiguration().param_list_available()

In order to list the requested mandatory parameters for a given prefix, for example ``logging__``, you can call ::

  EOConfiguration().mandatory_list(prefix=<prefix>)
  
and ::
  
  EOConfiguration().optional_list(<prefix>)


Exporting the list of requested
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The list of requested mandatory and optional can be exported to a toml file ::

    EOConfiguration().export_list_of_requested(<toml_filename>)


Clear the configuration
-----------------------

There are two different ways to clean the configuration:

.. code-block:: python

    # The following line will clear all the configuration and stats, 
    # clear all registered parameters and default
    EOConfiguration.reset()
    # The following line will clear the loaded configurations, but will keep the registered parameters and default values
    EOConfiguration().clear_loaded_configurations()


A full code example
--------------------

You can find below a code example from  `S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_ that sum up
the main previous steps:


.. code-block:: python

    # Import the EOPF-CPM configuration singleton
    from eopf.config.conf import EOPFConfiguration

    # Load your additional configuration files
    EOPFConfiguration().clear_loaded_configurations()
    EOPFConfiguration().load(osp.join(PROTO_S2_PATH, "eopf_conf", "conf_s2_msi_basic.toml"))
    EOPFConfiguration().load(osp.join(PROTO_S2_PATH, "eopf_conf", "conf_s2_msi_expert.toml"))

    # Register your mandatory input parameters that need to be defined in one of your configuration files
    # This line should be called at at the point in the code that requires the parameter
    EOPFConfiguration().register_requested_param("logging_folder", FOLDER_WITH_LOGGING_CONFIGS)
    EOPFConfiguration().register_requested_param("logging_level", "INFO")

    # Validate that all the mandatory parameters with "prefix" have a value in the configuration
    EOConfiguration().validate_mandatory_parameters() 

    # Clear the additional loaded configurations
    EOPFConfiguration().clear_loaded_configurations()