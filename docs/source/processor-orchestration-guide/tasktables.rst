.. _tasktables:

#########################
Task Tables
#########################

In the Earth Observation (EO) cloud processing domain, the terms workflow, task, payload, and job 
are used with fairly consistent meanings across platforms (e.g., ESA EOPF, DIAS environments, 
Kubernetes-based processors, Airflow/Argo, and commercial EO clouds). 
The definitions below reflect standard usage, with emphasis on scalable, automated EO production systems.

**Definitions**

A **workflow** is an orchestrated, ordered set of processing steps that together implement 
a complete EO processing or production logic. It is a logical processing chain describing 
how EO products are generated through multiple processing steps.
In EOPF, a workflow is a declarative description of an ordered and possibly branching set 
of processing tasks that together implement an end-to-end Earth Observation processing logic.

A **task** is a single processing unit within a workflow, performing a well-defined operation, 
typically corresponding to one processor or algorithm, with specified input types, output types, 
and some parameters.

A **payload** is the data and parameters provided to a task or workflow instance at execution time. 
It is the execution-specific context supplied to a workflow or task.
In EOPF, the payload is the set of input data references, configuration parameters, 
and contextual information provided at execution time to a workflow or task.

A **job** is a concrete time execution instance of a workflow or a task, 
created when process is triggered with a specific payload.

•	A Workflow defines the processing logic and the ordered Tasks required to generate an EO product.
•	A Task represents a single processing operation with defined interfaces.
•	A Job is created for each execution of a Workflow or Task.
•	A Payload provides all execution-specific inputs and parameters required by a Job.
•	A Workflow aggregates Tasks, together they define how and what the process generates.
•	A Job instantiates a Workflow or a Task, and provides execution and traceability.
•	A Job is bound to a Payload at submission time.
•	Tasks encapsulate algorithms and are executed by Jobs.

In this whole section, **orchestrator** means the system that integrates the EOPF Processors 
with a STAC catalog and resources management (Kube, SLURM, etc).
It is in charge of orchestrating a whole production service. For example, Copernicus Reference System 
is an orchestrator : https://github.com/RS-PYTHON 
This orchestrator needs a CQL engine to perform the queries and inject the needed variables either 
at a global scope or from the STAC properties of the STAC Catalog. 
In Reference System this is done using :  https://github.com/RS-PYTHON/pygeofilter

In order to select the correct products and orchestrate them, Master processors (L0 Processor for example) 
provides Task Tables (TT) associated with their available execution modes.
The TT provide the list of requested inputs and ADFs to execute a processing unit in the selected mode.
Selection rules are expressed in cql2-json as in STAC catalog requests.

This TT is made to fill the corresponding processing unit `workflow` part of the triggering payload 
(see :ref:`triggering-usage`)

All the other sections of the payload are in charge of the orchestration to fill, 
for example, the dask and logging configuration.

For the I/O section, the orchestrator has to fill it with the data location and access configuration.



  .. jupyter-execute::

    from eopf.computing.utils import EOExtractRoiUnit

    modes = EOExtractRoiUnit.get_available_modes()
    default_mode = EOExtractRoiUnit.get_default_mode()
    tasktable = EOExtractRoiUnit.get_tasktable_description(default_mode)


A command line is also available:

    .. code-block:: bash

        eopf trigger tasktable "eopf.computing.utils"  EOExtractRoiUnit

        eopf trigger tasktable --help
        >> Usage: eopf trigger tasktable [OPTIONS] MODULE_NAME PU_NAME
        >> Request the tasktable description from module_name/pu_name
        >> Args:
        >>   module_name = python module to load the ProcessingUnit from
        >>   pu_name = python ProcessingUnit
        >>   --output-file = File to write tasktable to
        >>   --mode = Processing mode to request the tasktable
        >>   --list-mode = List the available modes for the ProcessingUnit and exit (no
        >>                 tasktable in this case)
        >>   --list-params = List the parameters for the ProcessingUnit and exit (no
        >>                 tasktable in this case)
        >> Options:
        >> --output-file PATH
        >> --mode TEXT
        >> --list-mode
        >> --list-params
        >> --help              Show this message and exit.

Here is a description of the TT content:

.. code-block::

    {
        # Version of the processor
        "version": "06.17",
        # Name of the processor
        "processor_name": "S03OLCEFR",
        # Input products selection rules to fill the input section of payload file for this processor
        "input_products": [
            {
                # Mode in witch this input is needed, "always" is a special value
                "mode": "always",
                # The processor cannot be executed without this input. 
                # This reflects the get_mandatory_input() function of the processing unit.
                "mandatory": true,
                # The name in the input section of the processing unit
                "name": "l0",
                # These are the list of alternative requests to a STAC catalog to retrieve 
                # the actual input product.
                "alternatives": [
                    {
                        # Priority order of the input in the stack of requests 1 -> 2 -> 3 ...
                        "order": "1",
                        # The actual CQL2-JSON query
                        # Any non standard CQL function has to be registered to the engine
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
                            # Sorting rules for STAC results
                            "sortby": [
                                {
                                    # STAC property to use for sort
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
        # ADF input section to fill the ADF input section of the processing unit payload
        "input_adfs": [
            {
                # Mode in which it is requested
                "mode": "always",
                # Mandatory to run the processor ? Should reflect processor.get_mandatory_adf_list()
                "mandatory": true,
                # Name of the ADF in the payload
                "name": "ecmwf",
                # List of alternative requests to a STAC catalog to retrieve the actual input ADF
                "alternatives": [
                    {
                        # Priority order of the input in the stack of requests 1 -> 2 -> 3 ...
                        "order": "1",
                        # The actual CQL2-JSON query
                        # Any non standard CQL function has to be registered to the engine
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
                # Name of the ADF in the payload
                "name": "mpl_orbpre",
                # List of alternative requests to a STAC catalog to retrieve the actual input ADF
                "alternatives": [
                    {
                        # Priority order of the input in the stack of requests 1 -> 2 -> 3 ...
                        "order": "1",
                        # The actual CQL2-JSON query
                        # Any non standard CQL function has to be registered to the engine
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
        # Global variable list to provide to execute this TT queries, informational for the query engine
        "global_variables": [
            "start_datetime",
            "end_datetime"
        ],
        # Output products that are generated by the processing unit to use in the triggering payload
        # This is informational to be able to build the workflow triggering part.
        "output_products": [
            {
                # Name of the output to get from the processing unit
                "name": "olcefr",
                "product_type": "S03OLCEFR"
                # Mode in which it is provided
                "mode": "always",
            }
        ]
    }


Then after processing the TT, the orchestrator should generate the corresponding workflow part :


.. code-block:: yaml

    workflow:
    - name: S03OLCEFR
      # Activate or not this unit, if not active its outputs are not available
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
      # auxiliary files (ADF)
      adfs:
        ecmwf: ecmwf_131321321
        mpl_orbpre:  mpl_orbpre_54541983
      # output products identifications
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
      # ADF inputs are not opened by the triggering function, the info is just passed to the Processing Unit.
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
