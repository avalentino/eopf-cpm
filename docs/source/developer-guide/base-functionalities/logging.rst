.. _logging:


Logging
========

:py:meth:`~eopf.logging.log.set_default_cfg_dir`
:py:meth:`~eopf.logging.log.register_cfg`


We provide the developers of eopf-cpm the ability to dynamically define and map logging configurations through the 
:py:class:`~eopf.logging.log.EOLogging`. Thus, the developer can easily create loggers with particular options.
Out of the box we provide the developers with 2 logging configurations *default.json* and *file.json*. Nevertheless, the 
developers can provide their own configurations. :py:class:`~eopf.logging.log.EOLogging` is available in the
:py:mod:`eopf.logging` module.


The main steps are:

#. Generate your logging configuration file
#. Load your logging configuration in your code
#. Clear your logging configuration
#. A full code example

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
  use this line in your code::
   
    EOLogging().disable_default_conf().

- To reactivate it use::

    EOLogging().enable_default_conf()

- If you want to change the default configuration folder, apply **one** of the following:

  * Set the ``logging__folder`` variable in your EOPF-CPM configuration file (see :ref:`configuration` to create and edit EOPF configuration).
    If your configuration contains the "logging_folder" parameter, this one will prevail on the default folder.
  * Use the following line in your Python code::

        EOLogging().set_default_cfg_dir("/path/to/your/new/configuration/folder")

  .. warning::

    The default logging folder can be overriden to any folder you want but it has to contain at least one configuration file. 


Setup a basic configuration
~~~~~~~~~~~~~~~~~~~~~~~~~~~

If you want to simply setup the root logger you can call::
    
    :py:meth:`~eopf.logging.log.EOLogging.setup_basic_config`
    
This doesn't deactivate the default configuration loading.

Loading other log configurations
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

If you want to use an additional configuration file, apply the following steps:

- First create a new **.json** (only supported format) logging file(s) in your logging folder (default folder is 
  ``<eopf_cpm_install_folder>/logging/conf/default.json``, otherwise use the logging folder you previously configured).
  
- Create your logging configuration in this new .json file. You can find an example of logging configuration in the file 
  logging_conf/logging_proto_s2_msi.json 
  of the `S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_
 If you need more information on how to create your own logging configurations, please visit
  https://docs.python.org/3/library/logging.config.html. We remind that only *.json* format is supported.

- You can now register/map your new logging configuration file(s). there is two ways to do it:

    * If you want to register one specific configuration file use the :py:meth:`~eopf.logging.log.EOLogging.register_cfg`::

        EOLogging.register_cfg("log_cfg_name", "log_cfg_file_path.json")

    * If you want to register all configurations files from your configuration folder, use :py:meth:`~eopf.logging.log.EOLogging.register_cfg_dir`::
         
         EOLogging.register_cfg_dir("log_cfgs_directory_path")

- Check your mapped logging configurations by looking in the *config_dict* attribute of the  :py:class:`~eopf.logging.log.EOLogging`::

        EOLogging().config_dict


Creating your own logging configurations
----------------------------------------

In order to create your own logging configurations please visit https://docs.python.org/3/library/logging.config.html .Only *.json* format is supported.



Restrictions on the logging configurations
------------------------------------------

Generally speaking we do not impose many restrictions. However, the
following should be followed for the sake of uniformity:

- The format of the messages written in log files should as given below:

    .. code-block:: python

        format = "%(asctime)s : %(levelname)s : %(module)s : %(funcName)s : %(lineno)d : (Process Details : (%(process)d, %(processName)s), Thread Details : (%(thread)d, %(threadName)s))\nLog : %(message)s"
        datefmt = "%Y-%m-%d %H:%M:%S"


- For log files one should use :py:class:`~logging.handlers.TimedRotatingFileHandler`, with a rotation *interval* and *backupcount* which can be freely defined. Nevertheless, we recommend either a daily or weekly rotation.




========================== REMOVE
===========================

.. jupyter-execute::
    :hide-output:

    from eopf.logging import EOLogging


Keep in mind that the :py:class:`~eopf.logging.log.EOLogging` is just a mapper of file configurations, it will
not store the actual files in memory.

============================

Creating loggers with EOLogging
----------------------------------

Loggers can be created by providing the *name* of the
logger or by providing a configuration dictionary.
If omitted the *default* value will be used.
The EOLogging will first look if there is already
a Logger created with the same *name*, and return it if True.
Otherwise, it look to see if any log configurations are
registered with the given *name* and create a new logger
based on that configuration file.



    .. code-block:: python

        logger = EOLogging().get_logger()


    .. code-block:: python

        logger = EOLogging().get_logger(name="FirstLogger")


    .. code-block:: python

        logger = EOLogging().get_logger(name="SecondLogger")


Using loggers created with EOLogging
---------------------------------------

Since :py:class:`~eopf.logging.log.EOLogging` returns standard python loggers, you can use these
loggers as you any other python logger, as exemplified below.

    .. code-block:: python

        logger.info("a random message")

        a_parameter = "text of the parameter"
        logger.error(f"a random message with a parameter: {a_parameter}")

        try:
            float("xxx")
        except Exception as e:
            log.exception(f"Exception {e} encountered when converting to float")




Guarding for unnecessary object creation
----------------------------------------

:py:class:`~eopf.logging.log.EOLogging` is a singleton, no matter how many times one instantiates it you will get the same object.

    .. code-block:: python

        lf1 = EOLogging()
        lf2 = EOLogging()
        print(id(lf1))
        print(id(lf2))


Python Loggers are indexed by their name, so if you need a logger multiple times just
request the same name. This helps avoid creating many objects of the same type.

    .. code-block:: python

        log1 = EOLogging().get_logger(name="file")
        log2 = EOLogging().get_logger(name="file")
        print(id(log1))
        print(id(log2))


Dask logging
------------

We recommend that you use the dask.yaml logging configuration file, placed in
*eopf/logging/conf/dask.yaml*. To use this logging configuration copy it to
*~/.config/dask*, or where your dask configuration files reside.


EOLogging reset
---------------

You can reset the logging configuration by using:

    .. code-block:: python
        
        EOLogging().reset()



A full code example
-------------------

.. code-block:: python

    # Set logging configuration
    cfg_path = osp.join(PROTO_S2_PATH, "logging_conf", "logging_proto_s2_msi.json")
    cfg_name = "proto_s2_msi"
    EOLogging().register_cfg(cfg_name, cfg_path)
