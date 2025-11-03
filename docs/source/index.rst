.. _index:

####################################################################
EOPF-CPM: Earth Observation Platform framework for python developers
####################################################################

The **EOPF Core Python Modules (EOPF-CPM)** is python package gathering the best-in-class open-source python modules in
a harmonized framework intended for the development of image processors.

It is providing features such as:

- A generic product representation EOProduct compatible with the UNIDATA CDM model with utilities library allowing:
   * Writing an EOProduct to different external representations, formats and file systems.
   * Reading an EOProduct from different external representations including the legacy file format (mostly SAFE).
- Distributed and parallel computing based on Dask.
- Logging and tracing tools.
- Processors triggering and workflows definition.


Table of contents
=================
.. toctree::
   :maxdepth: 3
   :caption: For users

   Quickstart <quickstart/index>
   Command Line Tools <command-line-tools>
   EOProduct User Guide <eoproduct-user-guide/index>
   Developer Guide <developer-guide/index>
   Processor orchestration guide <processor-orchestration-guide/index>
   Dask in eopf-cpm <dask/index>
   Quality Control Processor <qualitycontrol/index>
   How to configure eopf-cpm <configuration>
   Available Configuration Parameters <conf-params>
   How to configure logging with eopf-cpm <logging>
   Product Structure and Format Definition <PSFD/index>
   Troubleshooting and Exceptions/Warnings <troubleshooting>
   Design Justification File <djf>
   Software Reuse File <srf>
   Software Release Note <srn>


.. only:: html

   .. toctree::
      :maxdepth: 2
      :caption: API

      API Reference <api/eopf>

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: For eopf-cpm contributors

   Contributing Guide <contributing>


License
-------

EOPF CPM is available under the open source `Apache License`__.

__ https://www.apache.org/licenses/LICENSE-2.0.html
