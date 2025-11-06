.. _command:

######################
Command line tools
######################


List of available command line tools
============================================


All the command line tools are available using the 'eopf' command :

.. code-block:: text

    Usage: eopf [OPTIONS] COMMAND [ARGS]...

    Options:
    --help  Show this message and exit.

    Commands:
        convert         Convert a product to an other format
        kafka-consumer  Get and load_file messages from kafka an execute EOTrigger
        merge           Merge multiples S2 L1C or S2 L2A products into a single...
        qualitycontrol  CLI commands to run EOQC processor
        trigger         CLI commands to trigger EOProcessingUnit
        web-server      Run web services to run EOTrigger with post payload


convert
~~~~~~~~

.. code-block:: text

    Usage: eopf convert [OPTIONS] SOURCE_PATH TARGET_PATH
    Convert a product to an other format

    Args:
        source_path = Source product to convert
        target_path = Product to write the result to or directory
        [--target_format] = specify the target format if directory given (ex: zarr)
        [--mask_and_scale] = specify mask and scale option (true/false)
    Options:
        --target_format TEXT
        --mask_and_scale BOOLEAN
        --help                    Show this message and exit.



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
        local      Trigger a specific EOProcessingUnit locally from the given...
        request    Trigger a specific EOProcessingUnit on the target web server...
        tasktable  Request the tasktable description from module_name/pu_name

.. code-block:: text

    Usage: eopf trigger local [OPTIONS] YAML_DATA_FILE

    Trigger a specific EOProcessingUnit locally from the given json data

    Options:
        --help  Show this message and exit.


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
