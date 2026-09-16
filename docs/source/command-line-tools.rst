.. _command:

######################
Command line tools
######################


List of available command line tools
============================================


All the command line tools are available using the 'eopf' command :

Standalone commands configure basic console logging using ``logging__level``,
or ``INFO`` when it is not configured. The ``trigger`` command is an exception:
triggering keeps its own payload-driven logging setup. The ``trigger validate``
subcommand uses basic console logging like standalone commands.

.. code-block:: text

    Usage: eopf [OPTIONS] COMMAND [ARGS]...

      CPM Command line tools

      CPM Version 2.6.2

    Options:
    --version  Show the version and exit.
    --help     Show this message and exit.

    Commands:
    convert         Convert a product to an other format
    kafka-consumer  Get and load_file messages from kafka an execute EOTrigger
    merge           Merge multiples S2 L1C or S2 L2A products into a single...
    model           CLI commands for pydantic model handlings
    qualitycontrol  CLI commands to run EOQC processor
    trigger         CLI commands to trigger EOProcessingUnit
    validate        Validate a product
    web-server      Run web services to run EOTrigger with post payload



convert
~~~~~~~~

.. code-block:: text

    Usage: eopf convert [OPTIONS] SOURCE_PATH TARGET_PATH

      Convert a product to another format.

      CPM Version 3.0.0rc4

    Options:
      --version                       Show the version and exit.
      --target-engine TEXT            Target engine to use for output.
      --mapping-folder PATH           Alternative mapping folder. If relative,
                                      relative to the current working directory.
      --naming-strategy [given|product_name|product_id]
                                      Naming strategy: GIVEN = keep target_path as
                                      given, PRODUCT_NAME = target_path /
                                      product.name + engine extension, PRODUCT_ID =
                                      target_path / product.id + engine extension.
      --use-dask-config               Use the Dask context configured in
                                      EOConfiguration unless a Dask client
                                      already exists.
      --stage-source                  Download the source product to a local
                                      temporary folder before converting. Useful for
                                      S3 sources.
      --stage-output                  Write the converted product to a local
                                      temporary folder first, then upload to the
                                      target path. Useful for S3 targets.
      --source-s3-alias TEXT          Secret alias for source S3 credentials
                                      (resolved via SecretsManager).
      --output-s3-alias TEXT          Secret alias for output S3 credentials
                                      (resolved via SecretsManager).
      --help                          Show this message and exit.


kafka-consumer
~~~~~~~~~~~~~~

.. warning::

  Deprecated. No guarantee provided on this code.

.. code-block:: text

    Usage: eopf kafka-consumer [OPTIONS]

    Get and load_file messages from kafka an execute EOTrigger

    Options:
        --kafka-server TEXT  Kafka services information (default 127.0.0.1:9092)
        --kafka-topic TEXT   Kafka topic (default 'run')
        --help               Show this message and exit.


merge
~~~~~~~~~~~~~~

.. code-block:: text

    Usage: eopf merge [OPTIONS] PRODUCTS_PATH OUTPUT_PRODUCT

    Merge multiples S2 L1C or S2 L2A products into a single one

    Args:
        products_path = Directory to the zarrs eoproducts
        output_product = Product to write the result to
        [--sanity-check] = Do a quality check on the result
        [--allow-missing-tiles] = Allow for missing tiles, will be filled with 0
        [--overwrite] = Allows overwriting an existing output product

    Options:
        --sanity-check
        --allow-missing-tiles
        --overwrite
        --help  Show this message and exit.

model
~~~~~~~~


.. code-block::

    Usage: eopf model [OPTIONS] COMMAND [ARGS]...

    CLI commands for pydantic model handlings

    CPM Version 2.6.2

    Options:
        --help  Show this message and exit.

    Commands:
        create    Generate the json model of a product
        generate  Generate a dummy Zarr product from a model
        validate  Validate a product against its model

.. code-block::

    Usage: eopf model create [OPTIONS] SOURCE_PATH

    Generate the json model of a product

    CPM Version 2.6.2

    Args:

        source_path = Source product

        [target_path] = json file to write to, if not provided will take the
        product_type.json along the product

    Options:
        --target-path PATH
        --help              Show this message and exit.

.. code-block::

    Usage: eopf model generate [OPTIONS] [PRODUCT_TYPE]

    Generate a dummy Zarr product from a model

    CPM Version 2.6.2

    Args:

        [product_type] = Product type used to select an installed model.

    Options:
        --target-path PATH
        --model-path PATH
        --processing-version TEXT
        --model-version TEXT
        --overwrite                 Overwrite the target Zarr if it already exists.
        --help                      Show this message and exit.

    Examples:

        eopf model generate S02MSIL1C --target-path dummy.zarr

        eopf model generate S02MSIL1C --processing-version 1.0.0 \
            --model-version 1.2.0 --target-path dummy.zarr

        eopf model generate --model-path S02MSIL1C_pv1.0.0_mv1.0.0.json \
            --target-path dummy.zarr

    Notes:

        Without --model-path, PRODUCT_TYPE is mandatory and the installed
        model repository is searched using the same product_type,
        processing_version and model_version selection rules as model
        validation.

        The output is written with engine cpm_zarr. The default write mode is
        w-, so an existing Zarr store is not replaced unless --overwrite is
        provided.

.. code-block::

    Usage: eopf model validate [OPTIONS] SOURCE_PATH

    Validate a product against its model

    CPM Version 2.6.2

    Args:

        source_path = Source product

        [model_path] = json file to read model from, if not provided takes the
        official ones

    Options:
        --model-path PATH
        --help             Show this message and exit.


qualitycontrol
~~~~~~~~~~~~~~

.. code-block:: text

    Usage: eopf qualitycontrol check [OPTIONS] PRODUCT_PATH

    Request the OLQC check on zarr eoproduct/eocontainer

    Args:
        product_path = Path to the zarr eoproduct
        [--output-product] = Product to write the result to, if not not written
        [--output-report] = Report to write to, if not not written
        [--config-folder] = Base config folder,  if not default used
        [--add-config-folder] = Additional config folder to use

    Options:
        --output-product PATH
        --output-report PATH
        --config-folder PATH
        --add-config-folder PATH
        --help                    Show this message and exit.


trigger
~~~~~~~~~~~~~~

.. warning::

  Kafka mode is deprecated. No guarantee provided on this mode.


.. code-block:: text

    Usage: eopf trigger [OPTIONS] COMMAND [ARGS]...

    CLI commands to trigger EOProcessingUnit

    Options:
        --help  Show this message and exit.

    Commands:
        kafka      Trigger a specific EOProcessingUnit on the target kafka...
        local      Run the payload on the current machine from the given...
        request    Trigger a specific EOProcessingUnit on the target web server...
        tasktable  Request the tasktable description from module_name/pu_name
        validate   Validate a triggering payload

.. code-block:: text

    Usage: eopf trigger local [OPTIONS] YAML_DATA_FILE

    Run the payload on the current machine from the given YAML data

    This command only selects where triggering itself is executed.
    It does not force local Dask resources: payload context_managers decide
    whether a Dask context or any other runtime context is entered.

    If working dir is not provided the working directory will be set to the YAML_DATA_FILE.parent.
    Thus all relative path in the YAML_DATA_FILE will be resolved using the working dir.

    Options:
        --working-dir PATH
        --help  Show this message and exit.


.. code-block:: text

    Usage: eopf trigger validate [OPTIONS] PAYLOAD_FILE

    Validate a triggering payload at the selected level.

    Options:
        --level [structure|workflow|preflight]
                            Validation level. [default: structure]
        --working-dir PATH  Working directory for workflow/preflight validation;
                            defaults to the payload directory.
        --help              Show this message and exit.

Running ``eopf trigger validate`` without arguments displays the full help and
returns exit code ``2``. Explicit ``--help`` displays help and returns ``0``.
Neither invocation starts validation. A payload file is required to validate.

Validation levels:

* ``structure`` checks YAML syntax, inline section structure, required fields,
  and types. Referenced sections remain unopened, environment variables remain
  unresolved, and workflow semantics and referenced paths are not checked.
* ``workflow`` loads included sections and configuration, resolves environment
  variables, and checks processor declarations and versions, dependencies,
  required I/O declarations, mandatory parameters, and reader/writer configuration.
* ``preflight`` adds triggering's input/ADF path availability, input expansion,
  and multiplicity checks. Missing required paths fail; missing optional paths
  produce warnings. It also checks all declared local and S3 output destinations.
  These checks may access remote storage.

S3 inputs, ADFs, and outputs use the same payload ``secret`` files as triggering.
Select a secret with ``reader_params.secret_alias``, ``adf_params.secret_alias``,
or ``writer_params.secret_alias``, respectively, or use ``secret_bindings`` in
the secret file. Explicit ``storage_options`` remain supported. For example:

.. code-block:: yaml

    secret: [secrets.yaml]
    io:
      input_products:
        - id: source
          path: s3://input-bucket/product.zarr
          engine: cpm_zarr
          reader_params: {secret_alias: input}
      output_products:
        - id: destination
          path: s3://output-bucket/new-prefix/
          type: folder
          engine: cpm_zarr
          writer_params: {secret_alias: output}

The corresponding ``secrets.yaml`` can reference environment variables:

.. code-block:: yaml

    input:
      key: ${S3_KEY}
      secret: ${S3_SECRET}
      client_kwargs:
        endpoint_url: ${S3_URL}
        region_name: ${S3_REGION}
    output:
      key: ${S3_OUTPUT_KEY}
      secret: ${S3_OUTPUT_SECRET}
      client_kwargs:
        endpoint_url: ${S3_OUTPUT_URL}
        region_name: ${S3_OUTPUT_REGION}

S3 output checks perform a bounded prefix listing and require listing access.
New, empty prefixes are valid. This verifies reachability, not write permission;
no objects are created or deleted. Local output checks require a writable target
or writable, traversable nearest existing parent directory. Missing directories
are allowed; blocking files and inaccessible destinations fail. Validation does
not create these directories or enforce engine-specific overwrite behavior.

``--working-dir`` is accepted only with ``workflow`` and ``preflight``. Included
section paths remain relative to the file that declares them.

Validation logs its selected level and stages to the console at ``INFO``, using
the existing ``logging__level`` setting at command startup (default ``INFO``).
Optional input/ADF warnings are also logged. Payload logging files are not loaded.

Validation does not configure payload logging, activate breakpoints, create
temporary folders, construct or enter runtime contexts, invoke callbacks, open
products, execute processing units, or write outputs. Higher levels import
plugins and instantiate processing units needed to inspect their declarations.

Examples:

.. code-block:: bash

    eopf trigger validate trigger.yaml
    eopf trigger validate trigger.yaml --level workflow
    eopf trigger validate trigger.yaml --level preflight --working-dir /path/to/project

Exit codes are ``0`` for success, ``1`` for file reading or validation errors,
and ``2`` for invalid command usage. Errors are reported on stderr.

See :ref:`triggering-payload-reference` for detailed validation behavior.
The :ref:`standalone-payload-validation` provides a downloadable payload and
commands for all three levels, requiring no environment variables, external
configuration files, credentials, or input products.
See :ref:`invalid-payload-validation-examples` for deliberate failures at each
validation level and their expected diagnostics.


validate
~~~~~~~~~~~~~~

.. code-block::

    Usage: eopf validate [OPTIONS] SOURCE_PATH

    Validate a product

    CPM Version 2.6.2

    Args:

        source_path = Source product to validate (SAFE/ZARR)

        [--mode] = mode to use to validate python Flags : STRUCTURE | METADATA, NONE,
        MODEL | METADATA, FULL (full validation). METADATA enforces the
        ProductConvention, including STAC and CPM metadata rules.

    Options:
        --mode TEXT
        --help       Show this message and exit.



web-server
~~~~~~~~~~~~~~

.. code-block:: text

    Usage: eopf web-server [OPTIONS]

    Run web services to run EOTrigger with post payload

    Options:
        --host TEXT       host information (default 127.0.0.1)
        --port INTEGER    Port (default 8080)
        --log-level TEXT
        --help            Show this message and exit.
