.. _configuration:

#############################
How to configure the EOPF CPM
#############################

Configuration in CPM is handled through a singleton in :py:class:`~eopf.conf.EOPFConfiguration`

You can use different way to configure the eopf:

    - using the default ``eopf.toml`` file, located by default in ``<default_configuration_folder>/eopf.toml``.
      The ``default_configuration_folder`` is set to ``<install_folder>/config/default/`` but can be overloaded using the environment var ``EOPF_CONFIGURATION_FOLDER``.
    - using any configuration file in ``TOML``, ``INI`` or ``JSON`` and registering it to the configuration module with the load_file method
    - using any dictionary with the load_dict method
    - using environment variable setting the value in upper case
      and prefixing it by ``EOPF_``
      (example: ``logging_level`` => ``EOPF_LOGGING_LEVEL``). Environment variable prevails on any other configuration
      as it is the most dynamic way to configure





default configuration file loading
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The default configuration file will always be loaded.
The default file is ``<default_configuration_folder>/eopf.toml`` but the location of the ``eopf.toml`` file can be changed
using the environment variable EOPF_ROOT.


Secrets
~~~~~~~

Secrets ( for example S3 access information ) can be loaded from json files.

To load a secret file in the configuration you have to launch the following command ::

    EOConfiguration().load_secret_file(filename)

Here is an example of an S3 store configuration for the common s3 alias in the file ``secrets.json``:

.. code-block:: json

    {
    "common" : {
        "key" : <KEY>
        "secret" : <SECRET>
        "endpoint_url" : <URL>
        "region_name" : <REGION>
    }
    }

It will then be available by calling::

    EOConfiguration().secrets("common")



Configuration module behaviour
-----------------------------------

Parameter name policy
~~~~~~~~~~~~~~~~~~~~~~~

input parameter name from configuration files will be modified :

- ``-`` will be replaced by ``_``
- ``.`` will be replaced by ``__``
- Dictionaries ( for configuration format allowing them ) will be flatten out and each key will become a prefix
with a double _ between levels, for example ``logging__level`` for {logging : {level = "DEBUG"} }

Registering additional configuration files
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Any additional configuration file can be registered like that::
    EOPFConfiguration().load_file("conf_file.toml")

Registering additional dict
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Any additional configuration dictionary can be registered like that::
    EOPFConfiguration().load_dict({"logging" : {"level" = "DEBUG"}})


Retrieving parameters
~~~~~~~~~~~~~~~~~~~~~

Once loaded parameters are view as attributes of the configuration singleton::

    EOPFConfiguration().logging_level

Requesting a non existent parameter will trigger a :py:class:`~eopf.exceptions.errors.MissingConfigurationParameter` that can be handled by your software.

You can also call :

- get(param_name, throws=False) : will return the value or none
- get(param_name, throws=True) : same behaviour as the attribute python call will raise an exception

Additionally you can check if a parameter is available before the request ::

    EOPFConfiguration().has_value("logging_level")

Registering requested parameters
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In order to validate that all needed parameters are available in the configuration files you can register, at the beginning of your module file at import level
, the parameters you will request on the configuration::

    EOPFConfiguration().register_requested_param(param_name = "logging_level", param_default_value = "DEBUG") # will be optional with DEBUG default value
    EOPFConfiguration().register_requested_param(param_name = "logging_conf_folder") # will be mandatory
    EOPFConfiguration().register_requested_param(param_name = "mapping_folder", param_is_optional = True) # will be optional, handling of missing to be done by caller

Thus before executing the critical code you can verify that all mandatory parameters have been provided by the configuration files::

    EOPFConfiguration().validate_mandatory_params()

This call will raise :py:class:`~eopf.exceptions.errors.MissingConfigurationParameter` in case one mandatory parameter haven't been provided by the configuration

Listing the available/requested parameters
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In order to list the available parameters you can call ::

  EOPFConfiguration().param_list_available()

 In order to list the requested mandatory parameters for a given prefix, for example ""logging__" you can call ::

  EOConfiguration().mandatory_list(prefix=<prefix>) and EOPFConfiguration().optional_list(<prefix>)


Clear the configuration
~~~~~~~~~~~~~~~~~~~~~~~~

There are two different ways to clean the configuration ::

    - EOPFConfiguration.reset() (classmethod) : will clear all the configuration and stats, clear all registered parameters and default
    - EOPFConfiguration().clear_loaded_configurations() : will clear the loaded configurations, but will keep the registered parameters and default values


Exporting the list of requested
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The list of requested mandatory and optional can be exported to a toml file ::

    EOPFConfiguration().export_list_of_requested(<toml_filename>)

Configuration examples
-------------

``INI`` file
~~~~~~~~~~~~~
For user that use ``INI`` file to configure tools and library

.. code-block:: ini

   [logging]
   level = "DEBUG"

``TOML`` file
~~~~~~~~~~~~~~~~~~~~~~~
For python developer that use ``TOML`` as project configuration

.. code-block:: toml

   [logging]
   level = "DEBUG"


Environment variable
~~~~~~~~~~~~~~~~~~~~
Easy way for all other users that are not familiar with ``INI`` file or ``TOML``

.. code-block:: bash

    EOPF_LOGGING_LEVEL="DEBUG"
