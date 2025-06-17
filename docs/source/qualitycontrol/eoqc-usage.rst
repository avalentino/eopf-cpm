.. _eoqc-usage:

What is EOQC Processor and how to use it ?
===========================================

.. spelling:word-list::


The EOQC Processor is in charge of applying checklist on product in order to provide a quality report.
Defaults checklist for the official EOPF Product Types are provided in <EOPF_ROOT_INSTALL>/qualitycontrol/config
but the default qualitycontrol folder can be changed using  EOConfiguration().qualitycontrol__folder configuration
parameter. For EOContainer the EOQC will iterate over subproduct and subcontainer and will add the quality attributes
on sub-products (container don't have the quality group) and generates reports for each element including the top-level
one.

The processor will automatically detect the first checklist compatible with the product_type/container_type in the list
of available checklist in the configuration folders.

If no checklist is available an EOQCConfigMissing exception will be raised.

The main entry point for the EOQC Processor is :py:class:`~eopf.qualitycontrol.eo_qc_processor.EOQCProcessor`

.. autoclass:: eopf.qualitycontrol.eo_qc_processor.EOQCProcessor


Additional checklist and inspection files (files with "*_inspections.json" naming) can be registered at the EOQCProcessor
creation using the config_folders parameters.


Usage
-------


.. jupyter-execute::

    from eopf.qualitycontrol.eo_qc_processor import EOQCProcessor
    import os.path as osp
    import os
    import pprint
    from eopf.product.conveniences import init_product
    DIR_TO_WRITE_YOUR_REPORT  = osp.abspath(os.path.join(os.getcwd(), 'docs', 'build'))
    eoqc_proc: EOQCProcessor = EOQCProcessor(report_path=DIR_TO_WRITE_YOUR_REPORT)

    product = init_product("test")
    product.product_type = "DUMMY_PRODUCT_TYPE"
    product.attrs["stac_discovery"]["properties"].update(
        {
            "start_datetime": "2022-06-14T13:00:43.45Z",
            "end_datetime": "2022-06-14T13:12:40.45Z",
            "sat:relative_orbit": 238,
            "sat:absolute_orbit": 32936,
        },
    )
    eoqc_proc.check(product)

    pprint.pprint(product["quality"].attrs)



Using a custom checklist with custom inspections
------------------------------------------------


The checklist contains the list of checklist_id to be applied. These IDs will then be seek in the various inspection files.

The checklist :

.. code-block:: json

    {
    "id": "DUMMY",
    "version": "01.00.00",
    "product_type": "DUMMY_PRODUCT_TYPE",
    "inspection_list": [
        "always_true"
    ]
    }

The inspection definition :

.. code-block:: json

    {
    "quality_inspections": [
        {
            "id": "always_true",
            "version": "0.0.1",
            "type": "formulas",
            "thematic": "GENERAL_QUALITY",
            "description": "Fake inspection always returning True",
            "precondition": {},
            "evaluator" : {
                "parameters": [],
                "variables": [],
                "attributes": [],
                "formula": "True"
            }
        }
    ]
    }

When using a custom checklist there is no validation of the matching of the product_type of the checklist and
the product itself.

.. jupyter-execute::

    import json
    my_checklist_file = osp.abspath(os.path.join(os.getcwd(), 'docs', 'build','my_checklist.json'))
    with open(my_checklist_file,"w") as f:
        json.dump({"id": "MY_CHECKLIST","version": "01.04.00", "product_type": "MY_PRODUCT_TYPE",
                "inspection_list": ["check_datatake_type","always_true"]},f)

    my_inspection_file = osp.abspath(os.path.join(os.getcwd(), 'docs', 'build','my_inspections.json'))
    with open(my_inspection_file,"w") as f:
        json.dump({"quality_inspections": [
            {
               "id": "check_datatake_type",
                "version": "0.0.1",
                "type": "attr_in_list",
                "thematic": "GENERAL_QUALITY",
                "description": "Chek if datatake_type is in list",
                "precondition": {},
                "attributes": ["stac_discovery/datatake_type"],
                "possible_values": ["INS-NOBS","INS-DASC"],
            },
            {
            "id": "always_true",
            "version": "0.0.1",
            "type": "formulas",
            "thematic": "GENERAL_QUALITY",
            "description": "Fake inspection always returning True",
            "precondition": {},
            "evaluator" : {
                "parameters": [],
                "variables": [],
                "attributes": [],
                "formula": "True"
            }
        }
        ]},f)

    eoqc_proc: EOQCProcessor = EOQCProcessor(config_folders=[osp.abspath(os.path.join(os.getcwd(), 'docs', 'build'))],
                report_path=DIR_TO_WRITE_YOUR_REPORT)

    product = init_product("test")
    product.product_type = "MY_PRODUCT_TYPE"
    product.attrs["stac_discovery"]["datatake_type"] = "INS-NOBS"
    product.attrs["stac_discovery"]["properties"].update(
        {
            "start_datetime": "2022-06-14T13:00:43.45Z",
            "end_datetime": "2022-06-14T13:12:40.45Z",
            "sat:relative_orbit": 238,
            "sat:absolute_orbit": 32936,
        },
    )
    eoqc_proc.check(product)

    pprint.pprint(product["quality"].attrs)
