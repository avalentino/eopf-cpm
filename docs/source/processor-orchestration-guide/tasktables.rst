.. _tasktables:

#########################
TaskTables
#########################

In this whole section 'orchestrator' means the system that is integrating the EOPF Processors in a global ecosystem with a STAC Catalog, resources management ( Kube, SLURM)...
It is in charge of orchestrating a whole production service. For example reference system is an orchestrator : https://github.com/RS-PYTHON
This orchestrator will then need an CQL engine to perform the queries and inject the needed variables either at a global scope or from the
STAC properties of the STAC Catalog. In Reference System this is done using :  https://github.com/RS-PYTHON/pygeofilter


In order to select the correct products and orchestrate them Master processors (L0 Processor for example) provides Tasktables associated with their running mode available.
These tasktables will provide the list of requested inputs and Adfs to run a processing unit in the selected mode.
Selection rules are expressed in cql2-json as in STAC catalog requests.

This tasktable is made to fill the corresponding processing unit `workflow` part of the triggering payload (see :ref:`triggering-usage`)

All the other section of the payload are in charge of the orchestration to fill. For example the dask and logging configuration.

For the I/O section the orchestrator has to fill it with the data location and access configuration.



  .. jupyter-execute::

    from eopf.computing.utils import EOExtractRoiUnit

    modes = EOExtractRoiUnit.get_available_modes()
    default_mode = EOExtractRoiUnit.get_default_mode()
    tasktable = EOExtractRoiUnit.get_tasktable_description(default_mode)


A command line is also available:

    .. code-block:: console

        eopf trigger tasktable "eopf.computing.utils"  EOExtractRoiUnit

        eopf trigger tasktable --help
        >> Usage: eopf trigger tasktable [OPTIONS] MODULE_NAME PU_NAME
        >> Request the tasktable description from module_name/pu_name
        >> Args:
        >>   module_name = python module to load the ProcessingUnit from
        >>   pu_name = python ProcessingUnit
        >>   --output-file = File to write tasktable to
        >>   --mode = Processing mode to request the tasktable
        >>   --list-mode = List the available mode for the ProcessingUnit and exit ( no
        >>                 Tasktable in this case)
        >>   --list-params = List the parameters for the ProcessingUnit and exit ( no
        >>                 Tasktable in this case)
        >> Options:
        >> --output-file PATH
        >> --mode TEXT
        >> --list-mode
        >> --list-params
        >> --help              Show this message and exit.

Here is a description of the tasktable content:

.. code-block:: text

    {
        # Version of the processor
        "version": "06.17",
        # Name of the processor
        "processor_name": "S03OLCEFR",
        # Input products selection rules to fill the input section of payload file for this processor
        "input_products": [
            {
                # Mode in witch this input will be needed, "always" is a special value
                "mode": "always",
                # The processor can not be run without this input. This reflect the get_mandatory_input() function of
                # processing unit
                "mandatory": true,
                # The name in the input section of the processing unit
                "name": "l0",
                # These are the list of alternatives request to a STAC CATALOG to retrieve the actual input product
                "alternatives": [
                    {
                        # Priority order of the input in the stack or requests 1 -> 2 -> 3 ...
                        "order": "1",
                        # The actual CQL2-JSON query
                        # Any non standard CQL function have to be registered to the engine
                        "stac_query": {
                            "filter-lang": "cql2-json",
                            "filter": {
                                "op": "and",
                                "args": [
                                    {
                                        "op": "=",
                                        "args": [
                                            {
                                                # STAC property to use in the catalog
                                                "property": "product_type"
                                            },
                                            # local_variables values are taken from this query local_variable dict below
                                            "{local_variables.product_type}"
                                        ]
                                    },
                                    {
                                        # Non standard operator that need to be registered on the engine side
                                        "op": "t_intersects_offset",
                                        "args": [
                                            {
                                                # STAC property to use in the catalog
                                                "property": "start_datetime"
                                            },
                                            {
                                                "interval": [
                                                    "{start_datetime}",
                                                    "{datetime}"
                                                ]
                                            },
                                            {
                                                "start_offset": "{local_variables.dTa}"
                                            },
                                            {
                                                "end_offset": "{local_variables.dTb}"
                                            }
                                        ]
                                    }
                                ]
                            },
                            # Sorting of stac results
                            "sortby": [
                                {
                                    # STAC property to use for sorting
                                    "field": "start_datetime",
                                    # Direction of sort
                                    "direction": "desc"
                                }
                            ],
                            # Maximum 3 products to select
                            "limit": 3
                        },
                        # Local variables to use for the query
                        "local_variables": {
                            "product_type": "S3OLCL0_",
                            "dTa": -1000,
                            "dTb": 10800
                        },
                        # Request result validation rules
                        "validation_rules": {
                            # Minimum multiplicity, can be more than 1
                            "minimum_products": 1,
                            # Allow duplicate in STAC result
                            "duplication": false
                        }
                    }
                ]
            }
        ],
        # ADF input section to fill the ADF input section of the processing unit paylod
        "input_adfs": [
            {
                # Mode in which it is requested
                "mode": "always",
                # Mandatory to run the processor ? Should reflect processor.get_mandatory_adf_list()
                "mandatory": true,
                # Name of the adf in the payload
                "name": "ecmwf",
                # These are the list of alternatives request to a STAC CATALOG to retrieve the actual input ADF
                "alternatives": [
                    {
                        # Priority order of the input in the stack or requests 1 -> 2 -> 3 ...
                        "order": "1",
                        # The actual CQL2-JSON query
                        # Any non standard CQL function have to be registered to the engine
                        "stac_query": {
                            "filter-lang": "cql2-json",
                            "filter": {
                                "op": "and",
                                "args": [
                                    {
                                        "op": "=",
                                        "args": [
                                            {
                                                # STAC property to use in the catalog
                                                "property": "product_type"
                                            },
                                            # local_variables values are taken from this query local_variable dict below
                                            "{local_variables.product_type}"
                                        ]
                                    },
                                    {
                                        "op": "t_intersects_offset",
                                        "args": [
                                            {
                                                "property": "start_datetime"
                                            },
                                            {
                                                "interval": [
                                                    # global_variables values have to be provided by the query executor reflecting the context
                                                    "{global_variables.start_datetime}",
                                                    "{global_variables.end_datetime}"
                                                ]
                                            },
                                            {
                                                # local_variables values are taken from this query local_variable dict below
                                                "start_offset": "{local_variables.dTa}"
                                            },
                                            {
                                                # local_variables values are taken from this query local_variable dict below
                                                "end_offset": "{local_variables.dTb}"
                                            }
                                        ]
                                    }
                                ]
                            },
                            # Sorting rule
                            "sortby": [
                                {
                                    "field": "start_datetime",
                                    "direction": "desc"
                                }
                            ],
                            "limit": 3
                        },
                        "local_variables": {
                            "product_type": "ADF_ECMWA_",
                            "dTa": 0,
                            "dTb": 0
                        },
                        "validation_rules": {
                            "minimum_products": 1,
                            "duplication": false
                        }
                    }
                ]
            },
            {
                # Mode in which it is requested
                "mode": "always",
                # Mandatory to run the processor ? Should reflect processor.get_mandatory_adf_list()
                "mandatory": true,
                # Name of the adf in the payload
                "name": "mpl_orbpre",
                # These are the list of alternatives request to a STAC CATALOG to retrieve the actual input ADF
                "alternatives": [
                    {
                        # Priority order of the input in the stack or requests 1 -> 2 -> 3 ...
                        "order": "1",
                        # The actual CQL2-JSON query
                        # Any non standard CQL function have to be registered to the engine
                        "stac_query": {
                            "filter-lang": "cql2-json",
                            "filter":
                            {
                                "op": "and",
                                "args": [
                                    {
                                        "op": "=",
                                        "args": [
                                            {
                                            "property": "platform"
                                            },
                                            "{local_variables.platform}"
                                        ]
                                    },
                                    {
                                        "op": "=",
                                        "args": [
                                            {
                                                # STAC property to use in the catalog
                                                "property": "product_type"
                                            },
                                            # local_variables values are taken from this query local_variable dict below
                                            "{local_variables.product_type}"
                                        ]
                                    },
                                    {
                                        "op": "t_intersects_offset",
                                        "args": [
                                            {
                                                "property": "start_datetime"
                                            },
                                            {
                                                "interval": [
                                                    # global_variables values have to be provided by the query executor reflecting the context
                                                    "{global_variables.start_datetime}",
                                                    "{global_variables.end_datetime}"
                                                ]
                                            },
                                            {
                                                # local_variables values are taken from this query local_variable dict below
                                                "start_offset": "{local_variables.dTa}"
                                            },
                                            {
                                                # local_variables values are taken from this query local_variable dict below
                                                "end_offset": "{local_variables.dTb}"
                                            }
                                        ]
                                    }
                                ]
                            },
                            # Sorting rule
                            "sortby": [
                                {
                                    "field": "start_datetime",
                                    "direction": "desc"
                                }
                            ],
                            "limit": 3
                        },
                        "local_variables": {
                            "product_type": "ADF_ECMWA_",
                            "dTa": 0,
                            "dTb": 0,
                            "platform": "sentinel-1a"
                        },
                        "validation_rules": {
                            "minimum_products": 1,
                            "duplication": false
                        }
                    }
                ]
            }
        ],
        # Global variable list to provide to run this tasktable queries, informational for the query engine
        "global_variables": [
            "start_datetime",
            "end_datetime"
        ],
        # Output products that will be provided by the processing unit to use in the triggering payload
        # This is informational to be able to build th workflow triggering part
        "output_products": [
            {
                # Name of the output to get from the processing unit
                "name": "olcefr",
                "product_type": "S03OLCEFR"
                # Mode in which it will be provided
                "mode": "always",
            }
        ]
    }


Them after processing the tasktable the orchestrator should generate the corresponding workflow part :


.. code-block:: yaml

    workflow:
    - name: S03OLCEFR
      # Activate or not this unit, if not active its outputs will not be available
      active : true # Optional
      # Validate or not the outputs when triggering__validate_run is activated
      validate : false
      # python module to import from
      module: s3.olci.efr
      # python class to import from the module
      processing_unit: S03OLCEFR
      # input products identifications
      inputs:
        l0: l0_4545665734
      # Input auxiliary files
      adfs:
        ecmwf: ecmwf_131321321
        mpl_orbpre:  mpl_orbpre_54541983
      outputs:
        olcefr : output_olcefr_1231315468


l0_4545665734, ecmwf_131321321 and output_olcefr_1231315468 have to be provided in the I/O section by the orchestrator with their access details:


.. code-block:: yaml

    # > I/O section describes all I/O parameters
    I/O:
      input_products:
      - id: l0_4545665734
        path: s3::input_buckets/l0_4545665734
        store_type: zarr
        store_params:
        # storage options directly in the payload ( not recommended )
          storage_options :
            key : $S3_KEY
            secret : $S3_SECRET
            client_kwargs :
              endpoint_url : $S3_URL
              region_name : $S3_REGION
      # Adf inputs are not opened by the triggering, the info is just passed to the ProcessingUnit
      adfs: # Optional
      - id: ecmwf_131321321
        path: /shared/exec_context/4546541321/ecmwf_131321321
        store_params: {}
      - id: mpl_orbpre_54541983
        path: /shared/exec_context/4546541321/mpl_orbpre_54541983
        store_params: {}
      # Outputs descriptors
      output_products:
      - id: output_olcefr_1231315468
        path: /shared/exec_context/4546541321/output_olcefr_1231315468
        # Type can be filename or folder, in case of folder the product name depends on the triggering__use_default_filename EOConfiguration
        type: filename
        # Opening mode should be one of : CREATE CREATE_OVERWRITE or UPDATE (not supported by all stores)
        opening_mode: "CREATE_OVERWRITE"
        # The store type to use
        store_type: zarr
        # Any access parameters
        store_params: {}
