.. _logging:


#######################################
How to configure logging for eopf-cpm ?
#######################################

eopf-cpm users have the ability to dynamically define and map logging configurations through the
:py:class:`~eopf.logging.log.EOLogging`. Thus, a user can easily create loggers with particular options.
eopf-cpm provides 2 logging configurations *default.json* and *file.json*. Nevertheless, the user can provide
his own configuration. :py:class:`~eopf.logging.log.EOLogging` is available in the
:py:mod:`eopf.logging` module.

The main logging level parameter is EOConfiguration().logging__level to set the overall eopf logging level.
For Dask loggers you can use EOConfiguration().logging__dask_level that will set the level to all the distributed/dask


Let's see how to configure eopf-cpm logging.

The main steps are:

#. Generate your logging configuration file
#. Load and use your logging configuration in your code
#. Reset your logging configuration
#. Logging with Dask
#. Use example


Before starting, define the necessary imports and variables:

.. jupyter-execute::

   status_flag = %env status_flag

.. jupyter-execute::

   import os
   from eopf.config.config import EOConfiguration
   import os.path as osp
   from pathlib import Path

   from eopf.logging import EOLogging

   # Edit the following path
   from pathlib import Path

   # Edit these lines with your own paths
   PATH_TO_EOPF_CPM = os.getcwd()
   PATH_TO_YOUR_CONFIG_FILES  = osp.abspath(os.path.join(os.getcwd(), 'docs', 'source', 'quickstart', 'demo'))


Generate your logging configuration file
----------------------------------------

Default logging configurations directory
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

eopf-cpm provides a default logging configuration that you can find on path ``<eopf_cpm_install_folder>/logging/conf/default.json``.
This default configuration is given as an example and can be used for developing purposes (you are free to modify and extend it as you please).
However, it shall not be used in operational environment (as it just displays the log to *stdout*).

By default, the EOLogging (singleton that you will instantiate in your code to set the logging configuration) will not use them.

- If you want to activate the use of the default configuration file (``<eopf_cpm_install_folder>/logging/conf/default.json``),
  use this line in your code:

  .. jupyter-execute::

     EOLogging().enable_default_conf()

  or use EOConfiguration().logging__load_default = true

  EOLogging will then call :py:meth:`~eopf.logging.log.EOLogging.get_default_cfg_dir` in order to search for available configurations files with ``.json`` or ``.yaml`` extensions.
  The default folder is ``<eopf_cpm_install_folder>/logging/conf/``.

- To deactivate it use:

  .. jupyter-execute::

     EOLogging().disable_default_conf()

  or use EOConfiguration().logging__load_default = false

- If you want to change the default configuration folder, apply **one** of the following:

  * Use the following line in your Python code:

    .. jupyter-execute::
       :hide-output:

       # Use this line only
       EOLogging().set_default_cfg_dir(osp.join(PATH_TO_EOPF_CPM, 'eopf', 'logging', 'conf'))

  * Edit the ``logging__folder`` variable with the path that you want to use in your eopf-cpm configuration file
    (see :ref:`configuration` to create and edit EOPF configuration).
    If your configuration contains the "logging_folder" parameter, this one will prevail on the default folder.

  .. note::

    The default logging folder can be overridden to any folder you want but it has to contain at least one configuration file.


Setup a basic configuration
~~~~~~~~~~~~~~~~~~~~~~~~~~~

If you want to simply setup a basic logging configuration you can call :py:meth:`~eopf.logging.log.EOLogging.setup_basic_config` with the
following:

.. jupyter-execute::

   from logging import INFO
   EOLogging().setup_basic_config(level=INFO, format=None, file="default_log_file.log")

| **Remark:** this doesn't prevent loading the default eopf-cpm configuration.

Loading other logging configurations
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

If you want to use an additional configuration file, apply the following steps:

- First create a new ``.json`` or ``.yml`` logging file(s) in your logging folder (default folder is
  ``<eopf_cpm_install_folder>/logging/conf/default.json``, otherwise use the logging folder you previously configured).

- Create your logging configuration in this new ``.json`` (or ``.yml``) file. To do it, you have to respect the following rules:

  * The format of the messages written in log files should respect the
    `Python logging convention   <https://docs.python.org/3/library/logging.config.html>`_ .

    An example of logging format is given below::

        format = "%(asctime)s : %(levelname)s : %(module)s : %(funcName)s : %(lineno)d : (Process Details : (%(process)d, %(processName)s), Thread Details : (%(thread)d, %(threadName)s))\nLog : %(message)s"
        datefmt = "%Y-%m-%d %H:%M:%S"

  * For log files one should use :py:class:`~logging.handlers.TimedRotatingFileHandler`, with a rotation *interval* and *backupcount* which can be freely defined. Nevertheless, we recommend either a daily or weekly rotation.

  You can find an example of logging configuration on path
  ``<eopf_cpm_install_folder>/docs/source/quickstart/demo/logging_conf/logging_proto_s2_msi.json``


- You can now register/map your new logging configuration file(s). There are two ways to do it:

  * If you want to register one specific configuration file use :py:meth:`~eopf.logging.log.EOLogging.register_cfg`:

    .. jupyter-execute::
       :hide-output:

       # Edit this line with the name of your logger and its path
       EOLogging().register_cfg("logging_proto_s2_msi", osp.join(PATH_TO_YOUR_CONFIG_FILES, "logging_conf", "logging_proto_s2_msi.json"))

  * If you want to register all configurations files from a configuration folder, use :py:meth:`~eopf.logging.log.EOLogging.register_cfg_dir`:

    .. jupyter-execute::
       :hide-output:

       # Edit this line with the path to your configuration folder
       path_to_logging_folder = Path(osp.join(PATH_TO_YOUR_CONFIG_FILES, "logging_conf"))
       EOLogging().register_cfg_dir(path_to_logging_folder)

- Once registered, check your mapped logging configurations by looking in the ``config_dict`` attribute of the  :py:class:`~eopf.logging.log.EOLogging`:

  .. jupyter-execute::

     EOLogging().config_dict



Load and use your logging configuration in your code
----------------------------------------------------

To use the logging configuration you previously created, apply the following steps:


- First import the :py:class:`~eopf.logging.log.EOLogging` object (if not already done)

  **Remark:** :py:class:`~eopf.logging.log.EOLogging` is a *singleton*: no matter how many times you instantiate it you will get the same object.

  .. jupyter-execute::
     :hide-output:

      from eopf.logging import EOLogging

  | Keep in mind that the :py:class:`~eopf.logging.log.EOLogging` is just a mapper of file configurations, it will not store the actual
    files in memory.

- Then, as previously explained, register your logging configuration files: for example, if we want to use the default configuration and an additional
  configuration file, use:

  .. jupyter-execute::

     # Edit this line with the path to your configuration file
     EOLogging().register_cfg("logging_proto_s2_msi", osp.join(PATH_TO_YOUR_CONFIG_FILES, "logging_conf", "logging_proto_s2_msi.json"))

- You can now create a Python logger from your configuration file: loggers can be created by providing the *name*
  of the logger or a configuration  dictionary. If you don't specify the name, the *default* logger will be used:

  * If you want to use the default logger, use:

    .. jupyter-execute::

       # Here a default logger will be loaded
       logger = EOLogging().get_logger()

  * If you created your own logging configuration like the following one (from
    the ``<eopf_cpm_install_folder>/docs/source/quickstart/demo/logging_conf/logging_proto_s2_msi.json`` configuration file):

    .. code-block:: json

        {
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
        }


    In this case, to get your newly created logger ``proto_s2_msi.radiometric``, use:

    .. jupyter-execute::

        logger =  EOLogging().get_logger(name="proto_s2_msi.radiometric")


    **Remark:** Python Loggers are indexed by their name, so if you need a logger multiple times just
    request the same name. This helps avoid creating many objects of the same type:

    .. jupyter-execute::

        logger1 = EOLogging().get_logger(name="logging_proto_s2_msi")
        logger2 = EOLogging().get_logger(name="logging_proto_s2_msi")

        # Here these two loggers use the same object
        print(id(logger1))
        print(id(logger2))


    You can now use your logger as any standard python logger, as exemplified below:

    .. jupyter-execute::

        logger1.info("a random message")

        a_parameter = "text of the parameter"
        logger1.error(f"a random message with a parameter: {a_parameter}")

        try:
            float("xxx")
        except Exception as e:
            logger1.exception(f"Exception {e} encountered when converting to float")


Reset your logging configuration
--------------------------------

You can finally reset all registered logging configuration using:

    .. jupyter-execute::

        EOLogging().reset()


Logging with Dask
-----------------

If you want to use Dask logging with eopf-cpm, you only have to define a distributed logger as explained in
the dask documentation : `Debug with Dask  <https://docs.dask.org/en/latest/how-to/debug.html>`_

You can also use the ``dask.yaml`` logging configuration file located on path ``<eopf_cpm_install_folder>/logging/conf/dask.yaml``
which is an example of a Dask configuration.


Use example
-----------

You can also check `S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_ and
`S3-OLCI-L2 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s3-olci-l2-example/>`_
for a concrete eopf-cpm logging use.
