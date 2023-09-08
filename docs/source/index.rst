EOPF CPM: Earth Observation Platform framework for python developers
====================================================================

.. include:: introduction.rst

The **Core Python Modules ( CPM )** framework comes with the main following modules and packages:

:py:mod:`eopf.product`:
   Provides a homogeneous access interface to the legacy Copernicus products and
   convenience functions for reading and writing of new structured :py:class:`~eopf.product.eo_product.EOProduct`.

   .. figure:: _static/eoproduct_module.png
      :width: 700
      :align: center
      :alt: eopf.product module

      eopf.product module

:py:mod:`eopf.store`:
   Provides convenience functions for reading and writing of new structured
   :py:class:`~eopf.product.eo_product.EOProduct`.

:py:mod:`eopf.exceptions.errors`:
   Provides exceptions relatives to CPM errors.

:py:mod:`eopf.exceptions.warnings`:
   Provides warnings relatives to CPM warnings.

:py:mod:`eopf.computing`:
   Provides to the processor developers a homogeneous API allowing
   the implementation of the parallelism features whatever the used execution context.
   Each EOProcessor takes in input an EOProduct and produces in output an EOProduct.

   .. figure:: _static/eopf_computing_module.png
      :width: 700
      :align: center
      :alt: eopf.computing module

      eopf.computing module

:py:mod:`eopf.triggering`:
   Allows the definition of the processor workflow, set of processing units to be processed,
   as well as its triggering and the configurations needed by the processing units.

   .. figure:: _static/eopf_triggering_module.png
      :width: 700
      :align: center
      :alt: eopf.triggering module

      eopf.triggering module

:py:mod:`eopf.logging`:
   Provides a simple and consistent interface to the logging system.
:py:mod:`eopf.tracing`:
   Provides a simple and homogeneous interface to the tracing system.
:py:mod:`eopf.numerical`:
   Provides a set of helper functions for the image and signal processing.
:py:mod:`eopf.qualitycontrol`:
   Provides a generic :py:class:`~eopf.qualitycontrol.eo_qc_processor.EOQCProcessor` that allows applying a series of
   quality control checks on the re-engineered processor’s output products.

   .. figure:: _static/eopf_qc_module.png
      :width: 700
      :align: center
      :alt: eopf.qualitycontrol module

      eopf.qualitycontrol module

The :ref:`eoproduct-user-guide` aims to get you using eopf EOProducts productively as quickly as possible.
It is designed as an entry point for new users, and it provided an introduction to eopf cpm main concepts.

The :ref:`developer-guide` describe how to start and develop ``eopf`` processor or plugins.

If you are a contributor to this project, please read :ref:`contributing-guide` before starting.

License
-------

EOPF CPM is available under the open source `Apache License`__.

__ https://www.apache.org/licenses/LICENSE-2.0.html

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: For users

   Installation <installation>
   Dask Configuration <dask>
   Exceptions/Warnings <exceptions>
   EOProduct User Guide <eoproduct-user-guide/index>
   EOProcessors Orchestration Guide <orchestration-guide/index>
   Developer Guide <developer-guide/index>
   API Reference <api/eopf>
   Design Justification File <djf>
   Software Reuse File <srf>
   Software Release Note <srn>


.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: For EOPF CPM contributors

   Contributing Guide <contributing>
   GitHub repository <https://github.com/CSC-DPR/eopf-cpm>
