.. _triggering-usage:


TODO: Attendre les modifs de Benjamin
TODO: orchestrer processeur distant:
préciser le payload utilisé, quelles inputs lui fournir,
-> Dans cette section, préciser comment modifier la conf eopf, le logging, configuration Dask
pour pouvoir configurer et utiliser un fichier de trigering -> Attendre évolutions Dask...
TODO: faire le lien avec l'alias du secrets.json defini dans configuration.rst
TODO: ajouter qu le user doit consulter la doc du processeur à utiliser pour savoir quoi configurer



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
        "breakpoints": [
            {
                "related_unit": "preprocessing_unit",
                "break_mode": "s",
                "storage": "preprocessing_unit.zarr",
                "store_params": {}
            }
        ],
        "workflow": [
            {
                "module": "eopf.qualitycontrol.eo_qc_processor",
                "processing_unit": "EOQCProcessor",
                "name": "preprocessing_unit",
                "inputs": [
                    "OLCI"
                ],
                "parameters": {}
            }
        ],
        "I/O": {
            "modification_mode": "newproduct",
            "inputs_products": [
                {
                    "id": "OLCI",
                    "path": "data/S3B_OL_1_EFR____20220119T092920_20220119T093220_20220120T142503_0179_061_321_3240_LN1_O_NT_002.zarr",
                    "store_type": "zarr",
                    "store_params": {}
                }
            ],
            "output_product": {
                "id": "output",
                "path": "output.zarr",
                "store_type": "zarr",
                "store_params": {}
            }
        },
        "dask_context": {
            "cluster_type": "local",
            "cluster_config": {},
            "client_config": {}
        },
        "logging": {}
    }


and the component respects the following rules:

breakpoints:
    (``optional``) configure the breakpoint component :ref:`breakpoint-usage`

        * **"related_unit"**: reference name of the processing unit concern by this breakpoint
        * **"break_mode"**: one of *r* (retrieve), *s* (skip), *w* (force write).
        * **"storage"**: uri to retrieve or write the breakpoint product
        * **"store_params"**: parameters to give to the :py:class:`EOZarrStore`

workflow:
    can be an item or a list of

        * **"name"**: identifier for the processing unit, can be used as `related_unit` in **"breakpoints"**
        * **"module"**: string corresponding to the python path of the module (ex: "eopf.computing")
        * **"processing_unit"**: EOProcessingUnit class name (ex: "SumProcessor")
        * **"inputs"**: list of product name or processing unit identifier use as inputs.
        * **"parameters"**: parameters to give to the processing unit at run time

I/O:
    configuration for inputs and outputs

        * **"modification_mode"**: one of the following value:

            - **"newproduct"**: Create a new product on **output_product** config path ("w" file mode)
            - **"readonly"**: Read just the input without writing ("r" file mode)
            - **"inplace"**: Update the input ("r+" file mode)

        * **"input_product"** and **"output_product"** (only for "newproduct" mode): dictionary used to identify input (or output) product to use

            - **"id"**: name to give to :py:class:`~eopf.product.eo_product.EOProduct`
            - **"path"**: uri or path (relative to the runner) to the product (ex: ``data/S3A_OL_1_EFR____NT_002.SEN3``)
            - **"store_type"**: :py:class:`~eopf.store.store_factory.EOStoreFactory` identifier of the store for the given product
            - **"store_params"** : parameters of the store:

                .. code-block:: json

                    { "store_params" : { "secret_type[Optional]" : "config/env_vars",
                                       "s3_alias[if secret_type == config]" : "<alias to find in secrets.json>",
                                       "storage_option[ if secret_type != config ]" : {
                                                                                        "key" : "<env_var_key if env_vars>/<key_value>",
                                                                                        "secret" : "<env_var_secret if env_vars>/<secret_value>",
                                                                                        "client_kwargs" : { "endpoint_url" : "<env_var_endpointurl if env_vars>/<endpoint_url_value>",
                                                                                                            "region_name" :  "<env_var_region_name if env_vars>/<region_name_value>"
                                                                                                            }
                                                                                     }
                                    }
                    }


dask_context
    (``optional``) configuration for :py:class:`~eopf.triggering.conf.dask_configuration.DaskContext`

        * **"cluster_type"**: type of dask cluster the should be used
        * **"cluster_config"**: configuration to five to the dask cluster
        * **"client_config"**: configuration for the :py:class:`~dask.distributed.Client`

logging:
    (``optional``) configuration for dask logging, if you are in a ``distributed`` context, can be one of the ``old-style`` and ``new-style`` configuration scheme
    otherwise only ``new-style`` is supported.

        * ``old-style``: key-value pairs of logger name and logging level. Format can be done by adding ``distributed.admin.log-format``.

            .. code-block:: python

                {
                    "distributed.client": "info",
                    "eopf": "critical",
                    "distributed.admin.log-format": "%(asctime)s : %(levelname)s : %(module)s : %(funcName)s",
                }

        * ``new-style``: python logging library style, see `Python logging configuration dictionary schema`_ to learn more about this format.

            .. code-block:: python

                {
                    "version": 1,
                    "loggers": {
                        "eopf": {
                            "handlers": ["console"]
                        }
                    },
                    "handlers": {
                        "console": {
                            "class": "logging.StreamHandler",
                            "level": "INFO",
                            "formatter": "default-fmt"
                        }
                    },
                    "formatters": {
                        "default-fmt": {
                            "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
                        }
                    }
                }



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
