.. _triggering-quickstart:

######################
Triggering Quick Start
######################

This page shows the smallest useful payloads and how to read the links
between ``io`` and ``workflow``.

One-step payload
================

The smallest useful payload looks like this:

.. code-block:: yaml

    ---
    id: my-local-run

    workflow:
      - name: my_step
        module: my_package.my_processor
        processing_unit: MyProcessingUnit
        inputs:
          l1: INPUT_L1
        outputs:
          l2: OUTPUT_L2

    io:
      input_products:
        - id: INPUT_L1
          path: ./input_product.zarr
          engine: cpm_zarr

      output_products:
        - id: OUTPUT_L2
          path: ./output_product.zarr
          engine: cpm_zarr
          writer_params:
            mode: w

Run it locally with:

.. code-block:: bash

    eopf trigger local ./trigger.yaml

The optional top-level ``id`` is copied to ``triggering__id`` unless that
configuration value is set explicitly. It appears in startup logs and
OpenTelemetry workflow spans, which helps correlate one payload run across
logs and traces.

Here, ``local`` means that the triggering command is executed on the
current machine. It does not force a Dask ``local`` cluster. If the
payload contains a Dask item in ``context_managers``, that item still
decides the underlying Dask resources.

``eopf trigger local`` runs in clean mode: it clears loaded
``EOConfiguration`` values and resets Python logging before loading the
payload.

The identifiers are what connect the payload together:

- ``INPUT_L1`` is declared in ``io.input_products``.
- ``workflow[0].inputs.l1`` tells the processing unit to use that input.
- ``OUTPUT_L2`` is declared in ``io.output_products``.
- ``workflow[0].outputs.l2`` tells triggering where to write the result.

Logging Setup
=============

Triggering supports three logging setup modes. Choose one mode per payload:

.. code-block:: yaml

    # Simple console logging through logging.basicConfig
    general_configuration:
      logging:
        level: INFO
      triggering__use_basic_logging: true

.. code-block:: yaml

    # Default logging configuration files shipped with eopf-cpm
    general_configuration:
      triggering__load_default_logging: true

.. code-block:: yaml

    # Custom Python logging configuration files
    logging:
      - ./logging.json

Do not combine ``triggering__use_basic_logging`` with
``triggering__load_default_logging`` or a top-level ``logging`` list.
``general_configuration.logging.level`` is only used by
``triggering__use_basic_logging``. It does not override levels from default or
custom logging configuration files.
Triggering installs the EOPF password filter after any of these logging setup
modes by default. Set
``general_configuration.triggering__logging_offuscate: false`` only when
unmasked logs are explicitly needed for local debugging.

Two-step payload
================

A two-step payload can prepare data first, then process it:

.. code-block:: yaml

    workflow:
      - name: prepare
        module: my_package.prepare
        processing_unit: PrepareUnit
        inputs:
          raw: INPUT_RAW
        outputs:
          prepared: cache

      - name: process
        module: my_package.process
        processing_unit: ProcessUnit
        inputs:
          l1: prepare.prepared
        outputs:
          l2: OUTPUT_L2

In this example:

- the first step reads ``INPUT_RAW``
- the output named ``prepared`` is written to the temporary cache
- the second step reads it through ``prepare.prepared``
- the final result is written to ``OUTPUT_L2``

CLI triggers
============

Multiple command line tools are provided inside the ``eopf`` command.
For example:

.. code-block:: bash

    eopf trigger

This shows the available commands to trigger a processing unit from a
YAML payload.

Available commands are:

* **eopf kafka-consumer**: run an asynchronous message consumer from the specified kafka server and topic
* **eopf web-server**: run an asynchronous web server exposed to the specified host and port
* **eopf trigger**: load a yaml file as payload following the triggering schema

  - **kafka**: send a message with the given payload yaml file to the specified kafka server and topic
  - **request**: send a post request with the given payload to the given web server
  - **local**: run :py:meth:`~eopf.triggering.abstract.EOTrigger.run`
    on the current machine with the given payload YAML data; payload
    ``context_managers`` still control runtime contexts such as Dask

Further examples
================

To have a concrete use example of the triggering file, please check
`S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_
and
`S3-OLCI-L2 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s3-olci-l2-example/>`_.
The triggering files of both prototypes are located in their respective
``eopf_triggering`` folder.
