.. _datatree_analyser:

Datatree Analyser
=============

Overview
--------

The ``datatree_analyser`` module is a utility designed to evaluate
Dask cluster configuration and chunking strategy for ``xarray.DataTree`` data.

It estimates:
- minimum efficient chunk size
- minimum useful dataset size
- maximum supported number of workers

This helps avoid:
- memory overload
- excessive task scheduling overhead
- poor parallel performance

Purpose
-------

The analyser checks whether data chunking and tree structure are compatible
with the current Dask configuration, and reports anomalies such as:
- chunks that are too small
- chunks that are too large
- arrays that are too small
- an overly large datatree structure

Command line usage
------------------

.. code-block:: text

    eopf analyse product_datatree --mode Full --max_chunk_size 500 --max_node 10

    eopf analyse product_datatree --mode Full --max_chunk_size 500 --min_chunk_size 100 --max_node 10 --min_array_size 100

    eopf analyse product_datatree --mode TooSmallChunks|TooBigChunks --min_chunk_size 100 --max_chunk_size 500

Python usage
------------

Available functions
^^^^^^^^^^^^^^^^^^^

- ``estimate_limit_from_dask_conf()``
- ``DaskAnalyzerData``
- ``TooSmallChunksRule``
- ``TooBigChunksRule``
- ``TooSmallArrayRule``
- ``TooMuchNodeRule``

Usage
^^^^^

.. code-block:: python

    from eopf.dask_utils.dask_helpers import estimate_limit_from_dask_conf
    from eopf.dask_utils.datatree_analyser import (
        DaskAnalyzerData,
        TooMuchNodeRule,
        TooSmallChunksRule,
        TooBigChunksRule,
        TooSmallArrayRule,
    )
    from eopf.dask_utils.dask_context_utils import init_from_eo_configuration
    conf = EOConfiguration()
    conf.clear_loaded_configurations()
    conf.load_dict(
        {"dask_context": {
            "cluster_type": "local",
            "cluster_config": {
                "threads_per_worker": 2,
                "n_workers": 6,
                "memory_limit": "12GiB"
            },
        },
        }
    )
    init_from_eo_configuration()
    min_array_size, min_chunk_size, max_chunk_size, max_node = estimate_limit_from_dask_conf(conf)

    rules = [
        TooMuchNodeRule(max_node=max_node),
        TooSmallChunksRule(min_mb=min_chunk_size),
        TooBigChunksRule(max_mb=max_chunk_size),
        TooSmallArrayRule(min_mb=min_array_size),
    ]

    engine = DaskAnalyzerData(rules)
    anomalies = engine.analyse(dt)

Output
------

The analyser returns:
- minimum array size
- minimum chunk size
- maximum chunk size
- maximum number of nodes

It also produces a list of anomaly descriptors for each dataset node.

Example log output
^^^^^^^^^^^^^^^^^^

- ``INFO:eopf.dask_utils.datatree_analyser:AnomalyDescriptor(level='warning', rule='too_much_node', node_path=None, variable='root', message='The node number is too big for Dask', details={'current_node_size': 4, 'target_node_size': 3})``
- ``INFO:eopf.dask_utils.datatree_analyser:AnomalyDescriptor(level='warning', rule='too_small_chunks', node_path='/raw', variable='data2', message='Chunks are too small < 50 Mb (too many tasks)', details={'size_mb': 0.75})``
- ``INFO:eopf.dask_utils.datatree_analyser:AnomalyDescriptor(level='warning', rule='too_big_chunks', node_path='/analysis', variable='data1', message='Chunks are too big > 491.52 Mb (out of memory risk)', details={'size_mb': 2299.51})``

Notes
-----

- The analyser relies on Dask configuration values defined in the project
  configuration.
- The thresholds are computed from the cluster configuration and are therefore
  adaptive to the current Dask environment.
- The module is extensible: add new rules by inheriting from
  ``AnalysisRule``.
