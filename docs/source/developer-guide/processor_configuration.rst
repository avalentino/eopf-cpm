.. _processor_configuration:



###########################################################
How to configure an eopf-cpm processor you are developing
###########################################################

.. note::

   Before anything please read :ref:`configuration` to understand how the EOConfiguration


.. jupyter-execute::

   import os
   import os.path as osp
   from eopf.config.config import EOConfiguration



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

Thus, before executing the critical code (for example the part of the processor that needs this specific parameter), one can verify that
all requested parameters have been provided by the configuration files:

.. jupyter-execute::

   from eopf.exceptions import MissingConfigurationParameterError
   try:
    # Validate that all the mandatory parameters with "prefix" have a value in the configuration
    EOConfiguration().validate_mandatory_parameters()
   except MissingConfigurationParameterError as e:
    print(f"Missing : {e}")

This call raises :py:class:`~eopf.exceptions.errors.MissingConfigurationParameterError` in case one mandatory parameter is not
provided in the configuration.


Set an additional configuration file
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A processor can have an other configuration file installed in it

.. warning::

  This parameter files only set values, they should still be declared using EOConfiguration().register_requested_params

The file is retrieved by default in `<MyNewProcessorPyFileFolder>/config/<camel_to_snake(PROCESSOR_NAME)>_<mode>.toml`


Parameters in the run function call
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

For highly dynamic parameters meant to be changed at runtime they can be passed directly in the run command using the kwargs


.. |br| raw:: html

      <br>
