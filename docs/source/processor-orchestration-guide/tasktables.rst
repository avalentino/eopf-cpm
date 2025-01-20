.. _tasktables:

#########################
TaskTables
#########################


Master processors provides Tasktables associated with their running mode available.
These tasktables will provide the list of requested inputs and Adfs to run a processor in the selected mode.
Selection rules are expressed in cql2-json as in STAC catalog requests.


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

Example:

    .. code-block:: json

        {
            "version": "06.17",
            "processor_name": "S03OLCEFR",
            "input_products": [
                {
                    "mode": "always",
                    "mandatory": true,
                    "name": "l0",
                    "alternatives": [
                        {
                            "order": "1",
                            "stac_query": {
                                "filter-lang": "cql2-json",
                                "filter": {
                                    "op": "and",
                                    "args": [
                                        {
                                            "op": "=",
                                            "args": [
                                                {
                                                    "property": "product_type"
                                                },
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
                                "sortby": [
                                    {
                                        "field": "start_datetime",
                                        "direction": "desc"
                                    }
                                ],
                                "limit": 3
                            },
                            "local_variables": {
                                "product_type": "S3OLCL0_",
                                "dTa": -1000,
                                "dTb": 10800
                            },
                            "validation_rules": {
                                "minimum_products": 1,
                                "duplication": false
                            }
                        }
                    ]
                }
            ],
            "input_adfs": [
                {
                    "mode": "always",
                    "mandatory": true,
                    "name": "ecmwf",
                    "alternatives": [
                        {
                            "order": "1",
                            "stac_query": {
                                "filter-lang": "cql2-json",
                                "filter": {
                                    "op": "and",
                                    "args": [
                                        {
                                            "op": "=",
                                            "args": [
                                                {
                                                    "property": "product_type"
                                                },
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
                                                        "{global_variables.start_datetime}",
                                                        "{global_variables.end_datetime}"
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
                }
            ],
            "global_variables": [
                "start_datetime",
                "end_datetime"
            ],
            "output_products": [
                {
                    "name": "olcefr",
                    "product_type": "S03OLCEFR"
                }
            ]
        }
