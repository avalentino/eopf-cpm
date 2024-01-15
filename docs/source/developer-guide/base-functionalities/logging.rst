.. _logging:


Logging
========

We provide the developers of eopf-cpm the ability to dynamically define and
map logging configurations through the :py:class:`~eopf.logging.log.EOLogging`. Thus, the developer can easily
create loggers with particular options. Out of the box we provide the developers with 2 logging configurations *default* and
*file*. Nevertheless, the developers can provide their own configurations. :py:class:`~eopf.logging.log.EOLogging` is available in the
:py:mod:`eopf.logging` module


.. jupyter-execute::
    :hide-output:

    from eopf.logging import EOLogging

Restrictions on the logging configurations
------------------------------------------

Generally speaking we do not impose many restrictions. However, the
following should be followed for the sake of uniformity:

- The format of the messages written in log files should as given below:

    .. code-block:: python

        format = "%(asctime)s : %(levelname)s : %(module)s : %(funcName)s : %(lineno)d : (Process Details : (%(process)d, %(processName)s), Thread Details : (%(thread)d, %(threadName)s))\nLog : %(message)s"
        datefmt = "%Y-%m-%d %H:%M:%S"


- For log files one should use :py:class:`~logging.handlers.TimedRotatingFileHandler`, with a rotation *interval* and *backupcount* which can be freely defined. Nevertheless, we recommend either a daily or weekly rotation.


Default logging configurations directory
-----------------------------------------

We advise not to use the *default* configuration as provided by eopf-cpm 

The *default* configuration provided by eopf-cpm is given as an example and can be used for developing purposes 
(you are free to modify and extend it as you please). However, it shall not be used in operational environment 
(as it just displays the log to *stdout*). 

By default EOLogging will search in EOLogging().get_default_cfg_dir() for configurations files with json or yaml extensions.
This default folder can be overriden to any folder you want but it has to contain at least one config file.

Default folder is set to the conf folder in the eopf/logging execution folder but
if the configuration contains the "logging_folder" parameter this one will prevails.

If you want to deactivate this default behaviour you can call EOLogging().disable_default_conf().
To reactivate it use EOLogging().enable_default_conf()

Setup a basic configuration
---------------------------

If you want to simply setup the root logger you can call EOLogging().setup_basic_config(level: Optional[int],
format: Optional[str], file: Optional[str]) with the wanted parameters.
This doesn't deactivate the default configuration loading.

Loading other log configurations
--------------------------------

One type of logging configuration files is supported: **.json**.
The default logging configuration directory in located at **eopf/logging/conf/**. We
recommend that any other log configurations to be added here but you can register any configuration file.
Keep in mind that the :py:class:`~eopf.logging.log.EOLogging` is just a mapper of file configurations, it will
not store the actual files in memory.

One can see the mapped logging configurations by looking in the
*config_dict* attribute of the :py:class:`~eopf.logging.log.EOLogging`.


    .. code-block:: python

        EOLogging().config_dict


There are two options available for mapping new logging configuration:

    - map one configuration, with **register_cfg()**

        .. code-block:: python

            EOLogging.register_cfg("log_cfg_name", "log_cfg_file_path.json")

    - map all configurations from a dir , with **register_cfg_dir()**

        .. code-block:: python

            EOLogging.register_cfg_dir("log_cfgs_dir_path")

Creating your own logging configurations
----------------------------------------

In order to create your own logging configurations please visit https://docs.python.org/3/library/logging.config.html .Only *.json* format is supported.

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
