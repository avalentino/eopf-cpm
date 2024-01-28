.. _index:

####################################################################
EOPF CPM: Earth Observation Platform framework for python developers
####################################################################


There are three main types of cpm user: **scientists**, **developpers** and **production service users for process orchestration**
This documentation provides one user guide for each of these users:

- The :ref:`eoproduct-user-guide` aims to get you using eopf-cpm :py:class:`~eopf.product.eo_product.EOProduct` productively as
  quickly as possible. It is designed as an entry point for new users, and it provided an introduction to eopf cpm main concepts.

The :ref:`developer-guide` describe how to start and develop ``eopf`` processor or plugins.

If you are a contributor to this project, please read :ref:`contributing-guide` before starting.


For a concrete example of processor implementation, you can access and run the
`S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_
and `S3-OLCI-L2 prototype <https://gitlab.eopf.copernicus.eu/proc-examples/s3-olci-l2-example/>`_
(both prototypes are compatible with eopf-cpm version |supported_cpm_version_for_prototypes|)




Table of contents
=================
.. toctree::
   :maxdepth: 3
   :caption: For users

   Quickstart <quickstart/index>
   EOProduct User Guide <eoproduct-user-guide/index>
   Developer Guide <developer-guide/index>
   Processor orchestration guide <processor-orchestration-guide/index>
   API Reference <api/eopf>
   Product Structure and Format Definition <PSFDjan2024>
   Exceptions/Warnings <exceptions>
   Troubleshooting <troubleshooting>
   Design Justification File <djf>
   Software Reuse File <srf>
   Software Release Note <srn>

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: For EOPF CPM contributors

   Contributing Guide <contributing>

License
-------

EOPF CPM is available under the open source `Apache License`__.
