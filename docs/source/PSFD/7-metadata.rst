.. _psfd_metadata:


**********************************************
7 Metadata Representation in EOPF Product
**********************************************

This section defines how to implement metadata conventions in EOPF. In
particular, three distinct metadata sections shall be implemented:
the "stac discovery", "other metadata" and "processing history". The stac
discovery contains a limited set of "global" attributes which also
serve as discovery metadata for catalogue searches. The other metadata
shall contain a custom set of fields and structured data to cover the metadata
not directly related to catalogue collections, like the sensor status information.
The processing history shall contain relevant information on the processing steps
performed to result the current product.

The “global” attributes section is implemented using an extension to the
STAC standard that suits the data model of the legacy XFDU
implementation. The additional metadata follows a format closely related
to STAC (aiming at being considered as an official extension to the
standard in the future). Both metadata sections are formatted in JSON
notation. The section further shows how the metadata for an example EO
product looks like.

7.1 General Principles and Design Justification
###################################################

Metadata storage in EOPF data shall be based on the SpatioTemporal Asset
Catalogue (STAC) standard for general geospatial information data. The
basic entities of STAC are derived from the well-known GeoJSON standard
using the “foreign member” extension mechanism, so that each STAC
element is also a valid GeoJSON element. All specifications, JSON
schema, examples, and generic code to test metadata conformity are
stored on a public Github repository
(\ https://github.com/radiantearth/stac-spec\ ), where also a public
issue-tracker is maintained.

The core standard foresees and encourages the implementation of domain
specific extensions to cover additional requirements. A custom extension
for EOPF metadata implements all structures required for the
correct and complete representation of the metadata stored in Sentinel
data products.

A major advantage of using JSON as a storage format for metadata with
respect to the XML-based XFDU format is the better human readability
while maintaining the possibility to store structured metadata. In
addition, there is no need to handle numerous namespaces, thus reducing
external dependencies. The storage format as JSON matches perfectly with
the new standard data format ZARR which also stores variable
descriptions and attributes in JSON formatted ASCII files.

The STAC core standard defines four loosely connected components that
when used together build up to a fully functional geospatial catalogue
system. These are:

* STAC Item: basic metadata definition for a geospatial data entity
* STAC Catalogue: JSON based catalogue structure definition
* STAC Collection: extension of the STAC Catalogue covering additional information
* STAC API: definition of a RESTful API for data search

For product-level metadata, the definition of a STAC Item is of primary
interest. This definition is very short and defines a small number of
mandatory elements. The use of a STAC Item as container for the
product-level metadata serves two purposes:

1. It defines a formalism to store product-level metadata that
   formerly have been stored in the XFDU manifest.
2. It defines a ready-to-use catalogue entry for the dataset in any
   STAC compliant catalogue service without further conversion.

STAC Item elements with the additional EOPF extension elements form the
“discovery metadata" top attribute that gives a general product overview and serve
as searchable metadata. These are described in section 7.1.2.

All additional meta information not directly related to discovery
purposes follows a similar structure as defined for STAC/EOPF extension,
but is not part of the STAC standard.


7.1.1 Discovery Metadata Attributes
***********************************

The set of discovery metadata fields comprises two types of entities,
the core STAC specifications for the STAC Item and the set of fields
listed in the item properties section.

7.1.1.1 STAC Item
=================

A STAC Item is derived from a GeoJSON Feature element and therefore is
always a GeoJSON feature with additional information. The additional
information comprises the entities required for catalogue-functionality.
The following table lists the core item attributes:

Table 7‑1-1-1: STAC Item elements

.. list-table:: STAC Item elements
   :widths: 20 20 40 5
   :header-rows: 1

   * - Name
     - Example
     - Comment
     - Req.
   * - type
     - Feature
     - constant
     - Mandatory
   * - stac_version
     - 1.1.0
     - STAC version
     - Mandatory
   * - stac_extensions
     - EOPF extension TBD (draft version available at https://github.com/CS-SI/eopf-stac-extension)
     - links to extensions used in the item, including eopf extension
     - Mandatory
   * - id
     - S03OLCEFR_2023…
     - EOPF product name without format extension
     - Mandatory
   * - collection
     - C002
     - (re)processing collection or baseline identification
     - Optional
   * - geometry
     - GeoJSON polygon
     - from GML representation or from lon/lat data
     - Optional
   * - bbox
     - GeoJSON bounding box
     - from GML polygon or from lon/lat data
     - Optional
   * - properties
     - ...
     - container for further data fields (see below)
     - Mandatory
   * - links
     - “links” : []
     - only reference to self
     - Mandatory
   * - assets
     - “assets” : {}
     - list of downloadable components, can be empty
     - Mandatory



The fields **type** and **stac_version** are required by the STAC standard,
these are constant value entities. Each STAC item is required to have a
unique identifier, the **id** field. It shall be unique within a catalogue
or the Earth Observation domain. EOPF requires this to be set to the
product name.

All extensions to the standard that are used in the metadata element
require to be listed in the **stac_extensions** field. An extension is added
by listing the URL of the extension schema.

**geometry** must follow the GeoJSON definition of geometry
objects (https://datatracker.ietf.org/doc/html/rfc7946#section-3.1). For
EOPF, this entity contains the bounding polygon of the satellite
acquisition (or the line for Sentinel-3 SRAL products), calculated from
the geolocation data bounding points using a suitable subsampling factor
or converted from the Manifest content “measurementFrameset” converted
from GML to GeoJSON. Here is an example:


.. code-block:: json

   "geometry": {
   "type": "Polygon",
   "coordinates": [
    [
    -65.2022,
    -13.2254
    ],
    ]
   }



The coordinate values are longitude and latitude or easting and
northing, in that order. The geometry field can be set to null if the
bounding box field is set and is sufficiently precise to describe the
data location.

The bounding box field **bbox** content must follow the
GeoJSON definition for a bounding box
(\ https://datatracker.ietf.org/doc/html/rfc7946#section-5\ ). A
bounding box consists of four values that represent the south-west
corner (lon/lat) followed by the north-east corner (lon/lat).
Here is an example:


.. code-block:: json

   "bbox": [
    -71.6733,
    -13.2254,
    -60.4992,
    19.1747
   ]



Additional properties and all structures and fields related to
extensions are listed in the **properties** collection of the STAC Item.
These are explained in the following section.

The two mandatory fields **links** and **assets** are related to
catalogue-functionality and can be left empty for EOPF purposes.

7.1.1.2 STAC Item Properties
============================

Strictly following the GeoJSON specification, all additional information
stored in the metadata record has to be added to the object properties.
This is also the location where the STAC extension points fit into the
core STAC Item.

This section only covers the STAC specification fields of the properties
object. All tags marked with ER, ES or EO are part of the EOPF extension.


Table 7‑1-1-2: STAC properties and EOPF extension

.. list-table:: STAC properties and EOPF extension
   :widths: 20 20 40 5
   :header-rows: 1

   * - Name
     - Example
     - Comment
     - Req.
   * - datetime
     - 2016-03-29T08:46:52.000000Z
     - set to the middle of the start and stop times of the acquisition
     - Mandatory
   * - start_datetime
     - 2016-03-29T08:45:22.000000Z
     - required field to be set
     - Mandatory
   * - end_datetime
     - 2016-03-29T08:48:22.399810Z
     - required field to be set
     - Mandatory
   * - created
     - 2016-03-30T14:58:46.000000Z
     - ISO 8601 date
     - Mandatory
   * - updated
     - 2016-03-30T14:58:46.000000Z
     - ISO 8601 date
     - Optional
   * - platform
     - sentinel-3b
     - required field to be set
     - Mandatory
   * - instruments
     - ["slstr","olci","synergy"]
     - required field to be set
     - Mandatory
   * - constellation
     - sentinel-3
     - STAC constellation key
     - Mandatory
   * - mission
     - copernicus
     - STAC mission key
     - Mandatory
   * - providers
     - list of data providers
     - STAC providers key
     - Optional
   * - gsd
     - 270
     - ground sample distance in m
     - Optional
   * - eopf:datatake_id
     - 208100
     - unique acquisition identifier for Sentinel-1
     - Optional
   * - eopf:datastrip_id
     - 208100
     - unique acquisition identifier for Sentinel-2
     - Optional
   * - eopf:instrument_mode
     - VIC
     - instrument mode
     - Optional
   * - eopf:origin_datetime
     - 2020-04-30T19:51:46.000000Z
     - timestamp of the availability of all CADU data on the CADIP/XBIP
     - Optional


A **datetime** field is required to be present by STAC specification. As for
satellite data, a single time stamp is not sufficient to describe the
acquisition process, so this field is required to be set to the middle
of **start_datetime** and **end_datetime**.

The metadata item should contain creation and optionnaly update
timestamps, named **created** and **updated**.

All time information fields must be formatted according to the ISO8601
specifications.

The field **gsd** provides the spatial data resolution
(ground sample distance) in meters (the best resolution in case of several
resolutions in the product).


7.1.1.3 EOPF STAC Extension
===========================

Following the standard and recommendations of the STAC specification, an
extension for the standard suitable for Sentinel data has been
developed. See https://github.com/CS-SI/eopf-stac-extension

The name of the structure consists of the extension name and the
field name, separated by a colon. This matches the STAC specifications.


7.1.1.4 Other STAC Extensions
=============================

Other existing STAC extensions are used as much as possible:

- STAC sat extension (\ https://github.com/stac-extensions/sat\ )
- STAC eo extension (\ https://github.com/stac-extensions/eo\ )
- STAC view extension (\ https://github.com/stac-extensions/view\ )
- STAC sci extension (\ https://github.com/stac-extensions/scientific\ )
- STAC processing extension (\ https://github.com/stac-extensions/processing\ )
- STAC product extension (\ https://github.com/stac-extensions/product\ )
- STAC sar extension (\ https://github.com/stac-extensions/sar\ )
- STAC altimetry extension (\ https://github.com/stac-extensions/altimetry\ )
- STAC raster extension (\ https://github.com/stac-extensions/raster\ )
- STAC projection extension (\ https://github.com/stac-extensions/projection\ )
- STAC classification extension (\ https://github.com/stac-extensions/classification\ )

The mandatory elements are:

 - processing:version
 - processing:software
 - processing:datetime
 - processing:level
 - product:type (necessary for the product name and product structure)
 - product:timeliness (necessary for the product name)
 - sat:relative_orbit (necessary for the product name)
 - sat:absolute_orbit
 - sat:orbit_state


7.1.2 Product type-specific and non-discovery metadata
******************************************************

This chapter lists metadata elements not used for product discovery, placed under the "other metadata".
Most of the elements allow detailed descriptions of e.g. sensor state,
orbit parameters, etc. All data structures in this chapter are optional
fields in the sense that not all product types have all of them. Some of
them are sensor-specific and required only for a specific sensor.

Developers are encouraged to use them as much as possible.
If missing and needed, other fields can be added.

The storage format in this section is not restricted to the STAC
standard, nevertheless a similar structure and a JSON based storage
format is used to implement a homogeneous data structure.
These metadata are grouped inside the **other_metadata** structure at the same
level as **discovery_metadata** in the EOPF product.
Both the **other_metadata** and the **discovery_metadata** are stored
as ZARR attributes in JSON format.

The other_metadata element **eopf_category** is recommanded to differentiate
EOProduct and EOContainer. Its value can be "eoproduct" or "eocontainer".
If it is not provided, the EOPF-CPM considers an EOProduct by default.

Table 7-1-2-a: Additional metadata attributes

.. list-table:: EOPF other_metadata
   :widths: 20 20 40 5
   :header-rows: 1

   * - Name
     - Example
     - Comment
     - Req.
   * - data_information
     - see description below
     - diverse data information
     - EO
   * - band_description
     - see description below
     - detailed band description
     - ES
   * - orbit_ephemeris_start
     - see description below
     - start of ephemeris
     - EO
   * - orbit_ephemeris_stop
     - see description below
     - stop of ephemeris
     - EO
   * - product_unit
     - see description below
     - diverse product information
     - ES
   * - meteo
     - see description below
     - meteo data information
     - EO
   * - absolute_pass_number
     - 1186
     - absolute pass or track number
     - ES
   * - relative_pass_number
     - 470
     - relative pass or track number
     - ES
   * - phase_identifier
     - 1
     - phase identifier to which the oldest data of the object refer
     - EO
   * - start_time_anx
     - 3176712.645
     - time in seconds between the ANX time and the start time
     - EO
   * - stop_time_anx
     - 3207271.771
     - time in seconds between the ANX time and the stop time
     - EO
   * - leap_second
     - no
     - leap second occurrence in the product
     - EO


The **phase_identifier** denotes the operational phases with different orbit
configurations (e.g. the tandem phase of Sentinel-3).

Table 7-1-2-b: data_information structure

.. list-table:: data_information structure
   :widths: 20 20 40 5
   :header-rows: 1

   * - Name
     - Example
     - Comment
     - Req.
   * - atm_correction_type
     - parallel
     - atmospheric correction type used
     - EO
   * - measurement_accuracy
     - ~2% S1-S6, ~0.1K S7-S9, ~1K F1-F2
     - measurement accuracy or uncertainty
     - EO
   * - accuracy_reference
     - PDS-SLSTR
     - reference of the accuracy or uncertainty value
     - EO
   * - earth_sun_distance
     - 149046586977
     - distance in m between the Earth and the Sun used to normalise the radiance
     - ES
   * - ocl_status
     - true
     - status of the offset compensation control loop (OCL)
     - ES
   * - along_track_time
     - 44002
     - time between two successive lines of data in microseconds
     - EO
   * - along_track_distance
     - 294
     - spatial sampling distance between two lines of data in metres
     - EO
   * - across_track_distance
     - 270
     - spatial sampling distance between two columns of data in metres
     - EO
   * - rows_per_tiepoint
     - 1
     - number of lines between along track tie points
     - EO
   * - columns_per_tiepoint
     - 64
     - number of columns between across track tie points
     - EO


**data_information** contains various statistics, sizes, and conditions of
the acquisition or data that are not required to be discovery
metadata, and information on the raster creation
parameters and the alignment and distance of the tie-point rasters wrt
the measurement raster.


Table 7-1-2-c: band_description structure

.. list-table:: band_description structure
   :widths: 20 20 40 5
   :header-rows: 1

   * - Name
     - Example
     - Comment
     - Req.
   * - unit
     - nm
     - geophysical unit of bandwidth and wavelength
     - ER
   * - central_wavelength
     - 400.0
     - spectral band central wavelength
     - ER
   * - bandwidth
     - 15.0
     - spectral bandwidth (FWHM)
     - EO
   * - wavelength_min
     - 382
     - minimum wavelength of band
     - EO
   * - wavelength_max
     - 416
     - maximum wavelength of band
     - EO
   * - spectral_response_interval
     - 2
     - spectral response function sampling interval
     - EO
   * - spectral_response_values
     - [0.67, 0.98, …, 0.43]
     - sampling values of the spectral response function
     - EO
   * - detector_temperature_min
     - 83.671100
     - minimal temperature in Kelvin
     - ER
   * - detector_temperature_max
     - 84.784200
     - maximal temperature in Kelvin
     - ER
   * - physical_gain
     - 3.841502
     - physical gain value
     - EO
   * - onboard_compression_rate
     - 8.54
     - compression rate value in Mbits/s
     - EO
   * - onboard_integration_time
     - 1.88
     - integration time value in ms
     - EO


**band_description** is a list of band characteristics. This structure is
supposed to be an entry in a dictionary with the band name as key. The
bandwidth of a spectral band can either be noted using the wavelength
minimal and maximal values or the bandwidth. The units field defines the
geophysical unit of the first entries in this structure. The
spectral_response step and values allow to store a spectral response
function with regular sampling interval. The physical unit of these values
has to match the definition of the band_description class.
It is more complete than the STAC EO extension.
It also provides attributes concerning the spectral sensor.


Table 7-1-2-d: orbit_ephemeris structure

.. list-table:: orbit_ephemeris structure
   :widths: 20 20 40 5
   :header-rows: 1

   * - Name
     - Example
     - Comment
     - Req.
   * - TAI
     - 2016-03-29T07:48:58.408875
     - reference time in International Atomic Time
     - EO
   * - UTC
     - 2016-03-29T07:48:22.408875Z
     - reference time in UTC
     - ER
   * - UT1
     - 2016-03-29T07:48:22.331217
     - reference time in Universal Time
     - EO
   * - position
     - see description below
     - orbit state vector location
     - ER
   * - velocity
     - see description below
     - orbit state vector velocity
     - ER




**orbit_ephemeris** is a structure with time in different calendar systems
and position and velocity vectors.

Table 7-1-2-e: position or velocity structure inside the orbit_ephemeris

.. list-table:: position or velocity structure
   :widths: 10 20 5
   :header-rows: 1

   * - Name
     - Example
     - Req.
   * - x
     - -6032627.940
     - ER
   * - y
     - -3900412.972
     - ER
   * - z
     - -0.001
     - ER



This small structure provides the three elements for the three spatial dimensions
in a cartesian coordinate system.

Table 7-1-2-f: product_unit structure

.. list-table:: product_unit structure
   :widths: 20 20 40 5
   :header-rows: 1

   * - Name
     - Example
     - Comment
     - Req.
   * - type
     - frame
     - type of product unit generated by the PUG
     - ER
   * - duration
     - 103
     - duration in seconds, for frame and stripe data
     - EO
   * - alongtrack_coordinate
     - 4140
     - along-track coordinate
     - EO
   * - tile_identifier
     - WEST_ASIA
     - identifier of tile or zone
     - EO



**product_unit** is a sensor specific structure that specifies parameters
of the processing frame.

Table 7-1-2-g: meteo structure

.. list-table:: meteo structure
   :widths: 20 20 40 5
   :header-rows: 1

   * - Name
     - Example
     - Comment
     - Req.
   * - source
     - ECMWF
     - source identifier for meteo data
     - ER
   * - type
     - forecast
     - quality identifier for meteo data
     - EO
   * - missing_time
     - 0
     - number of missing time step
     - EO



The **meteo** structure identifies the type of the meteorological auxiliary
data contained or used in the data product.
The **missing_time** is equal to 0 if dynamic meteo files are available nominally
and it increases like the number of missing files for interpolation.


7.1.3 Processing History
****************************

Although the **discovery_metadata** already provide the software identification
used to produce the EOPF data object, the list of ancillary and of auxiliary input data
are also necessary, therefore
the metadata of EOPF products must contain the complete **history** of the
main processing steps that have been applied to the data after acquisition.

Each processing step shall describe an atomic execution of one processor/software.
The description shall be done via an JSON object, further mentioned as processing history entry (PHE),
with the following fields:

- processor [mandatory]: Name of the software/processor
- version [mandatory]: Version of the software/processor
- facility [mandatory]: Name of the organisation and/or facility
- time [mandatory]: UTC time stamp
- inputs [mandatory]: List of input files
- outputs [mandatory]: List of output files
- adfs [optional]: List of auxiliary data files
- eopf_cpm_version [optional]: Gitlab version of EOPF-CPM
- eopf_asgard_version [optional]: Gitlab version of EOPF-ASGARD
- eopf_python_version [optional]: Python version of EOPF
- execution_parameters [optional]: Execution parameters

Execution parameters should not be confused with processing parameters. Processing parameters should be in ADF,
while execution parameters are to be provided here and in another external file mentioned in the task table and the job order.

The optional fields shall be added if necessary. For example, eopf_cpm_version shall only
be included when the processor relies on EOPF-CPM. Whenever necessary the user can add additional "case specific"
fields, e.g., EOPF-ASGARD version.However, these fields should contain only information that can not be described in the
above defined fields.

To maximise compatibility with different platforms and software the JSON object should only
have values of type string, array of strings and/or sub objects with the same restrictions.
The time value should be the string representaton of ISO UTC with schema: "%Y-%m-%dT%H:%M:%S.%fZ".
For the facility value, it is recommend specifying the organistion name followed by a dash and the facility,
e.g., "ESA-ESRIN".

Figure 7‑1-3 defines the JSON schema the **processing history entry**, further mentioned as PHE_Type.

.. code-block:: json

   {
    "type": "object",
    "processor": { "type": "string" },
    "version": { "type": "string" },
    "facility": { "type": "string" },
    "time": { "type": "string" },
    "inputs": {
       "type": "array",
       "items": {
          "type": "string"
       }
    },
    "outputs": {
       "type": "array",
       "items": {
          "type": "string"
       }
    },
    "adfs": {
       "type": "array",
       "items": {
          "type": "string"
       }
    },
    "eopf_cpm_version": { "type": "string" },
    "eopf_asgard_version": { "type": "string" },
    "eopf_python_version": { "type": "string" },
    "execution_parameters": { "type": "object" },
    "case_specific": { "type": ["object", "array", "string"] }
   }

Figure 7‑1-4 depics a PHE example.

.. code-block:: json

   {
    'type': "object"
    'processor': 'IPF-OL-2',
    'version': '06.18',
    'facility': 'ACRI-Land Reprocessing Centre 1 [LR1]',
    'time': '2024-11-22T06:26:03.862902Z',
    'inputs': ['S3A_OL_1_ERR____20230512T013319_20230512T013619_20241010T102724_0179_098_345______LR1_D_NR_003.SEN3',
    'S3IPF PDS 004.2 - i2r4 - Product Data Format Specification - OLCI Level 2 Land'],
    'outputs': ['S3A_OL_2_LRR____20230512T013319_20230512T013619_20241122T062431_0179_098_345______LR1_D_NR_002.SEN3'],
    'adfs': ['S3A_OL_2_PCP_AX_20160216T000000_20991231T235959_20210628T120000___________________MPC_O_AL_003.SEN3',
     'S3A_OL_2_PPP_AX_20160216T000000_20991231T235959_20170609T120000___________________MPC_O_AL_005.SEN3',
     'S3A_OL_2_WVP_AX_20160216T000000_20991231T235959_20170113T120000___________________MPC_O_AL_003.SEN3',
     'S3A_OL_2_ACP_AX_20160216T000000_20991231T235959_20191023T120000___________________MPC_O_AL_005.SEN3',
     'S3A_OL_2_OCP_AX_20160216T000000_20991231T235959_20191023T120000___________________MPC_O_AL_005.SEN3',
     'S3A_OL_2_VGP_AX_20160216T000000_20991231T235959_20210628T120000___________________MPC_O_AL_005.SEN3',
     'S3A_OL_2_CLP_AX_20160216T000000_20991231T235959_20170210T120000___________________MPC_O_AL_003.SEN3',
     'S3A_AX___OSF_AX_20160216T192404_99991231T235959_20220330T090651___________________EUM_O_AL_001.SEN3']}]}
   }

Each PHE shall be placed in an array of PHE specific for each processing history level (PHL). The array is to be sorted
in ascending manner by the time field of each PHE; i.e., from the oldest to the newest processing step carried.

Figure 7‑1-5 presents the json schema of the **processing history level**, further mentioned as PHL_Type.

.. code-block:: json

   {
    'type': "array",
    'items': {
       'type': "PHE_Type",
    }
   }

Figure 7‑1-6 depics a PHL example.

.. code-block:: json

   [
    {
     'processor': 'IPF-0',
     'version': '06.15',
     'facility': 'ACRI-ST-S3A Processing Service [PS1]',
     'time': '2023-05-12T03:17:48.044037Z',
     'inputs': ['S3A_OL_0_EFR__G_20230512T013300_20230512T013500_20230512T031212_0120______________SVL_O_NR_OPE.ISIP',
      'S3A_TM_0_NAT____20230512T011738_20230512T030010_20230512T031543_6151_098_345______PS1_O_AL_004.SEN3',
      'S3A_TM_0_NAT____20230512T011738_20230512T030010_20230512T031543_6151_098_345______PS1_O_AL_004.SEN3',
      'S3IPF PDS 001 - i1r8 - Product Data Format Specification - Level 0'],
     'outputs': ['S3A_OL_0_EFR____20230512T013242_20230512T013442_20230512T031740_0119_098_345______PS1_O_NR_002.SEN3'],
     'adfs': ['S3A_AX___FRO_AX_20230508T000000_20230518T000000_20230511T065234___________________EUM_O_AL_001.SEN3',
      'S3A_AX___FRO_AX_20230508T000000_20230518T000000_20230511T065234___________________EUM_O_AL_001.SEN3',
      'S3A_AX___OSF_AX_20160216T192404_99991231T235959_20220330T090651___________________EUM_O_AL_001.SEN3']
    },
    {
     'processor': 'IPF-0',
     'version': '06.15',
     'facility': 'ACRI-ST-S3A Processing Service [PS1]',
     'time': '2023-05-12T03:17:52.196146Z',
     'inputs': ['S3A_OL_0_EFR__G_20230512T013500_20230512T013700_20230512T031214_0120______________SVL_O_NR_OPE.ISIP',
      'S3A_TM_0_NAT____20230512T011738_20230512T030010_20230512T031543_6151_098_345______PS1_O_AL_004.SEN3',
      'S3A_TM_0_NAT____20230512T011738_20230512T030010_20230512T031543_6151_098_345______PS1_O_AL_004.SEN3',
      'S3IPF PDS 001 - i1r8 - Product Data Format Specification - Level 0'],
     'outputs': ['S3A_OL_0_EFR____20230512T013442_20230512T013642_20230512T031744_0119_098_345______PS1_O_NR_002.SEN3'],
     'adfs': ['S3A_AX___FRO_AX_20230508T000000_20230518T000000_20230511T065234___________________EUM_O_AL_001.SEN3',
      'S3A_AX___FRO_AX_20230508T000000_20230518T000000_20230511T065234___________________EUM_O_AL_001.SEN3',
      'S3A_AX___OSF_AX_20160216T192404_99991231T235959_20220330T090651___________________EUM_O_AL_001.SEN3']
    }
   ]


The processing history levels should be defined in the top level JSON object of processing history.
The name of each level should follow the regex schema "Level-\d.*Product". Hence, Sentinel 2 spefic level names, such as
"Level-1B Product", are valid. Moreover, the levels should be ordered in ascending manner, i.e., from the oldest
to the newest level, according to the PHE times.


Figure 7‑1-7 presents the JSON schema of the **processing history**.

.. code-block:: json

   {
    'type': "object",
    'Level-0... Product': {"type": PHL_Type},
    'Level-1... Product': {"type": PHL_Type},
    'Level-2... Product': {"type": PHL_Type},
   }

Figure 7‑1-8: presents the JSON schema for the detailed processing history

   {
    "type": "object",
    "Level-0... Product": {
       "type": "array",
       "items": {
          "type": "object",
          "processor": { "type": "string" },
          "version": { "type": "string" },
          "facility": { "type": "string" },
          "time": { "type": "string" },
          "inputs": {
             "type": "array",
               "items": {
                  "type": "string"
               }
          },
          "outputs": {
             "type": "array",
             "items": {
                "type": "string"
             }
          },
          "adfs": {
             "type": "array",
             "items": {
                "type": "string"
             }
          },
          "eopf_cpm_version": { "type": "string" },
          "eopf_asgard_version": { "type": "string" },
          "eopf_python_version": { "type": "string" },
          "execution_parameters": { "type": "object" },
          "case_specific": { "type": ["object", "array", "string"] }
       }
    },
    ...
   }


7.2 Metadata attributes of Sentinel products
################################################

**Level-0**

No discovery attribute and no processing history are really necessary
for L0 data as these data sets are not foreseen to be distributed to
users. However, the single-scalar variables (dimension “one”) are now
placed into the "other_metadata" and the basic "discovery_metadata"
are present.

**Sentinel-2**

The quantification value to convert digital counts into reflectance is
available in the variable “scale_factor” attribute.

The radiometric offset for each spectral band is available in the
variable “add_offset” attribute.

The used DEM, GRI, IERS, ECMWF and CAMS file names are available in the
processing history as Auxiliary Data Files, as well as the

· used snow climatology map file name

· used ESA CCI water bodies map file name

· used ESA CCI land cover map file name

· list of used ESA CCI snow condition map names

· list of used LibRadTran Look-Up Tables

The list of used processing parameters file names is available in the
processing history as Auxiliary Data Files.

The product must be self-explanatory, the user should not be obliged to
read a document to understand the data, that is why all possible details
are given in the attribute name.

**Sentinel-3**

OLCI and SLSTR product items contain the common STAC attributes
including some mission-specific discovery STAC extensions metadata attributes, other
metadata with band characteristics, detectors temperatures and orbit information,
and a processing history with all auxiliary and input files and steps to
generate the product.

Instead of the physical instruments, SYNERGY is considered
as synthetic instrument for this product type.
