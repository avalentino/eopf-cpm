.. _logging:


#######################################
How to configure logging for EOPF-CPM ?
#######################################

We provide the developers of eopf-cpm the ability to dynamically define and map logging configurations through the 
:py:class:`~eopf.logging.log.EOLogging`. Thus, the developer can easily create loggers with particular options.
Out of the box we provide the developers with 2 logging configurations *default.json* and *file.json*. Nevertheless, the 
developers can provide their own configurations. :py:class:`~eopf.logging.log.EOLogging` is available in the
:py:mod:`eopf.logging` module.


The main steps are:

#. Generate your logging configuration file
#. Load and use your logging configuration in your code
#. Reset your logging configuration
#. A full code example
#. Logging with Dask
#. Use example


Before starting, define the necessary imports and variables:

.. jupyter-execute::
   
   import os
   from eopf.config.config import EOConfiguration
   import os.path as osp
   from eopf.logging import EOLogging
   
   # Edit the following path
   PATH_TO_EOPF  = osp.abspath(os.getcwd())
   PATH_TO_CONFIG_FILES  = osp.abspath(os.path.join(os.getcwd(), 'docs','source','quickstart', 'demo'))

Generate your logging configuration file
---------------------------------------

Default logging configurations directory
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

EOPF-CPM provides a default logging configuration that you can fin on path ``<eopf_cpm_install_folder>/logging/conf/default.json``.
This *default* configuration is given as an example and can be used for developing purposes (you are free to modify and extend it as you please). 
However, it shall not be used in operational environment (as it just displays the log to *stdout*). 

By default, the EOLogging (singleton that you will instanciate in your code to set the logging configuration) will call 
:py:meth:`~eopf.logging.log.EOLogging.get_default_cfg_dir` in order to search for available configurations files with ``.json`` or ``.yaml`` extensions.
The default folder is ``<eopf_cpm_install_folder>/logging/conf/``. 

- If you want to deactivate the use of the default configuration file (``<eopf_cpm_install_folder>/logging/conf/default.json``), 
  use this line in your code:
   
  .. jupyter-execute::

     EOLogging().disable_default_conf()

- To reactivate it use:

  .. jupyter-execute::

     EOLogging().enable_default_conf()

- If you want to change the default configuration folder, apply **one** of the following:

  * Set the ``logging__folder`` variable in your EOPF-CPM configuration file (see :ref:`configuration` to create and edit EOPF configuration).
    If your configuration contains the "logging_folder" parameter, this one will prevail on the default folder.
  
  * Use the following line in your Python code:

    .. jupyter-execute::
       :hide-output:

       # Use this line only
       EOLogging().set_default_cfg_dir(osp.join(PATH_TO_EOPF, 'logging', 'conf'))

  .. warning::

    The default logging folder can be overriden to any folder you want but it has to contain at least one configuration file. 


Setup a basic configuration
~~~~~~~~~~~~~~~~~~~~~~~~~~~

If you want to simply setup a basic logging configuration you can call :py:meth:`~eopf.logging.log.EOLogging.setup_basic_config` with the
following:

.. jupyter-execute::

   from logging import INFO
   EOLogging().setup_basic_config(level=INFO, format=None, file="default_log_file.log")

** Remark:** this doesn't prevent loading the default eopf-cpm configuration.

Loading other log configurations
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

If you want to use an additional configuration file, apply the following steps:

- First create a new ``.json`` or ``.yml`` logging file(s) in your logging folder (default folder is 
  ``<eopf_cpm_install_folder>/logging/conf/default.json``, otherwise use the logging folder you previously configured).
  
- Create your logging configuration in this new ``.json`` (or ``.yml``) file. To do it, you have to respect the following rules:
  
  * The format of the messages written in log files should respect the 
    :ref:`Python logging convention <https://docs.python.org/3/library/logging.config.html>`. 
    An example of logging format is given below:

    .. code-block:: json

        format = "%(asctime)s : %(levelname)s : %(module)s : %(funcName)s : %(lineno)d : (Process Details : (%(process)d, %(processName)s), Thread Details : (%(thread)d, %(threadName)s))\nLog : %(message)s"
        datefmt = "%Y-%m-%d %H:%M:%S"

  * For log files one should use :py:class:`~logging.handlers.TimedRotatingFileHandler`, with a rotation *interval* and *backupcount* which can be freely defined. Nevertheless, we recommend either a daily or weekly rotation.
  * You can also edit  parameters of the ``[logging]`` tag in the EOPF configuration such as the ``logging_folder`` or ``logging_level``, as shown below::

        [logging]
        folder = "your_logging_folder"
        level = "INFO" # you can edit with DEBUG, INFO, WARN, ERROR...
        
  You can find an example of logging configuration in the file logging_conf/logging_proto_s2_msi.json 
  of the `S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_

- You can now register/map your new logging configuration file(s). there is two ways to do it:

  * If you want to register one specific configuration file use the :py:meth:`~eopf.logging.log.EOLogging.register_cfg`:
    
    .. jupyter-execute::
       :hide-output:

        # Use this line only
        EOLogging.register_cfg("log_cfg_name", "log_cfg_file_path.json")

  * If you want to register all configurations files from your configuration folder, use :py:meth:`~eopf.logging.log.EOLogging.register_cfg_dir`:
            
    .. jupyter-execute::
       :hide-output:

       try:
           # Use this line only
           EOLogging.register_cfg_dir("log_cfgs_directory_path")
       except Exception as e:
           print(e)
        
- Check your mapped logging configurations by looking in the *config_dict* attribute of the  :py:class:`~eopf.logging.log.EOLogging`:

  .. jupyter-execute::    
    
     EOLogging().config_dict



Load and use your logging configuration in your code
----------------------------------------------------

To use the logging configuration you previously created, apply the following steps:


- First import the EOLogging object (if not already done)
  **Remark:** :py:class:`~eopf.logging.log.EOLogging` is a singleton, no matter how many times one instantiates it you will get the same object.

  .. jupyter-execute::
     :hide-output:

      from eopf.logging import EOLogging

  Keep in mind that the :py:class:`~eopf.logging.log.EOLogging` is just a mapper of file configurations, it will
  not store the actual files in memory.

- Then, as previously explained, register your logging configuration files: for example, if we want to use the default configuration and an additional
  configuration file, use:

  .. code-block:: python

     EOLogging().register_cfg(cfg_name, cfg_path)

- You can now create a logger with your EOLogging singleton:  Loggers can be created by providing the *name* of the logger or a configuration 
  dictionary. If omitted, the *default* value will be used. The EOLogging will first look if there is already a Logger created with the same *name*, 
  and return it if True. Otherwise, it look to see if any log configurations are registered with the given *name* and create a new logger based on 
  that configuration file. Here are the different cases:
  
  * If you want to use the default logger, use:

    .. code-block:: python

        # Here a default logger will be loaded
        logger = EOLogging().get_logger()

  * If you created your own loggers like the following one (from 
    the `S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_ configuration file):

    .. code-block:: json

        "loggers": {
            "proto_s2_msi": {
                "handlers": ["console"],
                "level" : "INFO",
                "propagate" : 1
            },
            "proto_s2_msi.radiometric": {
                "handlers": ["console"],
                "level" : "INFO",
                "propagate" : 1
            }
        }
    In this case, to get your newly created logger ``proto_s2_msi.radiometric``, use:

    .. code-block:: python

        logger =  EOLogging().get_logger(name="proto_s2_msi.radiometric")
  
    **Remark:** Python Loggers are indexed by their name, so if you need a logger multiple times just
    request the same name. This helps avoid creating many objects of the same type:

    .. code-block:: python

        log1 = EOLogging().get_logger(name="file")
        log2 = EOLogging().get_logger(name="file")
        print(id(log1))
        print(id(log2))


- You can now use your logger: Since :py:class:`~eopf.logging.log.EOLogging` returns standard python loggers, you can use these
  loggers as any other python logger, as exemplified below:

  .. code-block:: python

    logger.info("a random message")

    a_parameter = "text of the parameter"
    logger.error(f"a random message with a parameter: {a_parameter}")

    try:
        float("xxx")
    except Exception as e:
        log.exception(f"Exception {e} encountered when converting to float")


Reset your logging configuration
--------------------------------

You can finally reset the logging configuration using:

.. code-block:: python
        
    EOLogging().reset()


Logging with Dask
-----------------

If you want to use Dask logging with EOPF-CPM, please use the dask.yaml logging configuration file located on path
``<eopf_cpm_install_folder>/logging/conf/dask.yaml``. 
To use this logging configuration, you have to copy the latter to the ``*~/.config/dask*`` folder, or else where you store your Dask configuration
files.


Use example
-----------

You can also check `S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_  for a concrete example of 
eopf-cpm logging use.
