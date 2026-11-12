.. _tracing:


Tracing
========

The tracing module provides two functions for basic tracing and continuous tracing.

Basic Tracing
--------------

The profiler function provides one parametric
decorator and a context manager, which are meant to give parallel processing feedback
and single thread profile (through ``pstats``):

- :py:func:`~eopf.tracing.profiler.single_thread_profiler`

Both profilers are available in the :py:mod:`eopf.tracing` module.

Let's import the necessary libraries:

.. jupyter-execute::

    import os
    import os.path as osp
    from eopf.config import EOConfiguration
    from eopf import open_datatree, write_datatree
    from eopf.dask_utils.profiler import single_thread_profiler

single_thread_profiler
~~~~~~~~~~~~~~~~~~~~~~

With single_thread_profiler, one gets *cProfile*
statistics (*pstats.Stats*) of the decorated function.
These statistics can be written at a specific path through the
*report_name* parameter.

.. jupyter-execute::

    @single_thread_profiler(report_name="report.dump")
    def do_something_with_dask():
        path_to_existing_zarr  = os.path.join(os.getcwd(), 'docs', \
        'source', '_data', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.zarr')
        path_to_new_zarr = os.path.join(os.getcwd(), 'docs', 'build', 'S3_OL_1_EFR.zarr')
        # Add this parameter if you want to overwrite the output of the conversion if it already exists
        target_store_config = dict(mode="w")

        # Apply reading and writing
        eopz = open_datatree(path_to_existing_zarr)
        write_datatree(eopz, path_to_new_zarr)

    do_something_with_dask()

Continuous Tracing
-------------------

For continuous tracing, one can refer to the
*dask dashboard*, usually located at http://127.0.0.1:8787/status.
If the port or address is different, just change the URL with your
specific dask running port and address.

It is recommended to use `Prometheus`_ for monitoring dask performance
over time. This module provides a default `Prometheus`_
configuration file, *prometheus-cpm.yml*, in the :py:mod:`eopf.tracing` module.

.. _dask: https://www.dask.org/
.. _Prometheus: https://prometheus.io/
