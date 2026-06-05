.. _dask_setup:

######################
Use Dask with eopf-cpm
######################

This page is the entry point for the CPM Dask module documentation.
It is split by reading level:

- Start with :doc:`dask_overview` for the mental model.
- Continue with :doc:`dask_context_setup` for the CPM-specific context
  structure and parameter mapping.
- Use :doc:`dask_python_usage` for Python examples.
- Use :doc:`dask_context_migration` if you still rely on removed
  cluster provisioning backends or pre-rc4 ``cluster_config`` placement
  of worker-wait and gateway-connection options.
- Continue with profiling and monitoring once the setup already works.

Dask and ``distributed`` are optional dependencies
==================================================

The base ``eopf-cpm`` installation does not require Dask or
``distributed``. Core product opening, validation, triggering payload
parsing and non-Dask execution paths can be imported without those
packages installed.

Install the ``parallel`` optional dependency group when you need Dask
arrays, Dask dataframe transformations, or a distributed client/cluster:

.. code-block:: bash

   pip install "eopf[parallel]"

For an editable checkout:

.. code-block:: bash

   pip install -e ".[parallel]"

Install ``cluster-plugin`` only when you also need Dask Gateway support:

.. code-block:: bash

   pip install -e ".[parallel,cluster-plugin]"

Without Dask installed, CPM avoids requesting xarray's Dask chunk
manager by default. If you explicitly pass Dask-specific options such as
``chunks="auto"``, use ``DaskContext``, or call helpers that create Dask
arrays/dataframes, Dask must be installed.

This is not the triggering payload guide. Triggering can instantiate
``DaskContext`` from payload ``context_managers``, but the payload syntax
is documented in :ref:`triggering-usage`.

.. toctree::
   :maxdepth: 1

   Dask Overview <dask_overview>
   Dask Context Setup <dask_context_setup>
   Dask Usage from Python <dask_python_usage>
   Dask Context Migration <dask_context_migration>
