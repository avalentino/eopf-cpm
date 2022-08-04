Progress
========

We provide the developpers 3 ways of printing a progress bar, available in the :py:file:`eopf.tracing.progress` module. 
The :py:funcName:`eopf.tracing.progress.distributed_progress` and :py:funcName:`eopf.tracing.progress.local_progress` are 
function wrappers for dask provided progress functionalities; for dask distributed and local processing respectively . 
However, the :py:class:`~eopf.tracing.progress.EOProgress` is in house implementation of a progress bar, which is meant to
provide one singe progress bar as oposed to the dask implementations which provide multiple progress bars at the same time.


distributed_progress & local_progress
------------------------------------------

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

To in order to achive an accurate progress bar we provide the user with a report on the time execution of each step.
Thus, we recommed that the code should be run multiple times, and the report analysed before setting up the step progresses.

The EOProgress is configurable, such that developper can adjuts it to its need:
- each step completed progress is configurable, defaults to 1
- the sum of all completed progresses is configurable, defaults to 100
- the length in characters of the progress is configurable, defaults to 100
- the location to be written of the time report is configurable, defaults to ./eopf/tracing/progress.log  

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