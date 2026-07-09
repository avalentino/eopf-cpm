.. _logging:


#######################################
How to configure logging for eopf-cpm ?
#######################################

eopf-cpm uses the standard Python :mod:`logging` package. The
:mod:`eopf.logging` module provides explicit helper functions for applying
configuration files, setting up basic logging, resetting logger state, and
adjusting Dask logger levels.

eopf-cpm does not load any default logging configuration automatically anymore.
Applications and processors must configure logging explicitly, either with their
own Python logging configuration or with the helper functions shown below.

``EOConfiguration().logging__level`` is no longer enforced globally. It is only
used by triggering when ``triggering__use_basic_logging`` calls
:func:`logging.basicConfig`; JSON/YAML logging configuration files keep the
levels declared in those files. ``EOConfiguration().logging__dask_level`` is
also not enforced globally; triggering applies it by calling
:func:`~eopf.logging.log.set_dask_log_level`, and non-triggering code must call
that helper explicitly.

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

   import logging
   import os
   import os.path as osp
   from pathlib import Path

   from eopf.config.config import EOConfiguration
   from eopf.logging import (
       configure_logging_from_default,
       configure_logging_from_directory,
       configure_logging_from_file,
       install_password_filter,
       reset_logging,
       setup_basic_logging,
       set_dask_log_level,
   )

   PATH_TO_EOPF_CPM = os.getcwd()
   PATH_TO_YOUR_CONFIG_FILES = osp.abspath(os.path.join(os.getcwd(), "docs", "source", "quickstart", "demo"))


Generate your logging configuration file
----------------------------------------

Default logging configurations directory
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

eopf-cpm provides default logging configurations in
``<eopf_cpm_install_folder>/eopf/logging/conf``. These configurations are
examples and are useful for development; operational deployments should provide
their own configuration.

To load the configurations shipped with eopf-cpm:

.. jupyter-execute::

   configure_logging_from_default()

To load every JSON or YAML logging configuration from a custom folder:

.. jupyter-execute::
   :hide-output:

   path_to_logging_folder = Path(osp.join(PATH_TO_YOUR_CONFIG_FILES, "logging_conf"))
   configure_logging_from_directory(path_to_logging_folder)


Setup a basic configuration
~~~~~~~~~~~~~~~~~~~~~~~~~~~

If you want to set up a simple configuration, call
:py:func:`~eopf.logging.log.setup_basic_logging`:

.. jupyter-execute::

   from logging import INFO

   setup_basic_logging(level=INFO, format=None, file="default_log_file.log")

This is a wrapper around :func:`logging.basicConfig` that also accepts standard
logging level names. CPM also registers a custom ``PROGRESS`` level for
progress-only records:

.. jupyter-execute::

   from eopf.logging import PROGRESS_LOG_LEVEL, log_progress

   setup_basic_logging(level=PROGRESS_LOG_LEVEL)
   log_progress(42, "processor step completed")

``log_progress`` updates the process-global execution progress and emits a
progress log record. Configure these records with ``logging__progress_level``
and ``logging__progress_format``. Execution progress is monotonic: lower
percentages do not reduce the current execution progress. Use
:func:`eopf.common.set_execution_exit_code` when an execution must
return a non-zero code without raising an exception.

For processing units executed by triggering, do not set workflow percentages
from processor code. Use the processing unit ``PROCESSING_COMPLEXITY`` marker
so triggering can estimate progress from the full workflow. Triggering combines
minimal input-read weight, processing complexity, and declared output count
including ``cache`` outputs.

When triggering uses ``triggering__use_basic_logging``, the
``general_configuration.logging.level`` value is passed to this helper. That
value is not applied when loading default or custom logging configuration files.

Password filtering
~~~~~~~~~~~~~~~~~~

The old ``EOLogging`` setup always installed a password filter. With standard
Python logging, this is explicit. Use
:py:func:`~eopf.logging.log.install_password_filter` after configuring logging:

.. jupyter-execute::

   setup_basic_logging(level="INFO")
   install_password_filter()

The filter masks common key/value fields such as ``password``, ``pwd``,
``passphrase``, ``api_token``, ``username``, ``key``, ``secret`` and ``token``.
It is idempotent and is installed on the root logger, existing named loggers
and their handlers. For logging ``dictConfig`` files, you can also reference
``eopf.logging.log.PasswordFilter`` directly.

Triggering installs this filter automatically after its logging setup when
``triggering__logging_offuscate`` is true. The default is true. Set
``triggering__logging_offuscate: false`` only for controlled debugging
sessions.


Loading other logging configurations
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

If you want to use an additional configuration file:

- Create a new ``.json``, ``.yaml`` or ``.yml`` logging file. The file must
  follow the `Python logging configuration convention <https://docs.python.org/3/library/logging.config.html>`_.
- Define logger and handler levels in that configuration file.
  ``EOConfiguration().logging__level`` does not override them.
- For log files, use :py:class:`~logging.handlers.TimedRotatingFileHandler`
  with a rotation interval and backup count suited to your deployment.
- Apply the file with :py:func:`~eopf.logging.log.configure_logging_from_file`.

Example:

.. jupyter-execute::
   :hide-output:

   configure_logging_from_file(
       osp.join(PATH_TO_YOUR_CONFIG_FILES, "logging_conf", "logging_proto_s2_msi.json")
   )


Load and use your logging configuration in your code
----------------------------------------------------

After loading the configuration, create loggers with the standard logging API:

.. jupyter-execute::

   logger = logging.getLogger(__name__)

If your configuration defines named loggers, request those names directly:

.. jupyter-execute::

   logger = logging.getLogger("proto_s2_msi.radiometric")

Python loggers are indexed by name, so requesting the same logger name returns
the same logger object:

.. jupyter-execute::

   logger1 = logging.getLogger("logging_proto_s2_msi")
   logger2 = logging.getLogger("logging_proto_s2_msi")

   print(id(logger1))
   print(id(logger2))

Use the logger as any standard Python logger:

.. jupyter-execute::

   logger1.info("a random message")

   a_parameter = "text of the parameter"
   logger1.error("a random message with a parameter: %s", a_parameter)

   try:
       float("xxx")
   except Exception:
       logger1.exception("Exception encountered when converting to float")


Reset your logging configuration
--------------------------------

You can reset all registered logging configuration using:

.. jupyter-execute::

   reset_logging()


Logging with Dask
-----------------

If you want to use Dask logging with eopf-cpm, define a distributed logger as
explained in the Dask documentation:
`Debug with Dask <https://docs.dask.org/en/latest/how-to/debug.html>`_.

You can also apply the ``dask.yaml`` logging configuration file located in
``<eopf_cpm_install_folder>/eopf/logging/conf/dask.yaml``.

To adjust Dask logger levels from code, call
:py:func:`~eopf.logging.log.set_dask_log_level` explicitly. Setting
``EOConfiguration().logging__dask_level`` alone has no effect outside the
triggering runner.

.. jupyter-execute::

   set_dask_log_level("INFO")

If you want to drive the level from configuration outside triggering, read the
configuration value and pass it yourself:

.. jupyter-execute::

   if EOConfiguration().has_value("logging__dask_level"):
       set_dask_log_level(EOConfiguration().logging__dask_level)


Use example
-----------

You can also check `S2-MSI-L1 prototype <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_
and `S3-OLCI-L2 prototype <https://gitlab.eopf.copernicus.eu/proc-examples/s3-olci-l2-example/>`_
for a concrete eopf-cpm logging use.
