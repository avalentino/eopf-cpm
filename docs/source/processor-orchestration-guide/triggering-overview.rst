.. _triggering-overview:

###################
Triggering Overview
###################

.. spelling:word-list::

    newproduct
    SumProcessor

Triggering is the orchestration layer used to run one or several
processors from a YAML file, also called a payload. It manages the
execution chain around the processing units: opening the declared
inputs, running the workflow, and writing the declared outputs.

When you run ``eopf trigger local``, ``local`` refers only to the fact
that the triggering command itself runs on the current machine. It does
not mean the payload will necessarily use a Dask ``local`` cluster. A
Dask item in payload ``context_managers`` controls whether execution
uses local Dask resources, Dask Gateway, or an existing scheduler address.

The main information a user usually provides is:

- Processor inputs and outputs
- Processing units to be called
- Breakpoints if intermediate outputs are needed
- Other context parameters such as the Dask context

The base class :py:class:`~eopf.triggering.runner.EORunner` provides a
method that parses a payload and executes the processing unit from the
payload.

``EORunner`` runs in clean mode by default. Clean mode clears loaded
``EOConfiguration`` values and resets Python logging before the payload is
loaded, which prevents state from previous runs leaking into the next run.
Embedded callers can use ``EORunner(clean=False)`` only when the current
process configuration and logging state must be preserved deliberately.

When using ``EORunner`` directly from Python, the latest execution report
is available with ``get_report()`` after ``run`` or ``run_from_file``::

    from eopf.triggering import EORunner

    runner = EORunner()
    runner.run_from_file("payload.yaml")

    report = runner.get_report()
    print(report.status)
    print(report.overall_seconds)
    for product in report.written_products:
        print(product.product_id, product.path)

    output_paths = report.written_product_paths()

The report contains the overall duration, input opening time, per
processing-unit timing, output writing and flush timing, written product
paths, declared input/ADF/output ids and failure information when an
exception ended the run. ``get_report()`` returns the latest run only; it
is reset at the beginning of each ``run`` call.

Use ``written_product_paths()`` when you only need the filenames or URLs
of the products written by the workflow.

The report can also be formatted for logs or notebooks::

    print(report.format())

Example output::

    Workflow execution report
      workflow_id: demo-run
      status: completed
      dry_run: False
      overall: 18.42s
      input_opening: 2.31s
      processing_units: 12.84s
      output_writing: 1.08s
      output_flush: 0.42s
      errors: 0
      inputs: INPUT_L1
      adfs: DEM
      declared_outputs: OUTPUT_L2
      units:
        - Calibration.1: processing=8.76s, output_writing=0.64s, outputs=slcs
        - ReferenceDEM.2: processing=4.08s, output_writing=0.44s, outputs=DEM
      written_products:
        - OUTPUT_L2: s3://bucket/output/product.zarr (unit=ReferenceDEM.2, output=DEM, engine=zarr, write=1.50s)

.. warning::

    All relative paths in the payload file will be resolved using the
    working directory.

.. note::

    If not provided in the ``eopf trigger local`` command, the working
    directory is set to the payload file parent directory automatically.
    Thus all relative paths are resolved using the payload directory.

How to read a payload
=====================

If you are discovering triggering, the easiest way to read a payload is:

- ``io`` declares the inputs, outputs and ADFs that the run can use.
- ``workflow`` declares the processing steps and how data moves between them.
- triggering opens the declared inputs, runs the workflow, then writes
  the declared outputs.
- ``workflow_callbacks`` can attach Python functions to workflow events
  such as setup, before/after each unit, unit errors and teardown.

In practice, most users only need three parts at first:

- ``general_configuration`` for logging and a few runtime options
- ``workflow`` for the processing steps
- ``io`` for the input and output products

How data flows through a payload
================================

Each workflow step reads named inputs and produces named outputs.
Triggering connects them with identifiers:

- ``io.input_products[*].id`` names a product that will be opened before
  the workflow starts.
- ``workflow[*].inputs`` maps a processing-unit input name to either an
  input product id or a previous workflow output.
- ``workflow[*].outputs`` maps a processing-unit output name to either
  an output product id, an intermediate workflow output, or ``cache``.

When a processing unit returns several iterable output streams, triggering
consumes them during output writing according to
``triggering__output_generator_consumption``. Regular outputs are submitted
first. The default ``round_robin`` mode randomly selects the next active stream.
Set ``output_order`` to request one item per active stream in output declaration
order, or ``exhaustive`` to consume one stream fully before the next.

The most common cases are:

- ``INPUT_ID``: read from ``io.input_products``
- ``OUTPUT_ID``: write to ``io.output_products``
- ``step_name.output_name``: reuse an output from an earlier workflow step
- ``cache``: store an intermediate result temporarily on disk, then reload it

Common user tasks
=================

Most users start with one of these situations:

- Run one processing unit on one input product and write one output product.
- Chain two or three processing units with an intermediate result.
- Read products from SAFE or CPM Zarr.
- Write a single file output or a folder of outputs.
- Pass runtime parameters to the processing unit with ``parameters``.
- Enable validation or EOQC once the basic workflow already works.

You usually do not need these features at first:

- ``product_convention`` for custom product metadata semantics
- ``external_modules`` for dynamic imports
- advanced Dask context tuning beyond the cluster or client setup
  required by your processor
- breakpoints
- workflow callbacks
- regex-based output routing
- Kafka or web-based triggers

If your processor relies on Dask, you still need to declare the
appropriate ``DaskContext`` item in payload ``context_managers``.
Triggering does not create that execution context automatically for you
if not asked in the payload.

Next steps
==========

- For a first end-to-end example, go to :doc:`triggering-quickstart`.
- For the full schema, go to :doc:`triggering-payload-reference`.
- For common errors, go to :doc:`triggering-troubleshooting`.
