.. _eoqc-available-inspections:

What are the available inspection types
=======================================

.. spelling:word-list::

CPM come with a series of preinstalled EOQC classes that allow to write inspections in the inspection list.
The "type" field drives the kind of EOQC used.

All the checks types are implemented using the EOQC interface :

.. autoclass:: eopf.qualitycontrol.eo_qc.EOQC

They are dataclasses. CPM use the from_dict dacite functionality to instance them from the inspection definitions.

Checks are usually done on a single EOProduct attribute or EOVariable but the functionality can be extended.

Some inspections might require additional external parameters to be provided at execution time. For example, the legacy Sentinel-2 OLQC
check on the processing baseline corresponds to the one in the Sentinel-2 PROBA GIPP.

preconditions
--------------

Every inspection can have a precondition to be launched, for example a specific instrument mode.

Preconditions use the same configuration as the Formula inspection and is evaluated to boolean :

.. code-block:: json

    {
            "identifier": "check_radiance",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "Check that radiance is less than K",
            "type": "formulas",
            "precondition": {
                "parameters": [
                    {"name": "ACQTYPE", "value": "INS-NOBS"}
                ],
                "variables": [],
                "attributes": [{"name": "DTYPE", "path": "stac_discovery/instrument_mode"}],
                "formula": "DTYPE == ACQTYPE"
            },
            "evaluator": {
                "parameters": [
                    {"name": "K", "value": 13368936}
                ],
                "variables": [
                    {"name": "var1", "path": "measurements/oa01_radiance"},
                    {"name": "var2", "path": "measurements/oa02_radiance"}
                ],
                "attributes": [{"name": "coeff", "path": "other_metadata/radiance_coeff"}],
                "formula": "(var1._data.max() * coeff + var2._data.max() ) < K"
            }
    }

In case the precondition evaluates false, then the result status will be PASSED with a SKIPPED message.



inspection groups
------------------
A specific inspection format allows to create inspection groups not to always be obliged to copy/paste all the time the
same list:


.. code-block:: json

    {
            "identifier": "common_inspection_group",
            "version": "0.0.1",
            "type": "group",
            "inspections": {
                "common_inspection_1" : "1.0.0",
                "common_inspection_2" : "1.1.0"
            }
    }



general purpose inspections
----------------------------

General purpose inspections are not tied to EOVariable or attribute and can work on a general scope.


formulas inspections
~~~~~~~~~~~~~~~~~~~~~

Formulas inspections allows to apply a simple formula using specific product attributes and variables

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_impl.EOQCFormula

**Json sample :**

.. code-block:: json

    {
            "identifier": "check_radiance",
            "version": "0.0.1",
            "thematic": "RADIOMETRIC_QUALITY",
            "description": "Check that radiance is less than K",
            "type": "formulas",
            "precondition": {},
            "evaluator": {
                "parameters": [
                    {"name": "K", "value": 13368936}
                ],
                "variables": [
                    {"name": "var1", "path": "measurements/oa01_radiance"},
                    {"name": "var2", "path": "measurements/oa02_radiance"}
                ],
                "attributes": [{"name": "coeff", "path": "other_metadata/radiance_coeff"}],
                "formula": "(var1.data.max() * coeff + var2.data.max() ) < K"
            }
    }


Validate inspections
~~~~~~~~~~~~~~~~~~~~~

Validate inspections validate the accordance of the eoproduct with the EOProduct requirements, the STAC definition and the product type.

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_impl.EOQCValid

**json sample :**

.. code-block:: json

    {
            "identifier": "validate_product",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "Validate product structure",
            "type": "validate",
            "precondition": {}
    }

Processing History inspection
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Processing history inspection validate that the processing history part is present and valid against the PDFS.
See :ref:`pdfs_processing_history`


.. autoclass:: eopf.qualitycontrol.impl.eo_qc_impl.EOQCProductProcessingHistory

**json sample :**

.. code-block:: json

    {
            "identifier": "validate_product_history",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "Validate product processing history section",
            "type": "product_processing_history",
            "precondition": {}
    }


Dimension coherence inspection
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Validate that the dimensions are coherent between variable.
This mean that if a variable has a 'time' dimension all the variables with the 'time' dimensions should have the same
length en values.

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_impl.EOQCCoherentDimensions

**json sample :**

.. code-block:: json

    {
            "identifier": "dimensions_check",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "Validate product dimensions coherency",
            "type": "dimensions",
            "precondition": {}
    }

EOQC runner inspections
~~~~~~~~~~~~~~~~~~~~~~~~~

This inspection allows to execute any external EOQC class

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_impl.EOQCRunner

**json sample :**

.. code-block:: json

    {
            "identifier": "check_3",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "eoqc runner check",
            "type": "eoqc_runner",
            "precondition": {},
            "module": "s2msi.qualitycontrol",
            "eoqc_class": "QCBaseline",
            "parameters": {
                "processing_baseline": "N05.11"
            }
    }


attributes inspections
----------------------------

Attributes inspections allows to check various criteria on attributes.
These inspections take a list of attributes to be checked, so that multiple attributes such as all bands can be checked in
a single inspection.

Also the path of the attribute is a posix-like path in the EOProduct attributes.


Attribute value is in a list
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the value of an attribute is in a specified list

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_attr_impl.EOQCAttrInPossibleValues

**json sample :**

.. code-block:: json

    {
            "identifier": "attr_in_list",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "passed attr in list",
            "type" : "attr_in_list",
            "precondition": {},
            "attributes": ["stac_discovery/instrument_mode"],
            "possible_values": ["INS-NOBS"]
    }


Attribute matches a pattern
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the value of an attribute matches a pattern

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_attr_impl.EOQCAttrRegexMatch

**json sample :**

.. code-block:: json

    {
            "identifier": "attr_match_pattern",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "Attribute matched the pattern INS-[A-Z]{4}",
            "type" : "attr_matches",
            "precondition": {},
            "attributes": ["stac_discovery/instrument_mode"],
             "pattern": "INS-[A-Z]{4}"
    }

Attribute sub elements count
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the number of sub-elements in the attribute is the one expected

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_attr_impl.EOQCCountAttr

**json sample :**

.. code-block:: json

    {
            "identifier": "integration_time_count",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "Integration time should contain the 13 bands",
            "type": "attr_count",
            "precondition": {},
            "attributes": ["other_metadata/integration_time"],
            "expected": 13
   }

Attribute exists
~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the attribute exists

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_attr_impl.EOQCAttrAvailable

**json sample :**

.. code-block:: json

    {
            "identifier": "integration_time_exists",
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

This inspection allows to verify that the attribute value is in a specified range.

All checks are performed using numpy float64.

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_attr_impl.EOQCAttrInRange

**json sample :**

.. code-block:: json

    {
            "identifier": "integration_time_range",
            "version": "0.0.1",
            "thematic": "RADIOMETRIC_QUALITY",
            "type": "attr_in_range",
            "description": "Integration time is inside range",
            "precondition": {},
            "attributes": ["other_metadata/integration_time/b01","other_metadata/integration_time/b02"],
            "min": "0.1",
            "max": "1.5",
            "strict": "True"
    }

Variables/Groups inspections
--------------------------------

Variables and groups inspections allows to check various criteria on variables or groups.


Group elements count
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the number of elements in the group is the one expected.

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_var_impl.EOQCCountVar

**json sample :**

.. code-block:: json

    {
            "identifier": "radiance_count",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "radiance should contains the 13 bands",
            "type": "var_count",
            "precondition": {},
            "variables": ["measurements/radiance/"],
            "expected": 13
   }

Group/Variable exists
~~~~~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the group/variable exists in the product.

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_var_impl.EOQCPathAvailable

**json sample :**

.. code-block:: json

    {
            "identifier": "radiance_exists",
            "version": "0.0.1",
            "thematic": "GENERAL_QUALITY",
            "description": "Band 01 exists",
            "type": "path_exists",
            "precondition": {},
            "variables": ["measurements/radiance/oa01_radiance"]
   }


Variable values are in range
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the variable data values are within a specified range.

All checks are performed using numpy float64.

.. autoclass:: eopf.qualitycontrol.impl.eo_qc_var_impl.EOQCVarInRange

**json sample :**

.. code-block:: json

    {
            "identifier": "radiance_range",
            "version": "0.0.1",
            "thematic": "RADIOMETRIC_QUALITY",
            "type": "var_in_range",
            "description": "Radiance is inside range",
            "precondition": {},
            "variables": ["measurements/radiance/oa01_radiance"],
            "min": "0.1",
            "max": "1.5",
            "strict": "True"
    }



Variable has data
~~~~~~~~~~~~~~~~~~

This inspection allows to verify that the variable has data attached.


.. autoclass:: eopf.qualitycontrol.impl.eo_qc_var_impl.EOQCNotZeroSizeVar

**json sample :**

.. code-block:: json

    {
            "identifier": "radiance_filled",
            "version": "0.0.1",
            "thematic": "RADIOMETRIC_QUALITY",
            "type": "var_notzerosize",
            "description": "Radiance has data",
            "precondition": {},
            "variables": ["measurements/radiance/oa01_radiance"]
    }
