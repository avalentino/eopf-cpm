.. _tracing:


Tracing
========

The tracing module provides two functions for basic tracing and continuous tracing.

Basic Tracing
--------------

The profiler function provides two parametric
decorators, which are meant to give parallel processing feedback
(through `dask`_) and single thread profile (through ``pstats``):

- :py:func:`~eopf.tracing.profiler.dask_profiler`
- :py:func:`~eopf.tracing.profiler.single_thread_profiler`

Both profilers are available in the :py:mod:`eopf.tracing` module.

Let's import the necessary libraries:

.. jupyter-execute::

    from eopf.tracing import dask_profiler, single_thread_profiler

    import os
    import os.path as osp
    from eopf.store.safe import EOSafeStore
    from eopf.store.zarr import EOZarrStore
    from eopf.store.convert import convert
    from eopf.common.constants import OpeningMode
    from eopf.common.file_utils import AnyPath
    from eopf.tracing import dask_profiler, single_thread_profiler

dask_profiler
~~~~~~~~~~~~~

Any function can be decorated with the :py:func:`~eopf.tracing.profiler.dask_profiler`.
After the execution of the actual function, the user gets a `dask`_ generated report in html format.
When executing the code in an interactive IPython console, the html report is automatically loaded.

.. jupyter-execute::

    @dask_profiler(report_name="demo/default_cluster.html")
    def s3_safe_to_local_zarr():
        path_to_safe  = os.path.join(os.getcwd(), 'docs', \
        'source', '_data', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3')
        path_to_zarr = os.path.join(os.getcwd(), 'docs', 'build', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.zarr')
        # Add this parameter if you want to overwrite the output of the conversion if it already exists
        target_store_config = dict(mode=OpeningMode.CREATE_OVERWRITE)

        # Apply conversion
        convert(path_to_safe, path_to_zarr, target_store_kwargs=target_store_config)

By default, the :py:func:`~eopf.tracing.profiler.dask_profiler` runs on a predefined dask cluster.
However the user can request a specific cluster configuration
through the decorator's parameters: ``n_workers`` and ``threads_per_worker``.
See the example below.

.. jupyter-execute::

    @dask_profiler(
        n_workers=4,
        threads_per_worker=2,
        report_name="user_defined_cluster.html")
    def s3_safe_to_local_zarr():
        path_to_safe  = os.path.join(os.getcwd(), 'docs', \
        'source', '_data', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3')
        path_to_zarr = os.path.join(os.getcwd(), 'docs', 'build', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.zarr')
        # Add this parameter if you want to overwrite the output of the conversion if it already exists
        target_store_config = dict(mode=OpeningMode.CREATE_OVERWRITE)

        # Apply conversion
        convert(path_to_safe, path_to_zarr, target_store_kwargs=target_store_config)

It is possible to disable the display of the html report, even in
an IPython interactive console, by
setting the parameter *display_report* to false.

The *report_name* parameter can be set such that the report can be
written at any particular path.

The user can also disable the decorator by setting the *enable*
parameter to false. This allows to leave the decorator syntax in place
without modifying the functionality of the decorated function.

single_thread_profiler
~~~~~~~~~~~~~~~~~~~~~~

With single_thread_profiler, one gets *cProfile*
statistics (*pstats.Stats*) of the decorated function.
These statistics can be written at a specific path through the
*report_name* parameter.

.. jupyter-execute::

    @single_thread_profiler(report_name="report.dump")
    def s3_safe_to_local_zarr():
        path_to_safe  = os.path.join(os.getcwd(), 'docs', \
        'source', '_data', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3')
        path_to_zarr = os.path.join(os.getcwd(), 'docs', 'build', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.zarr')
        # Add this parameter if you want to overwrite the output of the conversion if it already exists
        target_store_config = dict(mode=OpeningMode.CREATE_OVERWRITE)

        # Apply conversion
        convert(path_to_safe, path_to_zarr, target_store_kwargs=target_store_config)

    stats = s3_safe_to_local_zarr()

One can further manipulate the stats. For example, the code
can strip the directory path from python functions, such that one can observe the functions more easily. Also, the statistics are ordered according to the total time spent in a function.

.. code-block:: python

    stats.strip_dirs().sort_stats('tottime').print_stats()

It is possible to use both profilers at the same time.
The ``single_thread_profiler`` must be the first one.

.. code-block:: python

    @single_thread_profiler(report_name="stats_report.dump")
    @dask_profiler(report_name="dask_report.html")
    def s3_to_nc():
        ...

    stats = s3_to_nc()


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
