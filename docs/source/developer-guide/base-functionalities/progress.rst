.. _progress:


Progress
========

We provide the developers 3 ways of printing a progress bar, available in the
:py:mod:`eopf.tracing.progress` module.
The :py:func:`~eopf.tracing.progress.distributed_progress` and
:py:func:`~eopf.tracing.progress.local_progress` are
function wrappers for dask provided progress functionalities; for dask
distributed and local processing respectively .
However, the :py:class:`~eopf.tracing.progress.EOProgress` is a built-in
implementation of a progress bar, which is meant to
provide one singe progress bar as opposed to the dask implementations which
provide multiple progress bars at the same time.


distributed_progress & local_progress
-------------------------------------

These are decorators that can be easily used to wrap any dask function, as exemplified below
On the stdout multiple progress bars will be shown.


    .. code-block:: python

        @distributed_progress
        def a_dask_function():
            ...
            ...

        @local_progress
        def a_dask_function():
            ...
            ...


EOProgress
------------------------------------------

The EOProgress should be used in a with context, as exemplified below:

    .. code-block:: python

        with Progress().cfg() as p:
            for i in range(10):
                time.sleep(0.5)
                p.step(step_progress=10)

In order to achieve an accurate progress bar we provide the user with a report on the execution time for each step.
Thus, we recommend that the code should be run multiple times, and the report analyzed before setting up the step progresses.

The EOProgress is configurable, such that developer can adjust it to its need:
    
* Each step completed progress is configurable, default is set to 1.
* The sum of all completed progresses is configurable, default is set to 100.
* The length in characters of the progress is configurable, defaults to 100.
* The location to be written of the time report is configurable, defaults to *./eopf/tracing/progress.log*

    .. code-block:: python

        def a_func():
            time.sleep(0.5)
            Progress().step("first", step_progress=5)
            time.sleep(1)
            Progress().step("second", step_progress=10)
            time.sleep(2)
            Progress().step("second", step_progress=20)
            time.sleep(4)
            Progress().step("second", step_progress=40)
            time.sleep(2.5)
            Progress().step("second", step_progress=25)


        with Progress().cfg():
            a_func()
