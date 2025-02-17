.. _index:

####################################################################
EOPF-CPM: Earth Observation Platform framework for python developers
####################################################################

The **EOPF Core Python Modules (EOPF-CPM)** is python package gathering the best-in-class open-source python modules in
a harmonized framework intended for the development of image processors. Particularly the re-engineering of the
operational Level-0, Level-1 and Level-2 processors for the instruments on-board of the Copernicus
`Sentinel-1 <https://sentinels.copernicus.eu/web/sentinel/missions/sentinel-1>`_,
`Sentinel-2 <https://sentinels.copernicus.eu/web/sentinel/missions/sentinel-2>`_ and
`Sentinel-3 <https://sentinels.copernicus.eu/web/sentinel/missions/sentinel-3>`_ (Land) missions.

It is providing features such as:

- A generic product representation EOProduct compatible with the UNIDATA CDM model with utilities library allowing:
   * Writing an EOProduct to different external representations, formats and file systems.
   * Reading an EOProduct from different external representations including the legacy file format (mostly SAFE).
- Distributed and parallel computing based on Dask.
- Logging and tracing tools.
- Processors triggering and workflows definition.

You can find below the roadmap with incoming improvements of eopf-cpm:

.. figure:: _static/roadmap_cpm.png
    :width: 1200
    :height: 500
    :align: center
    :alt: eopf.product module

    eopf-cpm roadmap


Table of contents
=================
.. toctree::
   :maxdepth: 3
   :caption: For users

   Quickstart <quickstart/index>
   EOProduct User Guide <eoproduct-user-guide/index>
   Developer Guide <developer-guide/index>
   Processor orchestration guide <processor-orchestration-guide/index>
   How to use Dask in eopf-cpm ? <dask>
   Quality Control Processor <qualitycontrol/index>
   Available Configuration Parameters <conf-params>
   API Reference <api/eopf>
   Product Structure and Format Definition <PSFD/index>
   Exceptions/Warnings <exceptions>
   Troubleshooting <troubleshooting>
   Design Justification File <djf>
   Software Reuse File <srf>
   Software Release Note <srn>

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: For eopf-cpm contributors

   Contributing Guide <contributing>


License
-------

EOPF CPM is available under the open source `Apache License`__.

__ https://www.apache.org/licenses/LICENSE-2.0.html
