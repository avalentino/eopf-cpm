.. _triggering-usage:

What is triggering and how to use it ?
======================================

.. spelling:word-list::

    newproduct
    SumProcessor

Triggering is a tool that allows eopf-cpm users to facilitate the launch of a processor:
this module automatically manages the execution chain of the various components of a processor. All the user needs to do is
to provide in a (yaml) triggering file (also called payload) all necessary parameters that are required to launch the processor.
The main necessary parameters are:

- Processor inputs and outputs
- Processing units to be called
- Breakpoints (to generate intermediate outputs) if needed
- Other context parameters such as the Dask context

The triggering module is related to the component that executes (in one way or another) the computing component.
The base class :py:class:`~eopf.triggering.runner.EORunner` provides a method that parses a payload and executes the processing unit from the payload.

.. warning::

    All relative paths in the payload file will be resolved using the working directory.

.. note::

    If not provided in the 'eopf trigger local' command the working directory will be set to the payload file parent directory automatically.
    Thus all relative path will be resolved using the payload directory.


Payload definition
------------------

The payload data is a yaml file that follows the below pattern, the following yaml template can be found in the installation folder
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
      logging:
        level: DEBUG
      # Setup a basic logging configuration
      triggering__use_basic_logging: true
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
      # Validate the outputs of the processing units
      triggering__validate_run: true
      # Validation mode on product if validate_run is True, can be STAC/STRUCTURE/NONE ( see ValidationMode)
      triggering__validate_mode: STAC
      # Triggering error policy, FAIL_FAST, FAIL_ON_CRITICAL and BEST_EFFORTS
      triggering__error_policy: FAIL_FAST
      # Temporary folder parameters, optional, folder default to gettempdir()
      temporary__folder: s3::${S3_OUTPUT_TEST_DATA_PATH}/temporary
      # S3 secret name to get in secrets files, optional, only if using S3
      temporary__folder_s3_secret: test_data
      # Create the temporary_folder if it does not exist, optional, default to true
      temporary__folder_create_folder: true
      # Activate the dask monitor
      triggering__dask_monitor__enabled: true
      # Allows the dask monitor to cancel the processing
      triggering__dask_monitor__cancel: true
      # The ClusterState needed to cancel the processing
      triggering__dask_monitor__cancel_state: PAUSED | STUCK_SPILL
    # External modules allow to import needed modules in the global scope
    external_modules: # Optional
    - name : math # Name of the module
      alias : m # Optional, alias for example import numpy as "np"
      nested : true # Import all sub attributes/functions from the lib from module import "*"
      # For example to load an external store with @EOStoreFactory.register_store("<name>") decorator
      # Or an external accessor
    - name: empty_test_store
      folder: ./tests/store # Optional, add this folder in sys.path to import modules that are not in the current PYTHON_PATH
    # Breakpoints: activate intermediate data dump
    # see eopf.computing.breakpoint
    breakpoints: # Optional
      all : false # Optional : Activate all breakpoints if true
      ids:
      - example_breakpoint_1 # activate breakpoint named example_breakpoint_1
      folder: ./breakpoints # define the breakpoint folder
      store_params:
      # storage options directly in the payload ( not recommended )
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
      # python module to import from
      module: eopf.computing.utils
      # python class to import from the module
      processing_unit: EORechunkingUnit
      # input products identifications
      inputs: # Optional
        # "processing_unit_input_name" : "I/O input id" | "source_processing_unit_name.outputname"
        l1a: MSI
      # Input auxiliary files
      adfs: # Optional
        # ADFs I/O id
        dem: DEM
      outputs: # Optional
        # "processing_unit_output_name" : "I/O output id", supports regex on the processor output name
        l1a: output_l1a_internal
        # "processing_unit_output_regex" : "I/O output id", supports regex on the processor output name
        l1b_.*: output_folder
        # Special "cache" output to put the product in a temporary folder then reload from disc
        # Only working if triggering__create_temporary=True, it is cleanup at the end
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
      # outputs : Optional , this writes the designated outputs using the I/O output id
      outputs: # Optional
        # "processing_unit_output_name<regex>" : "I/O output id" supports regex matching for "Folder" output
        l1c_.*: outputs_l1c
      # Any parameters to pass to the **kwargs of the ProcessingUnit
      parameters: # Optional
        value: 0.7
        variable_path: "/measurements/stiff"
        variable_name: stiff
        shape:
        - 500
        - 400
    # > I/O section describes all I/O parameters
    I/O:
      # input products descriptions and access parameters
      input_products:
      - id: OLCI
        path: s3::zip::/mnt/1TERA/EOPF/Test_data_unit/S3A_OL_1_EFR____20200101T101517_20200101T101817_20200102T141102_0179_053_179_2520_LN1_O_NT_002.zip
        store_type: safe
        store_params:
        # storage options directly in the payload ( not recommended )
          storage_options :
            key : <key>
            secret : <secret>
            client_kwargs :
              endpoint_url : <url>
              region_name : <region>
      - id: SLICES
        path: zip::/mnt/1TERA/EOPF/Test_data_unit/
        store_type: safe
        # Optional : can be filename, folder or regex (default to filename)
        type: regex
        store_params:
          # glob regex to apply
          regex: "S3A_OL*"
          # Optional : multiplicity of the glob : exactly_one, at_least_one, more_than_one or a digit
          multiplicity: exactly_one
      # Adf inputs are not opened by the triggering, the info is just passed to the ProcessingUnit
      adfs: # Optional
      - id: DEM
        path: zip::/mnt/1TERA/EOPF/ADFS/DEM.zarr
        store_params: {}
      # Outputs descriptors
      output_products:
      - id: output
        path: output.zarr
        # Type can be filename or folder, in case of folder the product name depends on the triggering__use_default_filename EOConfiguration
        type: filename
        # Opening mode should be one of : CREATE CREATE_OVERWRITE or UPDATE (not supported by all stores)
        opening_mode: "CREATE_OVERWRITE"
        # The store type to use
        store_type: zarr
        # Any access parameters
        store_params: {}
      - id: outputs_l1c
        path: "./finals_l1c/"
        opening_mode: "CREATE_OVERWRITE"
        type: folder
        store_type: zarr
        store_params: {}
    # > dask_context : Dask context configuration, see eopf.dask_utils.dask_context_manager
    dask_context: # Optional
      # Cluster type
      cluster_type: local # Optional but if not available "address" is mandatory
      # Direct address of the cluster for address cluster type or no cluster at all
      address : http://scheduler
      # All these parameters are directly given to the dask cluster constructor for example LocalCluster
      cluster_config:
        n_workers : 6
        threads_per_worker : 1
      # All these parameters are directly given to the dask client constructor : https://distributed.dask.org/en/stable/api.html#distributed.Client
      client_config: {}
      # Optional: Activate the dask performance report file writing in this file
      performance_report_file: report.html
      # Optional : Set config on dask side, dict same as in dask.config.set
      dask_config:
        distributed.worker.local_directory: "~/eopf/output"
    # > logging : Any logging file(s) to load to the EOLogging facility
    logging: # Optional
      - "$EOPF_ROOT/logging/conf/default.json"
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
      report_path: "./reports/" # Optional
      config_path: "$EOPF_ROOT/qualitycontrol/config/DUMMY_checklist.json" # Optional
      additional_config_folders:
      - "./config" # Optional
    environment: # Optional : set environment variables before starting dask
      DASK_ROOT_CONFIG : "~/.eopf/dask_config"


and the component respects the following rules:

store_params:
    Any "store_params" tag in the payload file allows those parameters ::

      ---
      store_params:
          # s3 params taken from the common secret, see EOConfiguration().secrets
          s3_secret_alias : <alias>
      # or
      store_params:
      # storage options taken from env vars
        storage_options :
          key : $S3_KEY
          secret : $S3_SECRET
          client_kwargs :
            endpoint_url : $S3_URL
            region_name : $S3_REGION
      # or
      store_params:
      # storage options directly in the payload ( not recommended )
        storage_options :
          key : <key>
          secret : <secret>
          client_kwargs :
            endpoint_url : <url>
            region_name : <region>


dotenv:
    (``optional``) List of dotenv files to load in env vars

general_configuration:
    (``optional``) Add configuration elements to the EOConfiguration to configure the software behaviour.
    Some triggering parameters are also available:

    * **"triggering__use_basic_logging"** : setup a basic logging configuration, useful if the user does not have any logging configuration file
    * **"triggering__validate_run"** : activate the validation around the run method, default to False
    * **"triggering__validate_mode"** : mode of validation in case the validate run is activated. Default STRUCTURE. see :ref:`product_validation`
    * **"triggering__use_default_filename"** : use get_default_filename on eoproduct to construct the path in case of "folder" output, else use eoproduct.name
    * **"triggering__load_default_logging"** : load the default EOPF logging configuration files installed along the software
    * **"triggering__wait_before_exit"** : wait this time before exit dask context etc, in order to access the dask dashboard in case of LocalCluster
    * **"triggering__create_temporary"** : create a temp folder at startup, optional, default to true
    * **"triggering__temporary_shared"** : ensure that the temporary folder is reachable from the workers, default to false
    * **"triggering__clean_temporary"** : Clean the temporary folder if it has been created by triggering
    * **"triggering__error_policy"** : FAIL_FAST by default, see :ref:`exception_handling`
    * **"temporary__folder"** : temporary folder parameters, optional, folder default to gettempdir()
    * **"temporary__folder_s3_secret"** : S3 secret name to get in secrets files, optional, only if using S3
    * **"temporary__folder_create_folder"** : create the temporary_folder if it does not exist, optional, default to true
    * **"triggering__dask_monitor__enabled"** : Enable the dask monitor, see :ref:`dask_monitor`, default true
    * **"triggering__dask_monitor__cancel"** : Allows to cancel remaining computation, default false
    * **"triggering__dask_monitor__state"** : State in which the computation is cancelled


external_modules:
    (``optional``) Add optional external module to the imports, this can be useful for new stores or accessors to be registered

    * **"name"** : name of the module to load, must be installed with the user python context (e.g. venv)
    * **"alias"** : (optional) alias to import module, for example import numpy as "np"
    * **"nested"** : (optional) boolean flag to import all sub attributes/functions equivalent to from module import "*"
    * **"folder"** : (optional) folder to add in sys.path to import the requested module


breakpoints:
    (``optional``) Configure the breakpoint component :ref:`breakpoint-usage`

    * **"all"**: bool, activate all breakpoints, default to False
    * **"folder"**: folder to put the breakpoints
    * **"store_params"**: S3 options
    * **"ids"**: list of activated breakpoint ids


workflow:
    can be an item or a list of
        * **"active"**: (optional) Allows to deactivate this step for testing other execution path
        * **"validate"**: (optional) Allows to deactivate the validation of this unit outputs
        * **"step"**: (information) Step number information, not used during processing
        * **"name"**: identifier for the processing unit, can be used as `related_unit` in **"breakpoints"**
        * **"module"**: string corresponding to the python path of the module (ex: "eopf.computing")
        * **"processing_unit"**: EOProcessingUnit class name (e.g. "SumProcessor")
        * **"inputs"**: dict of product name or processing unit output identifier to use as inputs
          Can also use an output id from output I/O section if a previous processing unit had used it for output writing.
          In this case, this firstly writes it to disc then reload it for the next processing unit.
        * **"outputs"**: dict of output products with their I/O output to use,
          output product name supports python regex matching 'l1b\_.*' for example.
          Special "cache" output type to put the output in temporary cache disc
        * **"adfs"**: dict of adf identifiers to use
        * **"parameters"**: parameters given to the processing unit at execution time

I/O:
    configuration for inputs and outputs

    * **"input_products"**: dictionary used to identify input products to use
        - **"id"**: name to give to :py:class:`~eopf.product.eo_product.EOProduct`
        - **"path"**: uri or path (relative to the runner) to the product (e.g. ``data/S3A_OL_1_EFR____NT_002.SEN3``)
        - **"type"** : (optional, default to filename) "filename" for a single product output. "folder" to list multiple products and regex to apply a regex
        - **"store_type"**: :py:class:`~eopf.store.store_factory.EOStoreFactory` identifier of the store for the given product
        - **"store_params"** : parameters of the store, see the "store_params" section. Must include "regex" if the type is set to regex. Can also contain "multiplicity" for regex


    * **"output_products"**: dictionary used to identify output products to use :
        - **"id"**: name to give to :py:class:`~eopf.product.eo_product.EOProduct`
        - **"path"**: uri or path (relative to the runner) to the product (e.g. ``data/S3A_OL_1_EFR____NT_002.SEN3``)
        - **"store_type"**: :py:class:`~eopf.store.store_factory.EOStoreFactory` identifier of the store for the given product
        - **"store_params"** : parameters of the store, see the "store_params" section
        - **"type"** : (optional, default to filename). "filename" for a single product output. "folder" to retain multiple products underneath, default is to use the get_default_filename of each product. To use the eoproduct.name set "triggering__use_default_filename" to false in the configuration.
        - **"opening_mode"** : (optional, default to CREATE). Specify the opening mode of the output product, only CREATE CREATE_OVERWRITE or UPDATE are supported
        - **"apply_eoqc"** : (optional, default to False). Apply the eoqc processor to the output if true

    * **"adfs"** : dictionary to identify the adfs to use
        - **"id"**: name to give to the ADF
        - **"path"**: uri or path (relative to the runner) to the ADF (e.g. ``data/DEM.zarr``)
        - **"store_params"** : parameters of the store, see the "store_params" section


dask_context
    (``optional``) configuration for :py:class:`~eopf.triggering.conf.dask_configuration.DaskContext`

    * **"cluster_type"**: type of dask cluster that should be used
    * **"cluster_config"**: configuration to pass directly to the dask cluster constructor. For example to the dask.distributed.LocalCluster constructor
    * **"client_config"**: configuration to pass directly to the :py:class:`~dask.distributed.Client`
    * **"dask_config"**: configuration to dask config
    * **"performance_report_file"**: Dask performance report file to write to for example 'report.html' see https://distributed.dask.org/en/latest/diagnosing-performance.html

logging:
    (``optional``) list of configuration files for EOLogging. See :ref:`logging`

config:
    (``optional``) list of configuration files for EOConfiguration. See :ref:`configuration`

eoqc:
    (``optional``) Configuration for the eoqc processor. See :ref:`eoqc-usage`

    * **"config_folder"**: (optional, default to "default", see :ref:`eoqc-usage`).
    * **"parameters"**: (optional, default to {}). Extra EOQC parameters to be used in inspections
    * **"update_attrs"**: (optional, default to True). Update the eoproduct quality attrs
    * **"report_path"**: (optional, default to None). Write EOQC report in this folder
    * **"config_path"**: (optional, default to None). Use this specific checklist file
    * **"additional_config_folders"** : (optional list, default to None). Add these folders to the EOQCConfigBuilder


**A few attention points:**

Here are a few points to bear in mind when editing the payload file:

- If one uses environment variables inside the triggering file, they have to be provided.
- The input, adf and output identifiers that one defines in a step of the triggering workflow, have to
  match the identifiers defined in the I/O and adfs sections.
- The key that one defines in the different outputs of the workflow must match the key from the output
  dictionary defined in the EOProcessing unit. For example, if the processing unit returns the
  following dictionary:

  .. code-block:: python

    {'l1b': output_eoproduct}

  Then this has to be written in the workflow::

    outputs: # Optional
      # 'l1b' is the key defined in the output dict of the processing unit, and output is
      # the identifier that is defined in the "output_products" attribute of the payload
      l1b: output

CLI triggers
------------

Multiple trigger command line tools are provided by the eopf-cpm package inside the **eopf** command, for example

.. code-block:: bash

    $ eopf trigger

shows all available commands to trigger a processing unit from an input yaml file.

Available commands are:

* **eopf kafka-consumer**: run an asynchronous message consumer from the specified kafka server and topic
* **eopf web-server**: run an asynchronous web server exposed to the specified host and port
* **eopf trigger**: load a yaml file as payload following the previous template

  - **kafka**: send a message with the given payload yaml file to the specified kafka server and topic
  - **request**: send a post request with the given payload to the given web server
  - **local**: run :py:meth:`~eopf.triggering.abstract.EOTrigger.run` with the given payload yaml file data


Use example
-----------

To have a concrete use example of the triggering file, please check
`S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_ and
`S3-OLCI-L2 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s3-olci-l2-example/>`_
(the triggering files of both prototypes are located in their respective ``eopf_triggering`` folder)


.. _Python logging configuration dictionary schema: https://docs.python.org/3/library/logging.config.html#logging-config-dictschema
