.. _eoqc-write-checklist:

How to write new checklist and inspections
===========================================

.. spelling:word-list::


The EOQC Processor will gather json checklist and inspection files in the configuration folders.

The checklist contains the list of checklist_id to be applied and the product_type/processing_version on which to apply it.

These IDs will then be seek in the various inspection files.

The checklist :

.. code-block:: json

    {
    "identifier": "DUMMY",
    "version": "1.0.0",
    "product_type": "DUMMY_PRODUCT_TYPE",
    "processing_version": "1.1.0",
    "inspection_list": {
        "always_true" : "0.0.1"
    }
    }

The inspection file along with the checklist but with a ".*_inspections.json" filename :

.. code-block:: json

    {
    "quality_inspections": [
        {
            "identifier": "always_true",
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


Inspections can use any preinstalled EOQC checks ( see ... ) , run a custom check using the eoqc_runner inspection
or register a new EOQC within the EOQCFactory ( see ... ) :

.. code-block:: json

    {
    "quality_inspections": [
        {
            "identifier": "fake_inspection",
            "version": "0.0.1",
            "type": "formulas",
            "thematic": "GENERAL_QUALITY",
            "description": "validate that orbit number is between value",
            "precondition": {},
            "evaluator": {
                "parameters": [
                    {
                        "name": "v_min",
                        "value": 0
                    },
                    {
                        "name": "v_max",
                        "value": 9999999
                    }
                ],
                "variables": [],
                "attributes": [
                    {
                        "name": "absolute_orbit",
                        "path": "other_metadata/absolute_orbit_number"
                    }
                ],
                "formula": "v_min < absolute_orbit < v_max"
            }
        },
        {
            "identifier": "fake_inspection_bis",
            "version": "0.0.1",
            "type": "formulas",
            "thematic": "GENERAL_QUALITY",
            "description": "validate that orbit number is between value",
            "precondition": {},
            "evaluator": {
                "parameters": [
                    {
                        "name": "v_min",
                        "value": 0
                    },
                    {
                        "name": "v_max",
                        "value": 9999999
                    }
                ],
                "variables": [],
                "attributes": [
                    {
                        "name": "absolute_orbit",
                        "path": "other_metadata/absolute_orbit_number"
                    }
                ],
                "formula": "v_min < absolute_orbit < v_max"
            }
        },
        {
            "identifier": "fake_inspection_ter",
            "version": "0.0.1",
            "type": "formulas",
            "thematic": "GENERAL_QUALITY",
            "description": "validate that orbit number is between value",
            "precondition": {},
            "evaluator": {
                "parameters": [
                    {
                        "name": "v_min",
                        "value": 0
                    },
                    {
                        "name": "v_max",
                        "value": 9999999
                    }
                ],
                "variables": [],
                "attributes": [
                    {
                        "name": "absolute_orbit",
                        "path": "other_metadata/absolute_orbit_number"
                    }
                ],
                "formula": "v_min < absolute_orbit < v_max"
            }
        },
        {
            "identifier": "fake_inspection_group",
            "version": "0.0.1",
            "type": "group",
            "inspections": {
                "fake_inspection_bis" : "0.0.1",
                "fake_inspection_ter" : "0.0.1"
            }
        }
    ]
    }
