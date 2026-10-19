.. _triggering-payload-reference:

############################
Triggering Payload Reference
############################

If you are editing an existing payload, focus first on
``general_configuration``, ``workflow`` and ``io``. The sections below
are the complete reference for all payload features.

Payload template
================

The payload data is a YAML file that follows the pattern below. The
following template can be found in the installation folder
``eopf/triggering/example/trigger.yaml`` ::

    # Triggering payload example
    # Any tag with #Optional can be absent from the payload
    #
    ---
    # dotenv : will load these dotenv file into env vars
    dotenv:
      - "$EOPF_CONFIG/.env_test"
    # The general configuration populates the EOConfiguration dictionary.
    # The priority policy of parameters is this one :
    # config_files > general_configuration > env variables starting with EOPF_
    general_configuration: # Optional
      # Identifier added to startup logs and OpenTelemetry workflow spans
      triggering__id: example-trigger-run
      # Load the default EOPF logging configuration files.
      # Do not combine this with triggering__use_basic_logging or the top-level logging section.
      triggering__load_default_logging: true
      # Wait before stopping the dask cluster, useful for LocalCluster to access the dashboard before exit
      triggering__wait_before_exit: 90
      # Export the dask graph for variables at writing time
      dask__export_graphs: ./graphs/
      # Breakpoints folder
      breakpoints__folder: ./breakpoints
      # Create a temporary folder at startup, optional, default to true
      triggering__create_temporary: true
      # Ensure that the temporary folder is reachable from the workers, default to false
      triggering__temporary_shared: true
      # Parameters forwarded when writing/reopening temporary workflow cache products
      # The cache format is always cpm_zarr for compatibility.
      triggering__cache_writer_params:
        mode: w
      triggering__cache_reader_params: {}
      # Validate the outputs of the processing units
      triggering__validate_run: true
      # Validate and log the workflow plan without opening products, running units, or writing outputs
      triggering__dry_run: false
      # Validation mode on product if validate_run is True, can be METADATA/STRUCTURE/NONE
      # METADATA enforces the ProductConvention, including STAC and CPM metadata rules
      triggering__validate_mode: METADATA
      # Triggering error policy, FAIL_FAST, FAIL_ON_CRITICAL and BEST_EFFORTS
      triggering__error_policy: FAIL_FAST
      # Temporary folder parameters, optional, folder default to gettempdir()
      temporary__folder: s3::${S3_OUTPUT_TEST_DATA_PATH}/temporary
      # S3 secret name to get in secrets files, optional, only if using S3
      temporary__folder_s3_secret: test_data
      # Activate the dask monitor
      triggering__dask_monitor__enabled: true
      # Allows the dask monitor to cancel the processing
      triggering__dask_monitor__cancel: true
      # The ClusterState needed to cancel the processing
      triggering__dask_monitor__cancel_state: PAUSED | STUCK_SPILL
      # Optional OpenTelemetry workflow instrumentation. Requires the telemetry extra or equivalent packages.
      triggering__opentelemetry_enabled: false
      # Let CPM own the OpenTelemetry tracer provider setup and configure the SDK from OTEL_* env vars.
      # Set to false when the process, launcher, or platform already configures the tracer provider.
      triggering__opentelemetry_configure_sdk: true
    # External modules allow to import needed modules in the global scope
    external_modules: # Optional
    - name : math # Name of the module
      alias : m # Optional, alias for example import numpy as "np"
      nested : true # Import all sub attributes/functions from the lib from module import "*"
      # For example to load an external store with @EOStoreFactory.register_store("<name>") decorator
      # Or an external accessor
    - name: empty_test_store
      folder: ./tests/store # Optional, add this folder in sys.path to import modules that are not in the current PYTHON_PATH
    # Product convention: configure metadata semantics before products are opened or validated.
    # This is preferred over configuring it as an external module import side effect.
    product_convention: # Optional
      module: my_project.product_conventions
      convention: MyProductConvention
      folder: ./src # Optional, add this folder in sys.path before importing module
    # Breakpoints: activate intermediate data dump
    # see eopf.computing.breakpoint
    breakpoints: # Optional
      all : false # Optional : Activate all breakpoints if true
      ids:
      - example_breakpoint_1 # activate breakpoint named example_breakpoint_1
      folder: ./breakpoints # define the breakpoint folder
      breakpoints_params:
        # storage options directly in the payload ( not recommended, better use secret_alias )
        storage_options:
            key: <key>
            secret: <secret>
            client_kwargs:
                endpoint_url: <url>
                region_name: <region>
    # Worflow : define the processing unit orchestration workflow
    # the workflow should describe an acyclic graph
    workflow:
    - name: example_processor_1
      # Activate or not this unit, if not active its outputs will not be available
      active : true # Optional
      # Validate or not the outputs when triggering__validate_run is activated
      validate : false
      # Allow this unit to fail without failing the workflow, only for units whose outputs are not consumed downstream
      allowed_to_fail: false # Optional
      # python module to import from
      module: eopf.computing.utils
      # python class to import from the module
      processing_unit: EORechunkingUnit
      # Optional safety check: must match the class PROCESSOR_VERSION when set.
      processor_version: "1.0.0"
      # input products identifications
      inputs: # Optional
        # "processing_unit_input_name" : "io input id" | "source_processing_unit_name.outputname"
        l1a: MSI
      # Input auxiliary files
      adfs: # Optional
        # ADFs io id
        dem: DEM
      outputs: # Optional
        # "processing_unit_output_name" : "io output id", supports regex on the processor output name
        l1a: output_l1a_internal
        # "processing_unit_output_regex" : "io output id", supports regex on the processor output name
        l1b_.*: output_folder
        # Special "cache" output to put the product in a temporary folder then reload from disc.
        # Only working if triggering__create_temporary=True, it is cleaned up at the end.
        # Cache products are written and reopened with cpm_zarr.
        l1b_intermediate: cache
      # Any parameters to pass to the **kwargs of the ProcessingUnit
      parameters: # Optional
        value: 0.5
        variable_path: "/measurements/stuff"
        variable_name: stiff
        shape:
        - 1500
    - name: example_processor_2
      active: false # Optional
      module: eopf.computing.utils
      processing_unit: EOExtractRoiUnit
      inputs: # Optional
        # In this example, the input is the previous output of the other ProcessingUnit.
        # This writes l1a from example_processor_1 to disc than reload it to input
        internal_l1a: output_l1a_internal
        # This automatically plugs the output data in "l1b_intermediate" output of example_processor_1
        # In this case since it was "cached" it comes from disc in temporary folder
        l1b: example_processor_1.l1b_intermediate
      adfs: # Optional
        dem: DEM
      # outputs : Optional , this writes the designated outputs using the io output id
      outputs: # Optional
        # "processing_unit_output_name<regex>" : "io output id" supports regex matching for "Folder" output
        l1c_.*: outputs_l1c
      # Any parameters to pass to the **kwargs of the ProcessingUnit
      parameters: # Optional
        value: 0.7
        variable_path: "/measurements/stiff"
        variable_name: stiff
        shape:
        - 500
        - 400
    # > io section describes all input and output parameters
    io:
      # input products descriptions and access parameters
      input_products:
      - id: OLCI
        path: s3::/mnt/1TERA/EOPF/Test_data_unit/S3A_OL_1_EFR____20200101T101517_20200101T101817_20200102T141102_0179_053_179_2520_LN1_O_NT_002.SAFE
        reader_params:
        # storage options directly in the payload ( not recommended )
          # chunks allows to re-chunk the input by the given chunk sizes
          chunks: {}
          storage_options :
            key : <key>
            secret : <secret>
            client_kwargs :
              endpoint_url : <url>
              region_name : <region>
      - id: SLICES
        path: /mnt/1TERA/EOPF/Test_data_unit/
        engine: safe
        # Optional : can be filename, folder or regex (default to filename)
        type: regex
        # Python regular expression to apply under the declared path
        regex: "S3A_OL.*"
        # Optional : multiplicity of the regex result : exactly_one, at_least_one, more_than_one or a digit
        multiplicity: exactly_one
      # Adf inputs are not opened by the triggering, the info is just passed to the ProcessingUnit
      adfs: # Optional
      - id: DEM
        path: /mnt/EOPF/ADFS/DEM.zarr
        adf_params: {}
      # Outputs descriptors
      output_products:
      - id: output
        path: output.zarr
        # Type can be filename or folder, in case of folder the product name depends on the triggering__use_default_filename EOConfiguration
        type: filename
        # Any access parameters
        writer_params: {}
      - id: outputs_l1c
        path: "./finals_l1c/"
        type: folder
        engine: cpm_zarr
        writer_params:
            mode: "w"
    # > context_managers : Optional context managers entered around the processing run
    context_managers:
      - module: eopf.dask_utils.dask_context_manager
        context_manager: DaskContext
        parameters:
          # Cluster type: local, gateway or address
          cluster_type: local
          # All these parameters are directly given to the dask cluster constructor for example LocalCluster
          cluster_config:
            n_workers : 6
            threads_per_worker : 1
          # All these parameters are directly given to the dask client constructor : https://distributed.dask.org/en/stable/api.html#distributed.Client
          client_config:
            # For cluster_type: address
            address: tcp://scheduler-host:8786
          # Optional: Activate the dask performance report file writing in this file
          performance_report_file: report.html
          # Optional: Export sampled distributed memory usage to this CSV file.
          # If measures is set, one file per measure will be written from this base name.
          memory_sampler_file: memory.csv
          # Optional: Config forwarded to distributed.diagnostics.MemorySampler.sample
          memory_sampler_config:
            interval: 0.5
            measures: [process, managed, unmanaged]
          # Optional: Forward distributed worker logs from this logger name
          forward_worker_logger: distributed.worker
          # Optional: Logging level used when forwarding distributed worker logs
          forward_worker_logger_level: 20
          # Optional: register a worker plugin that runs gc.collect() after task execution
          auto_gc: true
    # > dask_config : Optional Dask configuration applied before the processing run
    dask_config:
      scheduler: threads
      distributed.worker.local_directory: "~/eopf/output"
    # > workflow_callbacks : Optional callbacks invoked at workflow execution events
    workflow_callbacks:
      - module: my_package.trigger_callbacks
        function: record_workflow_event
        active: true
        parameters:
          marker: production
    # > logging : Optional custom Python logging configuration file(s) to load.
    # Do not set this when triggering__use_basic_logging or triggering__load_default_logging is true.
    # logging:
    #   - "$EOPF_ROOT/logging/conf/default.json"
    # > config : Any config file(s) to load to the EOConfiguration facility, general_configuration and env variables overload them
    config: # Optional
      - "$EOPF_ROOT/config/default/eopf.toml"
    # > secret : Any secret files to be loaded in the secrets dictionary of EOConfiguration
    secret: # Optional
      - "$EOPF_CONFIG/secrets.json"
    # Setup the eoqc processor
    eoqc: # Optional
      config_folder: "$EOPF_ROOT/qualitycontrol/config", # Optional
      parameters: {} # Optional
      update_attrs: true # Optional
      report_folder: "./reports/" # Optional
      config_path: "$EOPF_ROOT/qualitycontrol/config/DUMMY_checklist.json" # Optional
      additional_config_folders:
      - "./config" # Optional
    environment: # Optional : set environment variables before starting dask
      DASK_ROOT_CONFIG : "~/.eopf/dask_config"


Splitting large payloads
========================

Large payloads can move selected sections to separate YAML files. For the
following top-level sections, replace the section content with a file path:

* ``workflow``
* ``breakpoints``
* ``io``
* ``context_managers``
* ``workflow_callbacks``

Example::

  workflow: workflow.yaml
  io: io.yaml
  context_managers: dask-context.yaml

Relative include paths are resolved from the YAML file that declares them,
not from the process working directory. Include paths may use environment
variables that are already present in the process environment. Values loaded
from the payload ``dotenv`` section are applied after the payload sections are
assembled, then environment variables are resolved across the full payload.
The included file must contain the content of the section itself. For example,
``workflow.yaml`` contains the workflow list directly::

  - name: processor_1
    module: my_processor
    processing_unit: MyProcessor
    inputs:
      l1: INPUT_L1
    outputs:
      l2: OUTPUT_L2


Rules by section
================

``*_params``:
    Any ``*_params`` tag in the payload file allows those parameters ::

      ---
      *_params:
          # storage/auth parameters taken from the common secret
          secret_alias : <alias>
      # or
      *_params:
      # storage options taken from env vars
        storage_options :
          key : $S3_KEY
          secret : $S3_SECRET
          client_kwargs :
            endpoint_url : $S3_URL
            region_name : $S3_REGION
      # or
      *_params:
      # storage options directly in the payload ( not recommended )
        storage_options :
          key : <key>
          secret : <secret>
          client_kwargs :
            endpoint_url : <url>
            region_name : <region>

    Payload YAML supports an ``!BasicAuth`` tag for ``aiohttp.BasicAuth``
    values in ``client_kwargs``. ``login`` or ``username`` can be used for the
    user field, and ``password`` or ``token`` can be used for the password
    field. Environment variables are expanded while constructing the object::

      *_params:
        storage_options:
          client_kwargs:
            trust_env: true
            auth: !BasicAuth
              login: ignored
              token: $ACCESS_TOKEN


dotenv:
    (``optional``) List of dotenv files to load in env vars

general_configuration:
    (``optional``) Add configuration elements to the EOConfiguration to configure the software behaviour.
    To have the full list you can check :ref:`conf_params`
    Some triggering parameters are also available:

    * **"triggering__use_basic_logging"** : setup a basic logging configuration with ``logging.basicConfig``. Use this only when the payload does not provide logging configuration files and does not set ``triggering__load_default_logging``.
    * **"triggering__id"** : optional workflow run identifier added to triggering startup logs and OpenTelemetry workflow spans. A top-level payload ``id`` is also accepted as a shorthand when ``general_configuration.triggering__id`` is not set.
    * **"triggering__validate_run"** : activate the validation around the run method, default to False
    * **"triggering__dry_run"** : validate the workflow plan and declared I/O, then log what would run without opening input products, running processing units, applying EOQC, writing outputs, or waiting before exit. Default false.
    * **"triggering__validate_mode"** : mode of validation in case the validate run is activated. Default STRUCTURE. see :ref:`product_validation`
    * **"triggering__use_default_filename"** : use get_default_filename on eoproduct to construct the path in case of "folder" output, else use eoproduct.name
    * **"triggering__load_default_configuration"** : load the default EOConfiguration file before payload configuration files, default to true. Set it to false to only use configuration files and values provided by the triggering payload.
    * **"triggering__load_default_logging"** : load the default EOPF logging configuration files installed along the software. This is incompatible with ``triggering__use_basic_logging`` and the top-level ``logging`` section.
    * **"logging__level"** or nested **"logging.level"** : logging level used only by ``triggering__use_basic_logging``. It is not enforced globally and does not override levels declared in default or custom logging configuration files.
    * **"triggering__logging_offuscate"** : install the EOPF password filter after triggering logging setup. Default true. Set to false only for controlled local debugging.
    * **"triggering__wait_before_exit"** : wait this time before exit dask context etc, in order to access the dask dashboard in case of LocalCluster
    * **"triggering__create_temporary"** : create a temp folder at startup, optional, default to true
    * **"triggering__temporary_shared"** : ensure that the temporary folder is reachable from the workers, default to false
    * **"triggering__clean_temporary"** : Clean the temporary folder if it has been created by triggering
    * **"triggering__stage_s3_outputs"** : experimental; write S3 workflow outputs through a local temporary product before upload, default false
    * **"triggering__stage_s3_outputs_min_size"** : minimum product logical size in bytes required before using experimental S3 workflow output staging, default 0
    * **"triggering__stage_s3_memory_fit_safety_ratio"** : fraction of available runner memory a staged S3 Zarr output may use before switching to the experimental sub-DataTree writer, default 0.25
    * **"triggering__stage_s3_temporary_prefix"** : experimental; when staged S3 outputs are enabled, upload to a
      temporary S3 prefix before copying to the final prefix, default false
    * **"triggering__stage_s3_upload_max_concurrency"** : maximum number of files uploaded concurrently from the local staged product to S3, default 32, using Obstore by default. Use ``1`` for a single recursive fsspec upload.
    * **"triggering__stage_s3_upload_options"** : keyword arguments forwarded to the store in charge of staged upload, for example ``{"block_size": 67108864}``, default ``{}``. With ``use_obstore: true``, ``block_size`` is ignored and other options are rejected.
    * **"triggering__cache_writer_params"** : writer parameters forwarded when writing special ``cache`` workflow outputs. Temporary storage options are added automatically. Cache outputs always use the ``cpm_zarr`` writer for compatibility.
    * **"triggering__cache_reader_params"** : reader parameters forwarded when reopening special ``cache`` workflow outputs. Temporary storage options are added automatically. Cache outputs always use the ``cpm_zarr`` reader for compatibility.
    * **"triggering__progress_logging"** : log workflow progress at orchestration milestones, default to true. Percentages are weighted with minimal input-read weight, each processing unit's ``PROCESSING_COMPLEXITY`` marker, and the number of declared outputs including ``cache`` outputs. Per-unit timings measure the processing unit call and output handling, so lazy Dask computation or delayed writes may complete later.
    * **"triggering__output_generator_consumption"** : iterable workflow output consumption mode. ``round_robin`` randomly selects the next active output generator and is the default. ``output_order`` consumes one item per active generator in output declaration order. ``exhaustive`` consumes one generator fully before moving to the next.
    * **"logging__progress_level"** : log level used for workflow progress messages, default ``INFO``. Set it to ``PROGRESS`` to emit progress records with the custom CPM progress logging level.
    * **"logging__progress_format"** : progress log message format, default ``FULL``. Set it to ``PERCENTAGE`` to log only the percentage, for example ``42%``. The aliases ``PERCENT`` and ``PERCENTAGE_ONLY`` are also accepted.
    * **"triggering__error_policy"** : FAIL_FAST by default, see :ref:`exception_handling`
    * **"triggering__opentelemetry_enabled"** : enable optional OpenTelemetry spans for triggering workflows and processing units, default false. When false, OpenTelemetry is not imported.
    * **"triggering__opentelemetry_configure_sdk"** : let CPM install the process-global OpenTelemetry tracer provider and configure the SDK/exporter from standard ``OTEL_*`` environment variables, default true. Set it to false when another bootstrap mechanism already owns the tracer provider, for example ``opentelemetry-instrument``, deployment code, test setup, or a platform-managed OpenTelemetry configuration.
    * **"temporary__folder"** : temporary folder parameters, optional, folder default to gettempdir()
      Missing temporary base folders are created automatically.
    * **"temporary__folder_s3_secret"** : S3 secret name to get in secrets files, optional, only if using S3

    For ``*_params`` sections, ``secret_alias`` is generic. It resolves a
    secret through ``SecretsManager`` and forwards it as ``storage_options``.
    CPM only applies S3-specific validation/normalization when the target path
    starts with ``s3://``. Non-S3 targets such as ``https://`` keep their
    ``storage_options`` unchanged.
    * **"triggering__dask_monitor__enabled"** : Enable the dask monitor, see :ref:`dask_monitor`, default true
    * **"triggering__dask_monitor__cancel"** : Allows to cancel remaining computation, default false
    * **"triggering__dask_monitor__state"** : State in which the computation is cancelled

    OpenTelemetry instrumentation is implemented as a default workflow callback.
    Install ``eopf[telemetry]`` or equivalent OpenTelemetry packages, enable
    ``triggering__opentelemetry_enabled``, and configure export with the usual
    environment variables such as ``OTEL_SERVICE_NAME``,
    ``OTEL_TRACES_EXPORTER``, ``OTEL_EXPORTER_OTLP_ENDPOINT`` and
    ``OTEL_SDK_DISABLED``. The callback creates one workflow span, one span
    per processing unit, and output write submit/flush spans. If
    ``triggering__id`` is set, it is attached to the workflow span as
    ``eopf.workflow.id``. If OpenTelemetry is not installed, or the flag is
    false, triggering continues without tracing.

    ``triggering__opentelemetry_configure_sdk`` does not enable or disable span
    creation. It only controls whether triggering tries to configure the
    process-global OpenTelemetry SDK. Keep it true for standalone CPM runs where
    the payload/env vars should be enough to export traces. Set it to false when
    the tracer provider has already been configured outside triggering; the
    callback will still emit spans through the currently configured provider.

    Local Jaeger example for development::

      scripts/start_local_opentelemetry.sh start

      export OTEL_SERVICE_NAME=eopf-cpm-triggering-local
      export OTEL_TRACES_EXPORTER=otlp
      export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317

    Then enable tracing in the payload::

      general_configuration:
        triggering__id: example-trigger-run
        triggering__opentelemetry_enabled: true
        triggering__opentelemetry_configure_sdk: true

    Run the triggering command normally and open ``http://localhost:16686``.
    In the Jaeger UI, select the ``eopf-cpm-triggering-local`` service and
    search for traces. For a no-server smoke test, use
    ``OTEL_TRACES_EXPORTER=console`` instead of ``otlp``; spans will be printed
    by the local process.


external_modules:
    (``optional``) Add optional external module to the imports, this can be useful for new stores or accessors to be registered

    * **"name"** : name of the module to load, must be installed with the user python context (e.g. venv)
    * **"alias"** : (optional) alias to import module, for example import numpy as "np"
    * **"nested"** : (optional) boolean flag to import all sub attributes/functions equivalent to from module import "*"
    * **"folder"** : (optional) folder to add in sys.path to import the requested module


product_convention:
    (``optional``) Configure the process-wide
    :class:`eopf.product.product_convention.ProductConvention` used by the
    ``DataTree.cpm`` accessor, product readers, model selection and validation.

    This section is applied before the default product convention is requested.
    Use it when a triggering run must use non-default product metadata semantics.
    It is more explicit than importing an ``external_modules`` entry whose import
    side effect calls ``configure_product_convention()``.

    * **"module"** : Python module containing the convention class.
    * **"convention"** : class name to configure.
    * **"folder"** : (optional) folder to add in ``sys.path`` before importing the module.

    Example::

      product_convention:
        module: my_project.product_conventions
        convention: MyProductConvention
        folder: ./src


breakpoints:
    (``optional``) Configure the breakpoint component :ref:`breakpoint-usage`

    * **"all"**: bool, activate all breakpoints, default to False
    * **"folder"**: folder to put the breakpoints
    * **"breakpoints_params"**: S3 options
    * **"ids"**: list of activated breakpoint ids


workflow:
    can be an item or a list of
        Minimal reading guide:

        * Start with **"module"** and **"processing_unit"** to identify what will run.
        * Then check **"inputs"** and **"outputs"** to understand the data flow.
        * Read **"parameters"** last, once the wiring is already clear.

        * **"active"**: (optional) Allows to deactivate this step for testing other execution path. Can be a boolean or a safe boolean expression after environment variable resolution, such as ``"'${MODE}' == 'L1B'"``.
        * **"validate"**: (optional) Allows to deactivate the validation of this unit outputs
        * **"allowed_to_fail"**: (optional) Allows this unit to fail without failing the workflow. This is intended for optional units such as non-critical QC/reporting steps. Downstream active units cannot use outputs produced by an ``allowed_to_fail`` unit as mandatory inputs. Optional downstream inputs are accepted with a warning.
        * **"step"**: (information) Step number information, not used during processing
        * **"name"**: identifier for the processing unit, can be used as `related_unit` in **"breakpoints"**
        * **"module"**: string corresponding to the python path of the module (ex: "eopf.computing")
        * **"processing_unit"**: EOProcessingUnit class name (e.g. "SumProcessor")
        * **"processor_version"**: (optional) expected ``PROCESSOR_VERSION`` for the processing unit class.
          If set, triggering raises an error when the imported class declares a different version.
        * **"inputs"**: dict of product name or processing unit output identifier to use as inputs
          Can also use an output id from the ``io.output_products`` section if a previous processing unit had used it for output writing.
          In this case, this firstly writes it to disc then reload it for the next processing unit.
        * **"outputs"**: dict of output products with their io output to use,
          output product name supports python regex matching 'l1b\_.*' for example.
          Special "cache" output type to put the output in temporary cache disc
        * **"adfs"**: dict of adf identifiers to use
        * **"parameters"**: parameters given to the processing unit at execution time

io:
    configuration for inputs and outputs

    * **"input_products"**: dictionary used to identify input products to use
        - **"id"**: identifier used for the opened input DataTree inside the workflow
        - **"path"**: uri or path (relative to the runner) to the product (e.g. ``data/S3A_OL_1_EFR____NT_002.SEN3``)
        - **"type"** : (optional, default to filename) "filename" for a single product output. "folder" to list multiple products and "regex" to apply a Python regular expression under the declared path.
        - **"regex"** : regular expression used when ``type: regex``. It is not a shell glob; use ``.*`` instead of ``*``. For example ``S3A_OL.*`` matches direct children under ``path`` and ``.*/S3A_OL.*`` matches below nested folders.
        - **"reader_params"** : parameters of the reader, see the ".*_params" section.

      Example::

        input_products:
          - id: INPUT_L1
            path: ./input.zarr
            engine: cpm_zarr

      Zarr inputs default to storage chunking (``chunks: {}``) when Dask is
      available. Without Dask, the default is ``chunks: null``, using non-Dask
      backend arrays. Explicit ``reader_params`` override the reader defaults.
      To use xarray's automatic chunking mode, set ``chunks: auto`` under
      ``reader_params`` (requires Dask)::

        input_products:
          - id: INPUT_L1
            path: ./input.zarr
            engine: cpm_zarr
            reader_params:
              chunks: auto


    * **"output_products"**: dictionary used to identify output products to use :
        - **"id"**: identifier used for the output DataTree inside the workflow
        - **"path"**: uri or path (relative to the runner) to the product (e.g. ``data/S3A_OL_1_EFR____NT_002.SEN3``)
        - **"writer_params"** : parameters of the writer, see the ".*_params" section
        - **"type"** : (optional, default to filename). "filename" for a single product output. "folder" to retain multiple products underneath, default is to use the get_default_filename of each product. To use the eoproduct.name set "triggering__use_default_filename" to false in the configuration.
        - **"apply_eoqc"** : (optional, default to False). Apply the eoqc processor to the output if true

      When ``triggering__stage_s3_outputs`` is enabled, outputs targeting
      ``s3://`` are staged through a local temporary product path first, then
      uploaded to S3. Set ``triggering__stage_s3_outputs_min_size`` to avoid
      staging outputs below a logical byte-size threshold; the default is ``0``.
      S3 output staging is experimental and its behavior, configuration, and
      failure recovery may still change.
      With a remote Dask scheduler, CPM materializes the result on the runner
      before local disk I/O. If a Zarr product is estimated not to fit within
      ``triggering__stage_s3_memory_fit_safety_ratio`` of available runner
      memory, the Zarr writer materializes and writes one DataTree node at a
      time using the experimental sub-DataTree writer. This writer is
      intended for local filesystem Zarr targets only, is synchronous, and does
      not support ``compute=False``. Direct ``s3://`` sub-DataTree writes are
      rejected; S3 staging uses it only against the local temporary staged
      product before upload. The default ratio is ``0.25``. Configure
      ``temporary__folder_local`` if the default local temporary directory is
      not appropriate.
      Set ``triggering__stage_s3_temporary_prefix`` to ``true`` to upload the
      local staged product to a temporary S3 prefix first, then copy it to the
      final S3 prefix and clean the temporary prefix. This avoids exposing a
      partially uploaded product during the initial local-to-S3 upload, at the
      cost of an extra S3-to-S3 copy. The final promotion is still S3
      copy-based and is not atomic: a reader observing the destination prefix
      while the promotion runs may still see a partial product.

      For large or deeply nested Zarr products, prefer S3 staging instead of a
      direct S3 writer. With a remote Dask scheduler, staging can switch to the
      experimental sub-DataTree writer so that CPM writes one DataTree node at
      a time to the local staged product, instead of asking xarray/Dask to
      schedule the whole product write graph at once.

      Use the staging options as follows:

      * ``triggering__stage_s3_outputs``: enable the feature. When ``true``,
        final outputs whose path starts with ``s3://`` are written first to a
        local temporary product, then uploaded to S3.
      * ``triggering__stage_s3_outputs_min_size``: minimum logical product size
        required before staging is used. ``0`` means stage every S3 output.
        Increase it when small products should continue to use the normal
        direct writer path.
      * ``triggering__stage_s3_memory_fit_safety_ratio``: memory threshold used
        for staged Zarr outputs with a remote Dask scheduler. If the estimated
        product size is greater than this fraction of available runner memory,
        triggering writes the local staged Zarr product with the experimental
        sub-DataTree writer to reduce peak memory pressure. The default
        ``0.25`` means "switch to node-by-node writing when the product is
        larger than 25% of available runner memory".
      * ``triggering__stage_s3_temporary_prefix``: publish more safely by
        uploading to a temporary S3 prefix first, then copying to the final
        prefix and cleaning the temporary prefix. This avoids exposing the
        final prefix during the initial upload, but it adds an S3-to-S3 copy
        and the final promotion is still not atomic.
      * ``triggering__stage_s3_upload_max_concurrency``: maximum number of staged
        files uploaded concurrently, default ``32``.
      * ``triggering__stage_s3_upload_options``: fsspec upload options such as
        ``block_size``. With ``use_obstore: true``, ``block_size`` is ignored
        and other options are rejected.

      The ``use_obstore`` writer parameter is supported with S3 staging and
      selects the client used for the final local-to-S3 upload:

      * ``use_obstore: true`` (default): the staged files are uploaded in
        parallel with obstore, which manages multipart chunking and per-file
        concurrency itself. The default pool has 32 file-upload threads.
        Higher concurrency can be useful, for example 128 files on a client
        with 16 CPU cores; tune it to available memory, network bandwidth
        and S3 endpoint capacity.
      * ``use_obstore: false``: the staged files are uploaded in parallel with
        fsspec (s3fs), using ``triggering__stage_s3_upload_options``.

      ``use_obstore`` only affects the upload. It is not forwarded to the local
      staged write, so it can be combined with the sub-DataTree fallback
      writer. The parallel upload is used when
      ``triggering__stage_s3_upload_max_concurrency`` is greater than ``1``; otherwise
      fsspec uploads the directory with a recursive ``put``. The S3-to-S3
      promotion of ``triggering__stage_s3_temporary_prefix`` always uses
      fsspec.

      Example staged S3 Zarr output::

        general_configuration:
          triggering__stage_s3_outputs: true
          triggering__stage_s3_outputs_min_size: 0
          triggering__stage_s3_memory_fit_safety_ratio: 0.25
          triggering__stage_s3_temporary_prefix: true
          triggering__stage_s3_upload_max_concurrency: 32

        io:
          output_products:
            - id: OUTPUT_L2
              path: s3://bucket/products/output.zarr
              type: file
              engine: cpm_zarr
              writer_params:
                mode: "w"
                compute: true
                use_obstore: true

      To force node-by-node writes for a local Zarr output, select the
      experimental writer explicitly::

        io:
          output_products:
            - id: OUTPUT_L2
              path: ./output.zarr
              type: file
              engine: cpm_zarr_subdatatree
              writer_params:
                mode: "w"
                compute: true

      Do not use ``cpm_zarr_subdatatree`` or ``fast_zarr_subdatatree`` with a
      direct ``s3://`` path. Triggering validates this configuration and
      rejects it before running the workflow. Use ``triggering__stage_s3_outputs``
      for S3 instead.

      Example::

        output_products:
          - id: OUTPUT_L2
            path: ./output.zarr
            engine: cpm_zarr
            writer_params:
              mode: w

    * **"adfs"** : dictionary to identify the adfs to use
        - **"id"**: name to give to the ADF
        - **"path"**: uri or path (relative to the runner) to the ADF (e.g. ``data/DEM.zarr``)
        - **"adf_params"** : parameters of the adf, see the ".*_params" section


context_managers
    (``optional``) ordered list of Python context managers entered around the processing run.
    Each item imports ``module.context_manager``, calls it with ``parameters`` as keyword arguments,
    and enters the returned context manager.

    * **"module"**: Python module containing the context manager class or factory
    * **"context_manager"**: class or callable name in the module
    * **"parameters"**: keyword arguments passed to the class or callable, default ``{}``
    * **"active"**: optional boolean to disable an item, default ``true``

    To use CPM's Dask context, set ``module`` to ``eopf.dask_utils.dask_context_manager``,
    ``context_manager`` to ``DaskContext``, and put the usual Dask context fields under
    ``parameters``. This requires the optional ``parallel`` dependencies. The
    legacy top-level ``dask_context`` section is still accepted with a
    deprecation warning. See :doc:`../v3/triggering_migration` for the
    migration from the deprecated top-level ``dask_context`` section.

    Gateway example relying on Dask Gateway environment discovery::

      context_managers:
        - module: eopf.dask_utils.dask_context_manager
          context_manager: DaskContext
          parameters:
            cluster_type: gateway
            cluster_config:
              n_workers: 4
            client_config: {}
            wait_for_workers: true
            wait_timeout: 120
            wait_raises: true
            connect_timeout: 60

    In many managed Dask Gateway/JupyterHub deployments, the gateway URL and
    authentication are discovered automatically by Dask Gateway from the
    runtime environment. Environment variables commonly used by these
    platforms include ``DASK_GATEWAY__ADDRESS``, ``JUPYTERHUB_API_TOKEN`` and
    ``JUPYTER_TOKEN``. You do not need to repeat them in the triggering
    payload when Dask Gateway can already discover them.

    Explicit gateway address/authentication can still be provided when the
    runtime environment does not provide them, or when you need to override
    them::

      context_managers:
        - module: eopf.dask_utils.dask_context_manager
          context_manager: DaskContext
          parameters:
            cluster_type: gateway
            cluster_config:
              address: $DASK_GATEWAY__ADDRESS
              auth:
                type: jupyterhub
                api_token: $JUPYTERHUB_API_TOKEN
              n_workers: 4
            client_config: {}
            wait_for_workers: true
            connect_timeout: 60

    ``cluster_config.auth.type`` is passed to Dask Gateway authentication. The
    remaining ``auth`` keys are forwarded as authentication keyword arguments.
    ``wait_for_workers``, ``wait_timeout``, ``wait_raises``,
    ``connect_timeout`` and ``auto_gc`` are CPM ``DaskContext`` parameters and
    must be placed beside ``cluster_config``, not inside it. ``wait_timeout``
    is for waiting for workers after the client exists; ``connect_timeout`` is
    for Dask Gateway cluster creation or connection. ``auto_gc`` controls
    whether CPM registers a worker plugin that runs ``gc.collect()`` after
    task execution.

dask_config
    (``optional``) Dask configuration passed to ``dask.config.set(...)`` for the processing run.
    This section is entered before ``context_managers``, so distributed cluster/client creation sees these values.
    You can also use the standard Dask mechanisms, such as ``dask.yaml`` or ``DASK_*`` environment variables,
    when the configuration should be external to the triggering payload.
    This section is ignored when absent and only requires Dask when it is
    present.

workflow_callbacks
    (``optional``) ordered list of Python callback functions invoked by the
    workflow runner at execution events. Each item imports
    ``module.function`` and calls it with a
    :py:class:`~eopf.triggering.workflow_callbacks.WorkflowCallbackContext`
    as first argument. Values from ``parameters`` are passed as keyword
    arguments.

    * **"module"**: Python module containing the callback function
    * **"function"**: callable name in the module
    * **"parameters"**: keyword arguments passed after the callback context, default ``{}``
    * **"active"**: optional boolean to disable an item, default ``true``

    Callback signature example::

      def record_workflow_event(context, marker=None):
          print(context.event, context.unit.identifier if context.unit else None, marker)

    Payload example::

      workflow_callbacks:
        - module: my_package.trigger_callbacks
          function: record_workflow_event
          parameters:
            marker: production

    The callback receives all workflow events and should inspect
    ``context.event`` when it only handles some of them. Current event names
    are:

    * ``workflow_setup``: before units are executed
    * ``before_unit``: before each active processing unit is run
    * ``after_unit``: after a unit has run and its outputs have been handled
    * ``on_unit_error``: when a unit raises an exception
    * ``workflow_teardown``: during final cleanup

    ``context.plan`` exposes the prepared workflow plan for read-only
    inspection. ``context.unit`` is set for unit-level events. ``context.metadata``
    contains event-specific details such as input/output identifiers, unit
    index, output names, or exception information.

    Callback exceptions are handled by the triggering error policy. In
    particular, ``on_unit_error`` callback failures are reported through the
    same error policy as processing-unit failures.

logging:
    (``optional``) list of custom Python logging configuration files. See :ref:`logging`.
    This section is incompatible with ``general_configuration.triggering__use_basic_logging: true``.
    It is also incompatible with ``general_configuration.triggering__load_default_logging: true``.
    Choose exactly one logging setup mode:

    * Set ``triggering__use_basic_logging: true`` for simple console logging from ``logging.basicConfig``.
    * Set ``triggering__load_default_logging: true`` to load the logging files shipped with eopf-cpm.
    * Provide a top-level ``logging`` list to load custom JSON/YAML logging configuration files.

    ``general_configuration.logging.level`` is only used by the basic logging
    mode. Default and custom logging configuration files must define their own
    logger and handler levels.

    Basic logging example::

      general_configuration:
        logging:
          level: INFO
        triggering__use_basic_logging: true

    Default file logging example::

      general_configuration:
        triggering__load_default_logging: true

    Custom file logging example::

      logging:
        - ./logging.json

config:
    (``optional``) list of configuration files for EOConfiguration. See :ref:`configuration`

eoqc:
    (``optional``) Configuration for the eoqc processor. See :ref:`eoqc-usage`

    * **"config_folder"**: (optional, default to "default", see :ref:`eoqc-usage`).
    * **"parameters"**: (optional, default to {}). Extra EOQC parameters to be used in inspections
    * **"update_attrs"**: (optional, default to True). Update the eoproduct quality attrs
    * **"report_folder"**: (optional, default to None). Write EOQC report in this folder
    * **"config_path"**: (optional, default to None). Use this specific checklist file
    * **"additional_config_folders"** : (optional list, default to None). Add these folders to the EOQCConfigBuilder


.. _Python logging configuration dictionary schema: https://docs.python.org/3/library/logging.config.html#logging-config-dictschema
