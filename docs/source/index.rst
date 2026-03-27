.. _index:

####################################################################
EOPF-CPM: Earth Observation Platform framework for python developers
####################################################################

The **EOPF Core Python Modules (EOPF-CPM)** is python package gathering the best-in-class open-source python modules in
a harmonized framework intended for the development of image processors.

It is providing features such as:

- An EOProduct concept: an Xarray DataTree with a cpm extension, content enforcement tools, conversion framework.
- Distributed and parallel computing based on Dask.
- Logging and tracing tools.
- Processors triggering and workflows definition.


**Welcome to the V3 version of CPM**



Table of contents
=================

.. toctree::
   :maxdepth: 1
   :caption: V3

   Roadmap <v3/roadmap>
   Datatree migration guide <v3/migration_datatree>
   OpeningInfo migration guide <v3/opening_mode_migration>
   Processor developer migration guide <v3/computing_migration>
   Conversion migration guide <v3/convert_migration>
   Product reading/writing migration guide <v3/store_migration>
   Triggering migration guide <v3/triggering_migration>
   Zarr V3 migration guide <v3/zarrv3_migration>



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



*CPM V3 — Building on standards. Designed for the future.*

__ https://www.apache.org/licenses/LICENSE-2.0.html
