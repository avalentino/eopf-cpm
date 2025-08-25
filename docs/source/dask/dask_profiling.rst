.. _dask_profiling:

######################
Dask profiling
######################


Where the time is spend within a dask distributed computation
==============================================================

As per the dask documentation https://distributed.dask.org/en/stable/diagnosing-performance.html the
overall computation time is composed of :

  - Compute time

  - Memory usage

  - Network transfer

  - Disk transfer

  - Scheduling

  - Serialization



Compute Time
~~~~~~~~~~~~

Compute time is closely related to your code. As per any python code you can use the single thread profiler CProfile.

.. warning::

   You have to turn dask into single threaded mode without any dask distributed active.


We provide a decorator and a context manager to do single thread dask profiling of dask code : :py:class:`~eopf.dask_utils.profiler.single_thread_profiler`


Here is an example with printing the call stack:

.. code-block:: python

    from eopf.dask_utils.profiler import single_thread_profiler
    import dask.array as da

    @single_thread_profiler(limit=25, sort_by="ncalls")
    def just_a_simple_dask_func(a_parameter: int):

        # some dask computation
        x = a_parameter * da.random.random((100, 100), chunks=(25, 25))

        # Do some operations (transpose, multiply, mean)
        y = (x + x.T).dot(x).mean()

        # Trigger computation
        return y.compute()


    just_a_simple_dask_func(5)


Exporting the profiling file, to be used then with snakeviz:

.. code-block:: python

    from eopf.dask_utils.profiler import single_thread_profiler
    import dask.array as da
    from eopf.common.temp_utils import EOTemporaryFolder

    def just_an_other_simple_dask_func(a_parameter: int):

        # some dask computation
        x = a_parameter * da.random.random((100, 100), chunks=(25, 25))

        # Do some operations (transpose, multiply, mean)
        y = (x + x.T).dot(x).mean()

        # Trigger computation
        return y.compute()

    FILE_TO_WRITE_YOUR_REPORT = (EOTemporaryFolder().get() / "profiling.prof").path
    with single_thread_profiler(FILE_TO_WRITE_YOUR_REPORT):
        just_an_other_simple_dask_func(5)

    assert (EOTemporaryFolder().get() / "profiling.prof").exists()


Other classic tools can also be used such as pyspy ( https://pypi.org/project/py-spy ).
It work as external tool so no need to modify you code even thought you may stay in single threaded dask for better outcomes


Memory usage
~~~~~~~~~~~~~

Memory usage is also tied to your code but with a Dask nuance : chunks.
Indeed since the computation is split accross chunks your code will be likely to treat one chunk at a time.

Thus the work to do is to minimize the memory overhead introduced by your code to compute a chunk. Dask will also
add a memory overhead that will be discussed later.

To analyse your code memory footprint you can use memray (https://github.com/bloomberg/memray)
while processing a single chunk of data with different sizes to find out the memory curve/chunksize of your code.
This tool work externally to you code so no code modification is needed.


Network transfer and Disk transfer
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

As we will see in the next section on distributed environments network transfer can cost a lot so try to minimize the
amount of data to be shared between tasks.

Disk transfer it's an other story as hardware are extremely fast these days. Only constraint is if you need it to be
available on every worker, this would need specific setup ( S3, cephFS, NTFS) that can have very limited bandwidth.



Serialization
~~~~~~~~~~~~~~

Try to use a dask running image that already contains all the code out of the box since code serialization for each task
is pretty slow.

Also you might have de-serialization errors since cloudpickle is lazy on serialization by default and doesn't send the code by
default unless you force it.


Going Distributed
====================

When going distributed a lot of external elements are adding complexity in the equation.

The dask documentation on this topic is enough to have an idea of the tasks to perform to optimize the computation:
https://distributed.dask.org/en/stable/diagnosing-performance.html

This relies mostly on the dashboard and performance report file (activated in the eopf dask context) but you can also
use distributed.client.profile function to profile a specific computation.

You have to look at:
 * Task size vs. overhead (too many tiny tasks → scheduling overhead dominates).
 * Straggler workers (one worker slower → whole job delayed).
 * Serialization/deserialization costs → Time spent pickling/unpickling objects between workers.
 * Data movement (excessive shuffling between workers).
 * Spilling & memory contention → Workers pausing because they’re spilling to disk.
 * Unbalance tasks complexity ( must wait the big task to finish to start others)

Interpret results to distinguish between function inefficiencies vs. cluster/scheduler inefficiencies.
Tune chunk sizes, task graph, and resource allocation to find out where is the bottleneck/

Then you can then try to apply some optimization strategy : https://docs.dask.org/en/stable/optimize.html
