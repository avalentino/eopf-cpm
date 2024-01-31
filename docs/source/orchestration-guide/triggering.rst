.. _triggering-usage:

What is triggering and how to use it
====================================

.. spelling:word-list::

    newproduct
    SumProcessor

The triggering module is related to the component that runs (in one way or another) the computing component.

The base class :py:class:`~eopf.triggering.abstract.EOTrigger` provides a method that parses a payload and executes
the processing unit from the payload.


Payload definition
------------------

The payload data is a dictionary that follows the below pattern::

    {
        "general_configuration" : {
            "logging" : {"level" :  "DEBUG"},
            "triggering__validate_run" : true,
            "triggering__use_default_filename" : true,
            "triggering__use_basic_logging" : true,
            "triggering__load_default_logging" : False
        },
        "breakpoints": [
            {
                "related_unit": "preprocessing_unit",
                "break_mode": "WRITE",
                "storage_dict" : {
                    "out" : {
                            "storage": "preprocessing_unit.zarr",
                            "store_params": {
                                        "secret_type" : "config",
                                        "s3_alias" : "common"
                            }
                    }
            },
            {
                "related_unit": "preprocessing_unit_bis",
                "break_mode": "FORCE_WRITE",
                "storage_dict" : {
                    "out" : {
                            "storage": "preprocessing_unit.zarr",
                            "store_params": {
                                        "secret_type" : "env_vars",
                                        "storage_option" : {
                                                            "key" : "S3_COMMON_KEY",
                                                            "secret" : "S3_COMMON_SECRET",
                                                            "client_kwargs" : { "endpoint_url" : "S3_COMMON_URL",
                                                                                "region_name" :  "S3_COMMON_REGION"
                                                                              }
                                                            }
                                             }
                            }
                    }
            }
        ],
        "workflow": [
            {
                "step" : 1,
                "active" : true,
                "module": "eopf.qualitycontrol.eo_qc_processor",
                "processing_unit": "EOQCProcessor",
                "name": "preprocessing_unit",
                "inputs": {
                    "in1" : "OLCI"
                },
                "outputs": {
                    "out" : "outputs"
                },
                "parameters": {
                    "threshold" : 0.1152
                }
            },
            {
                "step" : 2,
                "active" : true,
                "module": "eopf.qualitycontrol.eo_qc_processor",
                "processing_unit": "EOQCProcessor",
                "name": "preprocessing_unit_bis",
                "inputs": {
                    "in1" : "preprocessing_unit.out"
                },
                "outputs": {
                    "out" : "output"
                },
                "parameters": {
                    "threshold" : 0.44152
                }
            }
        ],
        "I/O": {
            "inputs_products": [
                {
                    "id": "OLCI",
                    "path": "data/S3B_OL_1_EFR____20220119T092920_20220119T093220_20220120T142503_0179_061_321_3240_LN1_O_NT_002.zarr",
                    "store_type": "zarr",
                    "store_params": {}
                }
            ],
            "output_products": [
            {
                "id": "output",
                "path": "output.zarr",
                "type": "filename",
                "store_type": "zarr",
                "store_params": {},
            },
            {
                "id": "outputs",
                "path": "finals/",
                "type": "folder",
                "store_type": "zarr",
                "store_params": {},
            }
            ]
        },
        "dask_context": {
            "cluster_type": "local",
            "cluster_config": {},
            "client_config": {}
        },
        "logging": ["my_home/eopf_logging/eopf.json"]
        "config": ["my_home/eopf_confing/eopf.toml"]
    }


and the component respects the following rules:

store_params:
    Any "store_params" tag will allow those parameters :

    .. code-block:: json
    {
       "store_params":{
          "secret_type[Optional]":"config/env_vars/flat",
          "s3_alias[if secret_type == config]":"<alias to find in secrets.json>",
          "storage_option[ if secret_type != config ]":{
             "key":"<env_var_key if env_vars>/<key_value>",
             "secret":"<env_var_secret if env_vars>/<secret_value>",
             "client_kwargs":{
                "endpoint_url":"<env_var_endpointurl if env_vars>/<endpoint_url_value>",
                "region_name":"<env_var_region_name if env_vars>/<region_name_value>"
             }
          }
       }
    }


general_configuration:
    (``optional``) Add configuration elements to the EOConfiguration to configure the software behaviour.
    Some triggering parameters are also available:
    * **"triggering__use_basic_logging"** : setup a basic logging configuration, usefull if you don't have logging configuration files
    * **"triggering__validate_run"** : Activate the product validation on the run outputs
    * **"triggering__use_default_filename"** : Use get_default_filename on eoproduct to construct the path in case of "folder" output, else use eoproduct.name
    * **"triggering__load_default_logging"** : Load the default EOPF logging configuration files installed allong the software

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
        * **"parameters"**: parameters to give to the processing unit at run time

I/O:
    configuration for inputs and outputs


        * **"input_products"** and **"output_products"**: dictionary used to identify inputs (or outputs) product to use

            - **"id"**: name to give to :py:class:`~eopf.product.eo_product.EOProduct`
            - **"path"**: uri or path (relative to the runner) to the product (ex: ``data/S3A_OL_1_EFR____NT_002.SEN3``)
            - **"store_type"**: :py:class:`~eopf.store.store_factory.EOStoreFactory` identifier of the store for the given product
            - **"store_params"** : parameters of the store see the "store_params" section
            - **"type"** : (optional, default to filename ) only for outputs. "filename" for a single product output. "folder" to retain multiple products underneath, default is to use the get_default_filename of each products. To use the eoproduct.name set "triggering__use_default_filename" to false in the configuration.


dask_context
    (``optional``) configuration for :py:class:`~eopf.triggering.conf.dask_configuration.DaskContext`

        * **"cluster_type"**: type of dask cluster the should be used
        * **"cluster_config"**: configuration to five to the dask cluster
        * **"client_config"**: configuration for the :py:class:`~dask.distributed.Client`

logging:
    (``optional``) list of configuration files for EOLogging.

config:
    (``optional``) list of configuration files for EOConfiguration.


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


.. _Python logging configuration dictionary schema: https://docs.python.org/3/library/logging.config.html#logging-config-dictschema
