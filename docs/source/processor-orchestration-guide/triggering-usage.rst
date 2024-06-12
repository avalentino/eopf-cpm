.. _triggering-usage:

What is triggering and how to use it ?
======================================

.. spelling:word-list::

    newproduct
    SumProcessor

Triggering is a tool that allows eopf-cpm users to facilitate the launch of a processor:
this module automatically manages the chaining of the various components of a processor. All the user needs to do is
to provides in a (yaml) triggering file (also called payload) all necessary parameters that are required to launch the processor.
The main necessary parameters are:

- Processor inputs and outputs
- Processing units to be called
- Breakpoints (to generate intermediate outputs) if needed
- Other context parameters such as the Dask context

The triggering module is related to the component that runs (in one way or another) the computing component.
The base class :py:class:`~eopf.triggering.abstract.EOTrigger` provides a method that parses a payload and executes
the processing unit from the payload.

Payload definition
------------------

The payload data is a yaml file that follows the below pattern, the following yaml template can be found in the installation folder
``eopf/triggering/example/trigger.yaml`` ::

    # Triggering payload example
    # Any tag with #Optional can be absent from the payload
    #
    ---
    # > general configuration will populate the EOConfiguration dictionary,
    # The priority policy of parameters is this one :
    # config_files > general_configuration > env variables starting with EOPF_
    general_configuration: # Optional
      logging:
        level: DEBUG
      # setup a basic logging configuration
      triggering__use_basic_logging: true
      # Wait before stopping the dask cluster, useful for LocalCluster to access the dashboard before exit
      triggering__wait_before_exit: 90
      # Export the dask graph for variables at writing time
      dask__export_graphs: ./graphs/
    # external modules allows to import needed modules in the global scope
    external_modules: # Optional
    - name : math # Name of the module
      alias : m # Optional, alias for example import numpy as "np"
      nested : true # Import all sub attributes/functions from the lib from module import "*"
    - name : tests.store.empty_test_store
    # > breakpoints: activate intermediate data dump
    # see eopf.computing.breakpoint
    # WRITE mode : write the entire outputs EOProducts of the ProcessingUnit in the zarr associated storage
    # FORCE_WRITE mode : Same as WRITE but overload exvec les gens de mon projet ce midi, et demain midi aussiisting breakpoint
    # RETRIEVE mode: replace the computed output of the ProcessingUnit by a disc read product
    # SKIP mode: do nothing
    breakpoints: # Optional
    # name of the step in workflow>name
    - related_step_name: example_processor_1
      # see eopf.computing.breakpoint.BreakMode
      break_mode: WRITE
      storage_dict:
        # Will write the "out" output of the processing unit to this storage
        out:
          storage: breakpoint.zarr
          store_params:
          # s3 params taken from the secret files, see EOConfiguration().secrets
            s3_secret_alias : common
    - related_step_name: example_processor_2
      break_mode: WRITE
      storage_dict:
        # Will write the "out" output of the processing unit to this storage
        out:
          storage: breakpoint_2.zarr
          store_params:
          # storage options taken from env vars
            storage_options :
              key : $S3_KEY
              secret : $S3_SECRET
              client_kwargs :
                endpoint_url : $S3_URL
                region_name : $S3_REGION
    # > worflow : define the processing unit orchestration workflow
    # the workflow should describe an acyclic graph
    workflow:
    - name: example_processor_1
      # Activate or not this unit, if not actived its outputs will not be available
      active : true # Optional
      # python module to import from
      module: eopf.computing.utils
      # python class to import from the module
      processing_unit: EORechunkingUnit
      # input products IDs
      inputs: # Optional
        # "processing_unit_input_name" : "I/O input id" | "source_processing_unit_name.outputname"
        l1a: OLCI
      # Input auxiliary files
      adfs: # Optional
        # ADFS I/O Id
        dem: DEM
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
        # in this example we put in input the previous output of the other ProcessingUnit
        l1b: example_processor_1.out
      adfs: # Optional
        dem: DEM
      # outputs : Optional , will write the designated outputs using the I/O output Id
      outputs: # Optional
        # "processing_unit_output_name" : "I/O output id"
        l1c: output
      # Any parameters to pass to the **kwargs of the ProcessingUnit
      parameters: # Optional
        value: 0.7
        variable_path: "/measurements/stiff"
        variable_name: stiff
        shape:
        - 500
        - 400
    # > I/O section describe all I/O parameters
    I/O:
      # input products descriptions and access parameters
      input_products:
      - id: OLCI
        path: zip::/mnt/1TERA/EOPF/Test_data_unit/S3A_OL_1_EFR____20200101T101517_20200101T101817_20200102T141102_0179_053_179_2520_LN1_O_NT_002.zip
        store_type: safe
        store_params:
        # storage options directly in the payload ( not recommended )
          storage_options :
            key : <key>
            secret : <secret>
            client_kwargs :
              endpoint_url : <url>
              region_name : <region>
      # Adf inputs, will not be opened by the triggering, the info are just passed to the ProcessingUnit
      adfs: # Optional
      - id: DEM
        path: zip::/mnt/1TERA/EOPF/ADFS/DEM.zarr
        store_params: {}
      # Outputs descriptors
      output_products:
      - id: output
        path: output.zarr
        # Type can be filename or folder, in case of folder the product naming will depends on the triggering__use_default_filename EOConfiguration
        type: filename
        # Opening mode, should be one of : CREATE CREATE_OVERWRITE or UPDATE(not supported by all stores)
        opening_mode: "CREATE_OVERWRITE"
        # The store type to use
        store_type: zarr
        # Any access parameters
        store_params: {}
      - id: outputs
        path: "./finals/"
        opening_mode: "CREATE_OVERWRITE"
        type: folder
        store_type: zarr
        store_params: {}
    # > dask_context : Dask context configuration, see eopf.daskconfig.dask_context_manager
    dask_context: # Optional
      # on of ClusterType
      cluster_type: local # Optional but if not available "address" is mandatory
      # Direct address of the cluster for address cluster type or no cluster at all
      address : http://scheduler
      # All these parameters will be directly given to the dask cluster constructor for example LocalCluster
      cluster_config:
        n_workers : 6
        threads_per_worker : 1
      # All these parameters will be directly given to the dask client constructor : https://distributed.dask.org/en/stable/api.html#distributed.Client
      client_config: {}
      # Activate the dask performance report file writing in this file
      performance_report_file: report.html
    # > logging : Any logging file(s) to load to the EOLogging facility
    logging: # Optional
      - "$EOPF_ROOT/logging/conf/default.json"
    # > config : Any config file(s) to load to the EOConfiguration facility, general_configuration and env variables will overload them
    config: # Optional
      - "$EOPF_ROOT/config/default/eopf.toml"
    # > secret : Any secret files to be loaded in the secrets dictionary of EOConfiguration
    secret: # Optional
      - "$EOPF_CONFIG/secrets.json"


and the component respects the following rules:

store_params:
    Any "store_params" tag in the payload file will allow those parameters ::

      ---
      store_params:
          # s3 params taken from the common secret, see EOConfiguration().secrets
          s3_secret_alias : <alias>
      # or
      store_params:
      # storage options taken from env vars
      - storage_options :
        - key : $S3_KEY
          secret : $S3_SECRET
          client_kwargs :
          - endpoint_url : $S3_URL
            region_name : $S3_REGION
      # or
      store_params:
      # storage options directly in the payload ( not recommended )
      - storage_options :
        - key : <key>
          secret : <secret>
          client_kwargs :
          - endpoint_url : <url>
            region_name : <region>

general_configuration:
    (``optional``) Add configuration elements to the EOConfiguration to configure the software behaviour.
    Some triggering parameters are also available:

    * **"triggering__use_basic_logging"** : setup a basic logging configuration, useful if you don't have logging configuration files
    * **"triggering__validate_run"** : Activate the validation around the run method
    * **"triggering__use_default_filename"** : Use get_default_filename on eoproduct to construct the path in case of "folder" output, else use eoproduct.name
    * **"triggering__load_default_logging"** : Load the default EOPF logging configuration files installed along the software
    * **"triggering__wait_before_exit"** : Wait this time before exit dask context etc, in order to access the dask dashboard in case of LocalCluster

external_modules:
    (``optional``) Add optional external module to the imports, can be usefull for new stores or accessors to be registered

    * **"name"** : name of the module to load, must be installed withon your python context (venv etc)
    * **"alias"** : (optional) alias to import modle a for example import numpy as "np"
    * **"nested"** : (optional) boolean flag to import all sub attributes/functions equivalent to from module import "*"


breakpoints:
    (``optional``) configure the breakpoint component :ref:`breakpoint-usage`

    * **"related_unit"**: reference name of the processing unit concern by this breakpoint
    * **"break_mode"**: one of *RETRIEVE* *SKIP* *RETRIEVE* *FORCE_WRITE*.
    * **"storage_dict"**: dictionary to setup the breakpoint products
        - **"storage"**: uri to retrieve or write the breakpoint product
        - **"store_params"**: parameters to give to the :py:class:`EOZarrStore`

workflow:
    can be an item or a list of
        * **"active"**: (optional) Allows to deactivate this step
        * **"step"**: (information) Step number information, not used during processing
        * **"name"**: identifier for the processing unit, can be used as `related_unit` in **"breakpoints"**
        * **"module"**: string corresponding to the python path of the module (ex: "eopf.computing")
        * **"processing_unit"**: EOProcessingUnit class name (ex: "SumProcessor")
        * **"inputs"**: dict of product name or processing unit output identifier to use as inputs.
        * **"outputs"**: dict of output product with their I/O output tu use.
        * **"adfs"**: dict of adfs identifier to use.
        * **"parameters"**: parameters to give to the processing unit at run time

I/O:
    configuration for inputs and outputs

    * **"input_products"**: dictionary used to identify inputs  product to use
        - **"id"**: name to give to :py:class:`~eopf.product.eo_product.EOProduct`
        - **"path"**: uri or path (relative to the runner) to the product (ex: ``data/S3A_OL_1_EFR____NT_002.SEN3``)
        - **"store_type"**: :py:class:`~eopf.store.store_factory.EOStoreFactory` identifier of the store for the given product
        - **"store_params"** : parameters of the store see the "store_params" section

    * **"output_products"**: dictionary used to identify outputs product to use :
        - **"id"**: name to give to :py:class:`~eopf.product.eo_product.EOProduct`
        - **"path"**: uri or path (relative to the runner) to the product (ex: ``data/S3A_OL_1_EFR____NT_002.SEN3``)
        - **"store_type"**: :py:class:`~eopf.store.store_factory.EOStoreFactory` identifier of the store for the given product
        - **"store_params"** : parameters of the store see the "store_params" section
        - **"type"** : (optional, default to filename ) only for outputs. "filename" for a single product output. "folder" to retain multiple products underneath, default is to use the get_default_filename of each products. To use the eoproduct.name set "triggering__use_default_filename" to false in the configuration.
        - **"opening_mode"** : (optional, default to CREATE). Specify the opening mode of the output product, only CREATE CREATE_OVERWRITE or UPDATE supported

    * **"adfs"** : dictionary to identify the adfs to use
        - **"id"**: name to give to the ADF
        - **"path"**: uri or path (relative to the runner) to the product (ex: ``data/DEM.zarr``)
        - **"store_params"** : parameters of the store see the "store_params" section


dask_context
    (``optional``) configuration for :py:class:`~eopf.triggering.conf.dask_configuration.DaskContext`

    * **"cluster_type"**: type of dask cluster the should be used
    * **"cluster_config"**: configuration to pass directly to the dask cluster constructor. For example to the dask.distributed.LocalCluster constructor
    * **"client_config"**: configuration to pass directly to the :py:class:`~dask.distributed.Client`
    * **"performance_report_file"**: Dask performance report file to write to for ex 'report.html' see https://distributed.dask.org/en/latest/diagnosing-performance.html

logging:
    (``optional``) list of configuration files for EOLogging. See :ref:`logging`

config:
    (``optional``) list of configuration files for EOConfiguration. See :ref:`configuration`

|

**A few attention points:**

Here are a few points to bear in mind when editing your payload file:

- If you use environment variable inside your triggering file don't forget to set them.
- The input, adfs and output identifiers that you define in a step of your triggering workflow have to
  match the identifiers defined in the I/O, adfs and output_products sections.
- The key that you define in the different outputs of your workflow must match the key from the output
  dictionary defined in your EOProcessing unit. For example, if your processing unit returns the
  following dictionary:

  .. code-block:: python

    {'l1b': output_eoproduct}

  Then you will have to write the following in your workflow::

    outputs: # Optional
      # 'l1b' is thekey defined in the output dict of the processing unit, and output is
      # the identifier that you defined in the "output_products" attribute of the payload
      l1b: output

CLI triggers
------------

Multiple Trigger commands are provided by the eopf-cpm package inside the **eopf** command, for example

.. code-block:: bash

    $ eopf trigger

will show you all available commands to trigger a processing unit from an input json file.

Available commands are:

* **eopf kafka-consumer**: run an asynchronous message consumer from the specified kafka server and topic
* **eopf web-server**: run an asynchronous web server exposed to the specified host and port
* **eopf trigger**: load a json file as payload following the previous template

  - **kafka**: send a message with the given payload json file to the specified kafka server and topic
  - **request**: send a post request with the given payload to the given web server
  - **local**: run :py:meth:`~eopf.triggering.abstract.EOTrigger.run` with the given payload json file data


Use example
-----------

TO have a concrete use example of the triggering file, please check
`S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_ and
`S3-OLCI-L2 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s3-olci-l2-example/>`_
(the triggering files of both prototypes are located in their respective ``eopf_triggering`` folder)


.. _Python logging configuration dictionary schema: https://docs.python.org/3/library/logging.config.html#logging-config-dictschema
