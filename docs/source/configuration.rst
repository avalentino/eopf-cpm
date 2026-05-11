.. _configuration:



###############################
How to configure the eopf-cpm ?
###############################

Before using eopf-cpm functionalities, it is important to set up the tool's configuration.

The main possibilities are:

#. Create/edit the configuration files
#. Adapt the eopf-cpm configuration
#. Clear the eopf-cpm configuration
#. Use example

Before starting, define the necessary imports and variables:

.. jupyter-execute::

   import os
   import os.path as osp
   from eopf.config.config import EOConfiguration
   from eopf.config.credentials.providers.file_store import FileStore
   from eopf.config.credentials.providers.base import CredentialsProvider

   # Edit the following path
   PATH_TO_YOUR_CONFIG_FILES  = osp.abspath(os.path.join(os.getcwd(), 'docs', 'source', 'quickstart', 'demo'))

|br| **Remark:** :py:class:`~eopf.config.config.EOConfiguration` is called a **singleton**: it means that it can only be instantiated once
during the entire application.

Create/edit the configuration files
------------------------------------

Default configuration file
~~~~~~~~~~~~~~~~~~~~~~~~~~

Before using features of eopf-cpm, one needs to define several parameters in a configuration file.
Here are some examples of parameters found in a configuration file:

- General information concerning the application
- Logging folder and level (:ref:`logging`)
- Dask parameters to connect to a remote cluster (:ref:`dask-guide`)
- Technical parameters (specific to the product or processor)

eopf-cpm provides a default configuration file located in path ``<eopf_cpm_install_folder>/config/default/eopf.toml`` that is
automatically loaded. This is what the file looks like::

    # Example TOML Configuration File

    [general]
    title = "My Application"
    version = 1.0
    description = "An example configuration file with complex structures."

    [logging]
    level = "INFO"

    [accessors.memmap]
    packet_cache_size = 5000


One can find here a few rules on how to write input parameters in a new configuration file:

- ``-`` will be replaced by ``_`` (example: new parameter ``band-name`` will become ``band_name``)
- ``.`` will be replaced by ``__`` (example: new parameter ``band.name`` will become ``band__name``)
- Dictionaries (for configuration format allowing them) are flattened out and each key becomes a prefix
  with a double ``_`` between levels, for example ``logging__level`` for {"logging" : {"level" = "DEBUG"} }

.. note::

    One can change the default configuration folder by editing the ``EOPF_CONFIGURATION_FOLDER`` environment variable:

    .. code-block:: bash

       export EOPF_CONFIGURATION_FOLDER = '/path/to/your/default/configuration/folder'


Set an additional configuration parameters
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

On top of the default configuration file ``eopf.toml`` which is always loaded in eopf-cpm, one can choose to add
chosen configuration parameters. There are several ways to do it:

#. **Use an additional configuration file**

   One can create one or several new configuration file(s) and register it/them into the configuration module with the
   :py:meth:`~eopf.config.config.EOConfiguration.load_file` method.

   For example in the  `S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_, is provided a
   basic configuration file (``eopf_conf/conf_s2_msi_basic.toml``, which is equivalent to the default configuration file) to define all common
   parameters for an eopf-cpm application (e.g. general parameters on the application, logging, scaling and masking,...) and an expert/technical configuration file
   (``eopf_conf/conf_s2_msi_expert.toml``) to define all technical parameters which are specific to the implemented processors or products (for example in the Sentinel-2 prototype, are defined technical spectral band parameters ``band_name``,
   ``band_vertical_resolution``, ``band_horizontal_resolution``, ...).

   To create an additional configuration file:

   * Create a new ``.TOML``, ``.INI`` or ``.JSON`` file inside the configuration folder (by default ``<eopf_cpm_install_folder>/config``)
     Here is an example showing how to set a parameter in such a file::

        [logging]
        level = "DEBUG"

   * Edit the configuration (as in the example above): for example, one can add hard-coded parameters which are necessary
     for the processor to be used. Please find below an example of the expert/technical configuration file used in addition
     to the default one in the `S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_ ::

        # S2 MSI expert configuration File
        [radiometric_correction]

        band_name = ["B01", "B02", "B03", "B04", "B05", "B06", "B07", "B08",
        "B8A", "B09", "B10", "B11", "B12"]

        # HORIZONTAL and VERTICAL resolutions should be in the same order as band name
        band_vertical_resolution = [60, 10, 10, 10, 20, 20, 20, 10, 20, 60, 60, 20, 20]

        # Note : 60m bands have 20m horizontal resolution
        band_horizontal_resolution = [20, 10, 10, 10, 20, 20, 20, 10, 20, 20, 20, 20, 20]

   * Register the configuration in the Python code with the following command:

     .. jupyter-execute::

        # Edit the path to the configuration file
        EOConfiguration().load_file(osp.join(PATH_TO_YOUR_CONFIG_FILES,"conf_s2_msi_expert.toml"))


#. **Use any dictionary with the** :py:meth:`~eopf.config.config.EOConfiguration.load_dict` **method:**

   Any additional configuration dictionary can be registered like that:

   .. jupyter-execute::

      EOConfiguration().load_dict({"geometry" : {"sensor":[1,2,3]}})

#. **Use environment variable:**

   One can also set a configuration parameter using an environment variable by setting the variable
   name in upper case and prefixing it with ``EOPF_``. For example, if one wants to set a new variable ``band_resolution``,
   set the following environment variable with:

   .. tab:: Bash

      .. code-block:: bash

         $ export EOPF_BAND_RESOLUTION=60

   .. tab:: Python

      .. code-block:: python

         import os
         os.environ["EOPF_BAND_RESOLUTION"] = "60"

   **Remark:** Environment variable prevails on any other configuration as it is the strongest way to configure.


#. **directly set the parameters:**

    .. jupyter-execute::

       EOConfiguration()["temporary__folder"] = "/tmp"

    .. warning::

       EOConfiguration().temporary__folder = "/tmp" is not working as the set_attr is kind of complex to mix with the set_item


Registering requested parameters
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When one creates or uses a processor, several input parameters are needed: in order to validate that
all needed parameters are available in one of the configuration files, one can register, at the beginning of the code at import level, the parameters defined in the configuration file.

For example, with the following lines in Python code, the requested parameter ``band_name`` is defined in the configuration file :

.. jupyter-execute::

   # Set param_is_optional = False if this parameter is mandatory
   EOConfiguration().register_requested_parameter(
       name = "radiometric_correction__band_name",
       default_value = None,
       param_is_optional = False,
        description = "Band used for the radiometric correction"
   )


Set the secret file
~~~~~~~~~~~~~~~~~~~~

When using a S3 bucket to store data (for instance data products), one can store and load the s3 bucket credentials in a
specific file called a secret file. This file can then be loaded in EOConfiguration to be available throughout the execution.

To do this, apply the following steps:

- Create a secrets.json file and fill it with the credentials. Here is an example of an S3 bucket configuration for the ``common`` s3 alias:
  paste the following in the .json file and edit it with the credentials to the S3 bucket, it supports environment variable substitution:

  .. code-block:: json

     {
      "secret_bindings" :
      {
      "dpr-common" : "common"
      },
      "common": {
          "key": "YOUR_S3_BUCKET_ACCESS_KEY",
          "secret": "${YOUR_S3_BUCKET_SECRET_KEY}",
          "endpoint_url": "URL",
          "region_name": "REGION"
      }
     }

  The ``common`` term is an alias that is used to identify this bucket and to recover the secret information (this alias name can be changed): this alias is then used later in the triggering functionality (:ref:`triggering <triggering-usage>`) that allows
  to chain the different components of a processor.

The 'secret_bindings' section allows to automatically bind a bucket name/regex to a specific secret in the file in order not to always repeat it in triggering.
It will be used by AnyPath when creating an S3 connection.


- Load the secret file in the configuration :

   .. jupyter-execute::

     from pathlib import Path
     import os.path as osp

     from eopf.config.credentials.providers.file_store import FileStore
     from eopf.config.credentials.manager import CredentialStore

     secret_conf_path = Path(
        osp.join(PATH_TO_YOUR_CONFIG_FILES, "secrets.json")
     )

     secret_provider = FileStore(secret_conf_path)

     CredentialStore(secret_provider)

  Secrets are now loaded in eopf-cpm configuration.

- One can then retrieve the configuration parameters by calling it in Python code:

  .. jupyter-execute::

     CredentialStore().secrets("common")
     CredentialStore().resolve_secret("s3://data")


Use the EOConfiguration
---------------------------------------

Once the :py:class:`~eopf.config.config.EOConfiguration` singleton is imported and the new configuration file is loaded, it can be used in the code.

Indexing configuration parameters
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Once the configuration is registered, one can load a parameter (for example ``logging_level``) from the configuration singleton with :

.. jupyter-execute::

   EOConfiguration().logging__level


Requesting a non-existing parameter triggers a :py:class:`~eopf.exceptions.errors.MissingConfigurationParameterError`.

One can also call :

.. jupyter-execute::


   # If throws=False -> returns the value or None
   # If throws=True -> returns the value or raise an exception
   EOConfiguration().get("logging__level", throws=False) # returns the value or None

Additionally one can check if a parameter is available in the configuration with the following line :

.. jupyter-execute::

   EOConfiguration().has_value("logging__level")


Validating that all mandatory parameters have a value
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Before executing the critical code (for example the part of the processor that needs this specific parameter), one can verify that
all requested parameters have been provided by the configuration files:

.. jupyter-execute::

   # Validate that all the mandatory parameters with "prefix" have a value in the configuration
   EOConfiguration().validate_mandatory_parameters()

This call raises :py:class:`~eopf.exceptions.errors.MissingConfigurationParameterError` in case one mandatory parameter is not
provided in the configuration.


Listing the available/requested parameters
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In order to list the available parameters, one can call :

.. jupyter-execute::

   EOConfiguration().param_list_available

In order to list the mandatory or optional parameters for a given prefix, one can call :

.. jupyter-execute::

   EOConfiguration().mandatory_list(prefix="radiometric_correction__")

and :

.. jupyter-execute::

   EOConfiguration().optional_list("logging__")


Exporting the list of requested parameters
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The list of requested mandatory and optional configuration parameters can be exported to a dictionary :


.. jupyter-execute::

   EOConfiguration().requested_params_description()


Clear the eopf-cpm configuration
---------------------------------

There are two different ways to clean the configuration:

.. jupyter-execute::

    # The following line clears all the configuration and stats,
    # clear all registered parameters and default values
    EOConfiguration.reset()
    # The following line clears the loaded configurations, but keeps the registered parameters and default values
    EOConfiguration().clear_loaded_configurations()


Use example
-----------

Please consult `S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_ or
`S3-OLCI-L2 prototype <https://gitlab.eopf.copernicus.eu/proc-examples/s3-olci-l2-example/>`_ for a concrete example of
eopf-cpm configuration use.



.. |br| raw:: html

      <br>
