.. _eoqc-available-inspections:

What are the available inspection types out of the box
=======================================================

.. spelling:word-list::

CPM come with a series of preinstalled EOQC classes that allows to write inspections in your inspection list.
The "type" field will drive the kind of EOQC used.

All the checks types are implemented using the EOQC interface :

.. autoclass:: eopf.qualitycontrol.eo_qc.EOQC

They are dataclasses. We use the from_dict dacite functionality to instanciate them from the inspection definitions

Check are usually done on a single EOProduct attributes or EOVariable but the functionality can be extended.

Some inspections might require additional external parameters to be provided at runtime. Example from the legacy S2 OLQC
check on the processing baseline corresponding to the one in the PROBA GIPP.

preconditions
--------------

Every inspection can have a precondition to be launched for example a specific DATATAKE_TYPE.

Preconditions use the same configuration as the Formula inspection and will be evaluated to boolean :

.. code-block:: json

    {
            "id": "check_radiance",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "Check that radiance is less than K",
            "type": "formulas",
            "precondition": {
                "parameters": [
                    {"name": "ACCTYPE", "value": "INS-NOBS"},
                ],
                "variables": [],
                "attributes": [{"name": "DTYPE", "path": "stac_discovery/datatake_type"}],
                "formula": "DTYPE == ACCTYPE",
            },
            "evaluator": {
                "parameters": [
                    {"name": "K", "value": 13368936},
                ],
                "variables": [
                    {"name": "var1", "path": "measurements/oa01_radiance"},
                    {"name": "var2", "path": "measurements/oa02_radiance"},
                ],
                "attributes": [{"name": "coeff", "path": "other_metadata/radiance_coeff"}],
                "formula": "(var1._data.max() * coeff + var2._data.max() ) < K",
            },
    }

In case the precondition evaluate false then the result status will be PASSED with a SKIPPED message



inspection groups
------------------
A specific inspection format allows to create inspection groups not to always be obliged to copy/paste all the time the
same list:


.. code-block:: json

    {
            "id": "common_inspection_group",
            "version": "0.0.1",
            "type": "group",
            "inspections": ["common_inspection_1", "common_inspection_2"]
    }



General purpose inspections
--------------------------------

General purpose inspections are not tied to EOVariable or attributes and can work on a general scope


formulas inspections
~~~~~~~~~~~~~~~~~~~~~

Formulas inspections allows to apply a simple formula using specific product attributes and variables

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_impl.EOQCFormula

**Json sample :**

.. code-block:: json

    {
            "id": "check_radiance",
            "version": "0.0.1",
            "thematic": "RADIOMETRIC_QUALITY",
            "description": "Check that radiance is less than K",
            "type": "formulas",
            "precondition": {},
            "evaluator": {
                "parameters": [
                    {"name": "K", "value": 13368936},
                ],
                "variables": [
                    {"name": "var1", "path": "measurements/oa01_radiance"},
                    {"name": "var2", "path": "measurements/oa02_radiance"},
                ],
                "attributes": [{"name": "coeff", "path": "other_metadata/radiance_coeff"}],
                "formula": "(var1.data.max() * coeff + var2.data.max() ) < K",
            },
    }


Validate inspections
~~~~~~~~~~~~~~~~~~~~~

Validate inspections validate the accordance of the eoproduct with the STAC definition and with the ProductType

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_impl.EOQCValid

**Json sample :**

.. code-block:: json

    {
            "id": "validate_product",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "Validate product structure",
            "type": "validate",
            "precondition": {},
    }

EOQC Runner inspections
~~~~~~~~~~~~~~~~~~~~~~~~~

This inspection allows to run any external EOQC class

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_impl.EOQCRunner

**Json sample :**

.. code-block:: json

    {
            "id": "check_3",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "eoqc_runner check",
            "type": "eoqc_runner",
            "precondition": {},
            "module": "s2msi.qualitycontrol",
            "eoqc_class": "QCBaseline",
            "parameters": {
                "processing_baseline": "N05.11",
            },
    }


Attributes inspections
--------------------------------

Attributes inspections allows to check various criterias on attributes.
These inspections takes a list of attributes to check so that multiple attributes such as all bands can be checked in
a single inspection.

Also the path of the attribute is a posix-like path in the EOProduct attributes.


Attribute value is in a list
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the value of an attribute is in a specified list

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_attr_impl.EOQCAttrInPossibleValues

**Json sample :**

.. code-block:: json

    {
            "id": "attr_in_list",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "passed attr in list check",
            "type" : "attr_in_list",
            "precondition": {},
            "attributes": ["stac_discovery/datatake_type"],
            "possible_values": ["INS-NOBS"],
    }


Attribute matches a pattern
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the value of an attribute is matching a pattern

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_attr_impl.EOQCAttrRegexMatch

**Json sample :**

.. code-block:: json

    {
            "id": "attr_match_pattern",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "Attribute matched the pattern INS-[A-Z]{4}",
            "type" : "attr_matches",
            "precondition": {},
            "attributes": ["stac_discovery/datatake_type"],
             "pattern": "INS-[A-Z]{4}",
    }

Attribute sub elements count
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the number of sub element of the attribute is the one expected

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_attr_impl.EOQCCountAttr

**Json sample :**

.. code-block:: json

    {
            "id": "integration_time_count",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "Integration time should contains the 13 bands",
            "type": "attr_count",
            "precondition": {},
            "attributes": ["other_metadata/integration_time"],
            "expected": 13,
   }

Attribute exists
~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the attribute exists

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_attr_impl.EOQCAttrAvailable

**Json sample :**

.. code-block:: json

    {
            "id": "integration_time_exists",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "Integration time exists for all bands",
            "type": "attr_exists",
            "precondition": {},
            "attributes": ["other_metadata/integration_time/b01",
                           "other_metadata/integration_time/b02",
                           "other_metadata/integration_time/b03"]
   }


Attribute value is in range
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the attribute value is between a range.

All checks will be performed using numpy float64.

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_attr_impl.EOQCAttrInRange

**Json sample :**

.. code-block:: json

    {
            "id": "integration_time_range",
            "version": "0.0.1",
            "thematic": "RADIOMETRIC_QUALITY",
            "type": "attr_in_range",
            "description": "Integration time is between range",
            "precondition": {},
            "attributes": ["other_metadata/integration_time/b01","other_metadata/integration_time/b02"],
            "min": "0.1",
            "max": "1.5",
            "strict": "True",
    }

Variables/Groups inspections
--------------------------------

Variables and groups inspections allows to check various criterias on variables or groups.
These inspections takes a list of attributes to check so that multiple attributes such as all bands can be checked in
a single inspection.


Group sub elements count
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the number of sub element of the group is the one expected

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_var_impl.EOQCCountVar

**Json sample :**

.. code-block:: json

    {
            "id": "radiance_count",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "radiance should contains the 13 bands",
            "type": "var_count",
            "precondition": {},
            "variables": ["measurements/radiance/"],
            "expected": 13,
   }

Variable/Group exists
~~~~~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the variable/group exists in the product

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_attr_impl.EOQCVarAvailable

**Json sample :**

.. code-block:: json

    {
            "id": "radiance_exists",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "Integration time exists for all bands",
            "type": "var_exists",
            "precondition": {},
            "variables": ["measurements/radiance/oa01_radiance"],
   }


Variable values are in range
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the variable data values are within a range.

All checks will be performed using numpy float64.

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_attr_impl.EOQCVarInRange

**Json sample :**

.. code-block:: json

    {
            "id": "radiance_range",
            "version": "0.0.1",
            "thematic": "RADIOMETRIC_QUALITY",
            "type": "var_in_range",
            "description": "Integration time is between range",
            "precondition": {},
            "variables": ["measurements/radiance/oa01_radiance"],
            "min": "0.1",
            "max": "1.5",
            "strict": "True",
    }



Variable has data
~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the variable has data attached.


.. autoclass:: eopf.qualitycontrol.impl.eo_qc_attr_impl.EOQCNotZeroSizeVar

**Json sample :**

.. code-block:: json

    {
            "id": "radiance_range",
            "version": "0.0.1",
            "thematic": "RADIOMETRIC_QUALITY",
            "type": "var_notzerosize",
            "description": "Radiance has data",
            "precondition": {},
            "variables": ["measurements/radiance/oa01_radiance"],
    }
