.. _eoqc-usage:

EOQC objectives
===============

Quality indicators should be ascribed to data and to delivered products,
at each stage of the data processing chain.

A Quality Control should provide sufficient information to allow all users
to readily evaluate a product’s suitability for their particular application,
i.e. its “fitness for purpose”. To ensure that this process is harmonised and consistent,
the QC needs to be based on a documented and quantifiable assessment of evidence
demonstrating the level of traceability to internationally agreed (where possible SI) reference standards.
The documented evidence should include a description of the processes used,
together with an uncertainty budget (or other appropriate quality performance measure) where applicable.

The processing modularity is an important aspect of the new EOPF Processors.
This modularity includes on-demand processing possibility (on a period of time or on a region of interest).
It also includes the possibility to process only a small part of the processing chain
with chosen auxiliary data files, e.g. Level-1 module with different precise orbit ephemeris
or Level-2 module on Artic Sea Ice with different meteo data.

Therefore, the automatic EOPF Quality Control is provided in two parts.
The generic part is the QC which is common for all missions and product types.
It is provided with the Core Python Modules (CPM).
The specific parts are specialized for each product type of each mission.
The developers of the EOPF Processors provide the specifications of the specific QC
for each nominal EOProduct type (generated with a reference workflow) and
the json configuration with the list of checking functions and their parameters and thresholds
(this is inspired from the OLQC files of Sentinel-2 operational processing chains).
Then, using these specifications, the CPM developers or maintainers add these specific QC tasks
in the EOQC processor, in addition to the generic QC part. So the EOQC module is part of the CPM.

EOQC design
===========

**eopf.qualitycontrol** provides a generic EOPF QC processor (EOQC) that allows applying
series of quality control checks on the processor’s output products.
The objective of the eopf.qualitycontrol module is to perform systematic quality control inspection
of the EOProducts received as input, providing an EOPF QC report as output.

The eopf.qualitycontrol component is designed to be used in the following modes:

- As a standalone post-processor that can be executed by the master workflow as an independent processor.
- As a python module that can be imported and used by other processors or inside the triggering module
just before the final output product generation.

It performs a series of automated checks which result in passed/failed criteria.
The checks results are gathered in a QC report, which is the main output of the eopf.qualitycontrol module.
The QC report is a part of the EOProduct by default for the zarr format.
However, this feature is configurable and it may also be provided as a standalone json report.
The eopf.qualitycontrol module comes with common quality checks for all product types.

This EOQC processor is adapted to nominal Sentinel EOProduct types in priority.
For on-demand EOProduct generated with a non-nominal workflow,
a specific json configuration or inspection file can be created by the user for QC purpose.

The command is “eopf qualitycontrol check product_path”

        "Args:"
        " product_path = Path and file name of the zarr eoproduct"
        " [--output-product] = Product to write the results to, if not provided nothing is written"
        " [--output-report] = Report to write the results to, if not provided nothing is written"
        " [--config-folder] = Configuration folder path, if not provided default folder is used"
        " [--add-config-folder] = Additional configuration folder path to use"
        " [--checklist-file] = Checklist file name with path, if not provided default file is used"

The thresholds and formulas are provided in the inspection file (*_inspections.json)
in the configuration folder. By default, there is a search to find matching check list and
inspection parameters with the product type.

The harmonized EOProduct data structure and format are cloud optimized and improves the user experience
and reduces the entry barrier to the Copernicus data usage. With the EOProduct Python module,
the end user is able to easily load a selected part of a desired Sentinel product.

The harmonized EOProduct data structure is made of 3 groups: measurements, conditions and quality.
The QC report can be an annexed json report or the QC results can be added in the quality group or both.
This option is chosen in the triggering configuration.

With the option of the annexed QC report, the report filename can be specified
or the default name “QC_report_{eoproduct_name}.json” is used by default.

The QC is performed optionally at the end of the workflow once the output product is ready.

In the nominal production, the QC is mandatory for any released EOProduct.

QC_config json file is versioned, and QC_report indicates the QC_config file name and version.

The EOQC does not control the coherence of a specific processing unit results.
This is managed by the data processor itself to decide to exit in error
in case important problem or bad value occurs.

EOQC Processor takes a single EOProduct and generates a single quality report as per the legacy.
EOQC does not take container of several EOProducts in input, this should be managed at higher level if needed.

EOQC Processor takes

•	formulas using threshold parameters and variables or attributes
•	valid ranges using threshold parameters for variables or attributes
•	custom EOQC code to perform higher-level computations

Check code is separated from QC configuration so the configuration can be used by another code
or the code can be used by another configuration.

Checks can have sub checks; thus a hierarchy of checks is possible.

Most common checks use the same code using thresholds and formulas.

It is possible to dynamically load a complex check which is an external processing module.

As in legacy, checks can be separated in thematic domain.

The EOQC report includes at least:

•	file name of the inspected product
•	file type of the inspected product
•	acquisition station
•	processing facility
•	processing date and time of the product
•	start&stop sensing times
•	orbit numbers (absolute and relative)
•	value of the overall quality flag
•	date and time of the inspection
•	software gitlab version of the CPM EOQC
•	names and versions of the checking codes
•	names and versions of the checking configurations
•	result of each check (“pass” or “fail”)

Common Generic Checks
=====================

The primary set of Quality Checks shall include at least:

•	checks on the product data size and product metadata size against expected sizes
•	completeness checks by verifying all expected files are present and their size is close to the expected size
•	consistency checks, values within thresholds, cross-checked repeated fields have consistent values
•	extraction of the Quality Information on metadata or datasets filled by the processors during the processing chain.

The common QC associated to any Sentinels nominal product are listed in the following table:

.. list-table:: List of Common Quality Checks
   :widths: 27 36 33
   :header-rows: 1

   * - Name
     - Description
     - Parameters
   * - STAC_metadata_content (*)
     - mandatory STAC metadata are filled
     - list of mandatory STAC metadata
   * - product_data_size
     - min < uncompressed size < max
     - min = 1 Mbytes; max = 10 Gbytes
   * - product_metadata_size
     - min < uncompressed size < max
     - min = 1 kbytes; max = 1 Mbyte
   * - zarr_completeness (discarded as impossible on EOProduct)
     - all zarr components are present and their size is OK
     - zarr.json between 1kbyte and 1Mbyte
   * - Sensing_Time
     - start time < stop time
     - values from STAC metadata items properties:start_datetime and properties:end_datetime
   * - Degraded_Input_Data
     - input data are partially missing or degraded
     - flag from L0 metadata propagated into L1 and L2 other_metadata
   * - Datation_Sync
     - Instrument time and Platform time are synchronized
     - flag from L0 metadata propagated into L1 and L2 other_metadata
   * - Time_Correlation
     - R from L0 metadata > threshold
     - threshold = X
   * - ISO_Time
     - time format is compliant with ISO8601 UTC with Z at the end
     - In metadata only
   * - Leap_second
     - time format enables leap second at 23:59:60
     - In metadata only
   * - Absolute_Orbit
     - min < absolute orbit number from STAC sat:absolute_orbit < max
     - min = 0; max = 999999
   * - Relative_Orbit
     - min < relative orbit number from STAC sat:relative_orbit < max
     - min = 0; max = 999
   * - Zarr_Format (discarded as impossible on EOProduct)
     - zarr format check
     - zarr extension, zarr.json
   * - Product_Structure (*)
     - mandatory group is
     - measurements
   * - Common_ADF_List
     - common ADF list is complete in the processing history
     - list of common ADF types
   * - Mandatory_Variable_Attributes (*)
     - mandatory variable attributes are present
     - list of mandatory variable attributes
   * - Variable_Attributes (*)
     - variable attributes are compliant ones
     - list of possible attributes
   * - Unique_coordinate_name
     - same coordinate name for different variables is OK
     - in agreement with xarray
   * - Unique_dimension_name
     - same dimension name for different dimensions is OK
     - in agreement with xarray
   * - STAC_geometry_polygon
     - polygon is closed (same starting and closing point)
     - values_n = values_0
   * - processing_history_structure
     - structure of the processing history is EOPF-compliant
     - on-line EOPF PFSD specifications
   * - STAC_check
     - STAC metadata are compliant with official STAC schemas
     - discovery metadata

The list of mandatory variable attributes is : long_name, short_name

The list of compliant variable attributes is :
units, standard_name, flag_masks, flag_values, flag_meanings,
scale_factor, add_offset, valid_min, valid_max, fill_value, coordinates, dimensions, dtype

The list of mandatory STAC discovery attributes is :
datetime, start_datetime, end_datetime, platform, instrument, constellation,
id, type (=Feature always), stac_version, product:type, sat:absolute_orbit,
processing:software, processing:version, product:timeliness_category

The checks marked with (*) in the previous table are all in one :
https://cpm.pages.eopf.copernicus.eu/eopf-cpm/main/qualitycontrol/eoqc-available-inspections-types.html#validate-inspections

The overall quality flag is OK if all checks are passed; and KO in case of one or more failed.


What is the EOQC Processor and how to use it ?
===========================================

.. spelling:word-list::


The EOQC Processor is in charge of applying checks on product in order to provide a quality report.
Defaults check list for the official EOPF Product Types are provided in <EOPF_ROOT_INSTALL>/qualitycontrol/config
but the default quality control folder can be changed using EOConfiguration().qualitycontrol__folder configuration
parameter. For container including several products, the EOQC iterates over subproduct and subcontainer and adds
the quality attributes on sub-products (containers do not have the quality group) and
generates a report for each element including the top-level one.

The processor automatically detects the first checklist compatible with the product_type/container_type in the list
of available checklists in the configuration folders.

If no checklist is available, an EOQCConfigMissing exception is raised.

The main entry point for the EOQC Processor is :py:class:`~eopf.qualitycontrol.eo_qc_processor.EOQCProcessor`

.. autoclass:: eopf.qualitycontrol.eo_qc_processor.EOQCProcessor


Additional checklists and inspection files (files with "*_inspections.json" nams) can be registered at the EOQCProcessor
creation using the config_folders parameters.


Usage
-------


.. jupyter-execute::

    from eopf.qualitycontrol.eo_qc_processor import EOQCProcessor
    import os.path as osp
    import os
    import pprint
    from eopf.product.conveniences import init_datatree
    DIR_TO_WRITE_YOUR_REPORT  = osp.abspath(os.path.join(os.getcwd(), 'docs', 'build'))
    eoqc_proc: EOQCProcessor = EOQCProcessor(report_folder=DIR_TO_WRITE_YOUR_REPORT)

    product = init_datatree("test")
    product.cpm.product_type = "DUMMY_PRODUCT_TYPE"
    product.cpm.processing_version = "1.0.0"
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


The checklist contains the list of checklist_id to be applied. These IDs are then seek in the various inspection files.

The checklist :

.. code-block:: json

    {
    "identifier": "DUMMY",
    "version": "1.0.0",
    "product_type": "DUMMY_PRODUCT_TYPE",
    "product_version": "1.0.0",
    "inspection_list": {
        "always_true" : "0.0.1"
    }
    }

The inspection definition :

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


.. jupyter-execute::

    import json
    from pathlib import Path

    my_checklist_file = osp.abspath(os.path.join(os.getcwd(), 'docs', 'build', 'checklists','my_checklist.json'))
    Path(os.path.join(os.getcwd(), 'docs', 'build', 'checklists')).mkdir(exist_ok=True)
    with open(my_checklist_file,"w") as f:
        json.dump({"identifier": "MY_CHECKLIST","version": "1.4.0", "product_type": "MY_PRODUCT_TYPE","product_version": "1.1.0",
                "inspection_list": {"check_datatake_type":"0.0.1","always_true":"0.0.1"}},f)

    my_inspection_file = osp.abspath(os.path.join(os.getcwd(), 'docs', 'build', 'checklists','my_inspections.json'))
    with open(my_inspection_file,"w") as f:
        json.dump({"quality_inspections": [
            {
               "identifier": "check_datatake_type",
                "version": "0.0.1",
                "type": "attr_in_list",
                "thematic": "GENERAL_QUALITY",
                "description": "Chek if datatake_type is in list",
                "precondition": {},
                "attributes": ["stac_discovery/datatake_type"],
                "possible_values": ["INS-NOBS","INS-DASC"],
            },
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
        ]},f)

    eoqc_proc: EOQCProcessor = EOQCProcessor(config_folders=[osp.abspath(os.path.join(os.getcwd(), 'docs', 'build','checklists'))],
                report_folder=DIR_TO_WRITE_YOUR_REPORT)

    product = init_datatree("test")
    product.cpm.product_type = "MY_PRODUCT_TYPE"
    product.cpm.processing_version = "1.1.0"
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
