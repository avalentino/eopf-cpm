.. _configuration:

#############################
How to configure the EOPF CPM
#############################

Configuration in CPM is handled through a singleton in :py:class:`~eopf.conf.EOPFConfiguration`

You can use different way to configure the eopf:

    - using the default ``eopf.toml`` file, located by default in ``<install_folder>/config/default/eopf.toml``
    - using any configuration file in ``TOML``, ``INI`` and registering it to the configuration module
    - using environment variable setting the value in upper case
      and prefixing it by ``EOPF_``
      (example: ``logging_level`` => ``EOPF_LOGGING_LEVEL``). Environment variable prevails on any other configuration
      as it is the most dynamic way to configure

Secrets ( for example S3 access information ) are loaded from the file ``secrets.json`` in the ``default_configuration_folder``.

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


You can configure the ``default_configuration_folder`` containing the ``eopf.toml`` and ``secrets.json`` files.
By default, ``default_configuration_folder`` is ``<install_folder>/config/default/``.
Note that any change on this folder after first load will re-trigger the loading of the default file at next configuration request and will potentially overwrite existing parameters.
Indeed policy is to overwrite existing value by the latest provided.

Configuration module behaviour
-----------------------------------

Parameter name policy
~~~~~~~~~~~~~~~~~~~~~~~

input parameter name from configuration files will be modified :

- ``-`` will be replaced by ``_``
- ``.`` will be replaced by ``_``
- Dictionaries ( for configuration format allowing them ) will be flatten out and each key will become a prefix , for example ``logging_level``

Registering additional configuration files
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Any additional configuration file can be registered like that::
    EOConfiguration().load("conf_file.toml")

Note that this will trigger the default parameter loading before loading this file

Retrieving parameters
~~~~~~~~~~~~~~~~~~~~~

Once loaded parameters are view as attributes of the configuration singleton::

    EOConfiguration().logging_level

Requesting a non existant parameter will trigger a :py:class:`~eopf.exceptions.errors.MissingConfigurationParameter` that can be handled by your software.

Additionally you can check if a parameter is available before the request ::

    EOConfiguration().has_value("logging_level")

Registering requested parameters
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In order to validate that all needed parameters are available in the configuration files you can register, at the beginning of your module file, the parameters you will request on the configuration::

    EOConfiguration().register_requested_param(param_name = "logging_level", param_default_value = "DEBUG") # will be optional with DEBUG default value
    EOConfiguration().register_requested_param(param_name = "logging_conf_folder") # will be mandatory
    EOConfiguration().register_requested_param(param_name = "mapping_folder", param_is_optional = True) # will be optional, handling of missing to be done by caller

Thus before executing the critical code you can verify that all mandatory parameters have been provided by the configuration files::

    EOConfiguration().verify()


This call will raise :py:class:`~eopf.exceptions.errors.MissingConfigurationParameter` in case one mandatory parameter haven't been provided by the configuration


File examples
-------------

``INI`` file
~~~~~~~~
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
