.. _psfd:


**********************************************
7      Metadata Representation in EOPF Product
**********************************************

This section defines how to implement metadata conventions in EOPF. In
particular, two distinct metadata sections shall be implemented: The
STAC convention with a limited set of "global" attributes which also
serve as discovery metadata for catalogue searches, and a custom set of
fields and structured data to cover the metadata not directly related to
catalogue collections, like the processing history or the sensor state.

The “global” attributes section is implemented using an extension to the
STAC standard that suits the data model of the legacy XFDU
implementation. The additional metadata follows a format closely related
to STAC (aiming at being considered as official extension to the
standard in the future). Both metadata sections are formatted in JSON
notation. The section further shows how the metadata for an example EO
product looks like.

7.1     General Principles and Design Justification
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
system. These are

·       STAC Item: basic metadata definition for a geospatial data
entity

·       STAC Catalogue: JSON based catalogue structure definition

·       STAC Collection: extension of the STAC Catalogue covering
additional information

·       STAC API: definition of a RESTful API for data search

For product-level metadata, the definition of a STAC Item is of primary
interest. This definition is very short and defines a small number of
mandatory elements. The use of a STAC Item as container for the
product-level metadata serves two purposes

1.     It defines a formalism to store product-level metadata that
formerly have been stored in the XFDU manifest.

2.     It defines a ready-to-use catalogue entry for the dataset in any
STAC compliant catalogue service without further conversion.

STAC Item elements with the additional EOPF extension elements form the
“discovery metadata" that give a general product overview and serve
as searchable metadata. These are described in section 7.1.2.

All additional meta information not directly related to discovery
purposes follows a similar structure as defined for STAC/EOPF extension
but is not part of the STAC standard.

 

7.1.1     Attribute Provenance
******************************

The following tables incorporate a case distinction scheme that shall
facilitate understanding the functionality and the restrictions implied
on the metadata elements defined for the Sentinel data. Several
functional groups are defined:

·       SR - elements required by the STAC standard

·       SC - elements optional in STAC but mandatory in EOPF

·       SO - elements optional in STAC

·       EO - elements defined in the EOPF extension as optional but of
common use

·       ER - elements defined in the EOPF extension which are
mandatory

·       ES - elements defined in the EOPF extension which are
sensor-specific (they are then mandatory for the specific sensor)


7.1.2     Discovery Metadata Attributes
***************************************

The set of discovery metadata fields comprises two types of entities,
the core STAC specifications for the STAC Item and the set of fields
listed in the item properties section.

7.1.2.1       STAC Item
=======================

A STAC Item is derived from a GeoJSON Feature element and therefore is
always a GeoJSON feature with additional information. The additional
information comprises the entities required for catalogue-functionality.
The following table lists the core item attributes:

 
Table 7‑1-2-1: STAC Item elements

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
     - SR
   * - stac_version
     - 1.1.0
     - STAC version
     - SR
   * - stac_extensions
     - https://stac-extensions.github.io/eopf/v1.0.0/schema.json
     - links to extensions used in the item, including eopf extension
     - SC
   * - id
     - S03OLCEFR_2023…
     - EOPF product name without format extension
     - SR
   * - collection
     - C002
     - (re)processing collection or baseline identification
     - SR
   * - geometry
     - GeoJSON polygon
     - from GML representation or from lon/lat data
     - SR
   * - bbox
     - GeoJSON bounding box
     - from GML polygon or from lon/lat data
     - SR
   * - properties
     - ...
     - container for further data fields (see below)
     - SR
   * - links
     - “links” : []
     - only reference to self
     - SR
   * - assets
     - “assets” : {}
     - list of downloadable components, can be empty
     - SR


 

The fields **type** and **stac_version** are required by the STAC standard,
these are constant value entities. Each STAC item is required to have a
unique identifier, the **id** field. It shall be unique within a catalogue
or the Earth Observation domain. EOPF requires this to be set to the
product name.

All extensions to the standard that are used in the metadata element
require to be listed in the **stac_extensions** field. An extension is added
by listing the URL of the extension schema.

The **geometry** field can be set to null if **bbox** is sufficient
to describe product location. The **bbox** field is provided only if
**geometry** is null.

**geometry** must follow the GeoJSON definition of geometry
objects (https://datatracker.ietf.org/doc/html/rfc7946#section-3.1). For
EOPF, this entity shall contain the bounding polygon of the satellite
acquisition (or the line for Sentinel-3 SRAL products), calculated from
the geolocation data bounding points using a suitable subsampling factor
or converted from the Manifest content “measurementFrameset” converted
from GML to GeoJSON. Here is an example:


.. container::

   "geometry": {
     "type":" Polygon",
     "coordinates": [
         [
           -65.2022,
           -13.2254
         ],
         …
     ]
   }

 

The coordinate values are longitude and latitude or easting and
northing, in that order. The geometry field can be set to null if the
bounding box field is set and is sufficiently precise to describe the
data location.

The bounding box field **bbox** is an optional element that is only required
if the geometry field is set to null. Its content must follow the
GeoJSON definition for a bounding box
(\ https://datatracker.ietf.org/doc/html/rfc7946#section-5\ ). A
bounding box consists of four values that represent the south-west
corner (lon/lat) followed by the north-east corner (lon/lat).
Here is an example:
 

.. container::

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

7.1.2.2       STAC Item Properties
==================================

Strictly following the GeoJSON specification, all additional information
stored in the metadata record has to be added to the object properties.
This is also the location where the STAC extension points fit into the
core STAC Item.

This section only covers the STAC specification fields of the properties
object. All tags marked with ER, ES or EO are part of the EOPF extension.

 
Table 7‑1-2-2: STAC properties and EOPF extension

.. list-table:: STAC properties and EOPF extension
   :widths: 20 20 40 5
   :header-rows: 1

   * - Name
     - Example
     - Comment
     - Req.
   * - datetime
     - null
     - set to null, indicating that start and stop times are set
     - SR
   * - start_datetime
     - 2016-03-29T08:45:22.000000Z
     - required field to be set
     - SC
   * - end_datetime
     - 2016-03-29T08:48:22.399810Z
     - required field to be set
     - SC
   * - created
     - 2016-03-30T14:58:46.000000Z
     - ISO 8601 date
     - SO
   * - updated
     - 2016-03-30T14:58:46.000000Z
     - ISO 8601 date
     - SO
   * - platform
     - sentinel-3b
     - required field to be set
     - SR
   * - instrument
     - slstr
     - required field to be set
     - SR
   * - mission
     - sentinel-3
     - STAC mission key
     - SC
   * - providers
     - list of data providers
     - STAC providers key
     - SR
   * - gsd
     - 270
     - ground sample distance in m
     - SO
   * - eopf:datatake_id
     - 208100
     - unique acquisition identifier for S1
     - ES
   * - eopf:datastrip_id
     - 208100
     - unique acquisition identifier for S2
     - ES
   * - eopf:instrument_mode
     - HR
     - instrument mode
     - EO


 

A **datetime** field is required to be present by STAC specification. As for
satellite data, a single time stamp is not sufficient to describe the
acquisition process, so this field is required to be set to “null” indicating
the use of **start_datetime** and **end_datetime**.

The metadata item should contain creation and optionnaly update
timestamps, named **created** and **updated**.

All time information fields must be formatted according to the ISO8601
specifications.

The mission field contains short descriptive name of the
satellite mission.

The field **gsd** provides the spatial data resolution
(ground sample distance) in meters (the best resolution in case of several
resolutions in the product).


7.1.2.3       EOPF STAC Extension
=================================

Following the standard and recommendations of the STAC specification, an
extension for the standard suitable for Sentinel data has been
developed. See https://github.com/CS-SI/eopf-stac-extension

The name of the structure consists of the extension name and the
field name, separated by a colon. This matches the STAC specifications.


7.1.2.4       Other STAC Extensions
===================================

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

For the correct use of EOPF-CPM, the mandatory elements are:

 - processing:version 
 - processing:software
 - product:type (for the product name and product structure)
 - product:timeliness_category (for the product name)
 - sat:relative_orbit (for the product name)


7.1.3     Product type-specific and non-discovery metadata
**********************************************************

This chapter lists metadata elements not used for product discovery.
Most of the elements allow detailed descriptions of e.g. sensor state,
orbit parameters, etc. All data structures in this chapter are optional
fields in the sense that not all product types have all of them. Some of
them are sensor-specific and required only for a specific sensor.

Developers are encouraged to use them as much as possible.
If missing and needed, other fields can be added.

The storage format in this section is not restricted to the STAC
standard, nevertheless a similar structure and a JSON based storage
format is used to implement a homogeneous data structure.
These metadata are grouped inside **other_metadata** structure at the same
level as **discovery_metadata** in the EOPF product.

Table 7-1-3-a: Additional metadata attributes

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
   * - history
     - see description below
     - processing history of the product
     - EO


The **phase_identifier** denotes the operational phases with different orbit
configurations (e.g. the tandem phase of Sentinel-3).

Table 7-1-3-b: data_information structure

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


Table 7-1-3-c: band_description structure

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


Table 7-1-3-d: orbit_ephemeris structure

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

Table 7-1-3-e: position or velocity structure inside the orbit_ephemeris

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

Table 7-1-3-f: product_unit structure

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
     - identifier of tile
     - EO


 
**product_unit** is a sensor specific structure that specifies parameters
of the processing frame.

Table 7-1-3-g: meteo structure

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
 

7.1.4     Processing History
****************************

Although the **discovery_metadata** already provide the software identification
used to produce the EOPF data object, the list of ancillary and auxiliary input data
data files is also necessary, therefore
the metadata of EOPF products can contain the complete **history** of the
main processing steps that have been applied to the data after acquisition.
For each step, the information that can be provided is

·       step type or level, software and version, organisation,
processing entity, processing time

·       inputs, ancillary and auxiliary data files, output(s)

·       parameters, configuration

In principle, several inputs of a step may have a history as well. In
complicated cases, the history logically forms a tree. But instead of
representing the tree, the processing steps are represented as a
flattened list (ordered by processing ascending time and linked by
inputs and outputs) to ease the reading access.

 

Figure 7‑1-4 defines the structure of the list of entries in the
processing **history**.

 

.. container::

   { "type": "array",

     "items": {

       "type": "object",

       "properties": {

         "type": { "type": "string" },

         "processor": { "type": "string" },

         "version": { "type": "string" },

         "facility": { "type": "string" },

         "inputs": { "type": "object",

         "output": { "type": "string" },

         "parameters": { "type": "object" }

       }

     }

   }

Figure 7‑1-4: JSON schema for the detailed processing history

The attributes for each step characterise what has been applied when and
where to which input using certain parameters.

·       type characterises the category of the output

·       processor and version identify the processor used in the step

·       facility is the name of the entity or operational service having
generated the product

·       inputs is a key-value structure of roles and product
identifiers. Duplicate keys shall be numbered <key>1, <key>2, … to make
them unique. The concrete key names are defined by the respective
processor.

·       output is the product identifier of the output of the processing
step. It may occur as input in other steps.

·       parameters is an optional key-value structure with parameters
used for processing. It shall be avoided for systematic processing where
a versioned parameter file serves as auxiliary input. It shall contain
parameters used for on-demand processing.

The information provided shall be sufficient to repeat identically the
processing chain.

 

7.2     Metadata attributes of Sentinel products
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

·       used snow climatology map file name

·       used ESA CCI water bodies map file name

·       used ESA CCI land cover map file name

·       list of used ESA CCI snow condition map names

·       list of used LibRadTran Look-Up Tables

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
