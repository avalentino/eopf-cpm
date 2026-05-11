.. _dask_overview:

#############
Dask Overview
#############

What this section is about
==========================

This section documents the standalone Dask integration layer of
``eopf-cpm``. It explains what CPM adds on top of Dask and how to use
the CPM Dask context from Python or from another CPM component such as
triggering.

This section does not document the triggering payload itself.
If you are editing a trigger payload, see :ref:`triggering-usage` for
the YAML structure and use this section to understand the meaning of the
``dask_context`` fields.


What Dask is used for in CPM
============================

Dask is an optional parallel execution backend used by ``eopf-cpm`` when
a processor or workflow needs chunked or distributed computation.
``eopf-cpm`` can be imported and used without Dask for non-Dask paths.

At a high level:

- the client submits the computation
- the scheduler coordinates the work
- the workers execute the tasks

In CPM, Dask is commonly used to run chunked array processing in
parallel, either on a local machine or on a remote cluster.

Install the ``parallel`` extra to enable these paths:

.. code-block:: bash

   pip install "eopf[parallel]"

.. figure:: ../_static/v3_dask_overview.png
   :width: 860
   :align: center
   :alt: V3 overview of Dask in EOPF CPM

   Chunked arrays stay lazy until a compute or write operation triggers
   execution through the CPM Dask context, scheduler and workers.


What CPM adds on top of Dask
============================

``eopf-cpm`` does not replace Dask. It wraps Dask in a convenience
layer:

- :py:class:`~eopf.dask_utils.dask_context_manager.DaskContext` creates
  and closes the cluster and client in a context manager
- CPM-specific options are handled on top of the upstream Dask APIs
- the same configuration structure can be reused from EOConfiguration or
  from the triggering payload ``dask_context`` section

In practice there are three kinds of parameters:

1. CPM-specific parameters interpreted by ``eopf-cpm``
2. parameters passed to the cluster constructor
3. parameters passed to :py:class:`~distributed.Client`

This is why the CPM docs explain the structure and the CPM
behavior, while the detailed meaning of forwarded parameters still comes
from the upstream Dask and Distributed documentation.


How to read the rest of the guide
=================================

- Read :doc:`dask_context_setup` if you need to know where a parameter
  should go and which keys are CPM-specific.
- Read :doc:`dask_python_usage` if you want concrete Python examples.
- Read :ref:`triggering-usage` if you want to embed the same setup in a
  triggering payload.
