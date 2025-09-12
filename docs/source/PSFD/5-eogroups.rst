.. _psfd_group:


 
******************************************************
5      Variables and Group Structures in EOPF Products
******************************************************

This section defines a group structure for variables of EO products,
applicable to all Sentinel-1/2/3 Level-0/1/2 data and shows the
variables and grouping for EO products of different sensors and levels.
After a subsection with general rules, there are subsections for Level 1
and Level 2 of Sentinel-1, Sentinel-2, and Sentinel-3, followed by
subsections with group structures of Level 0 products of all three
Sentinels.

5.1     General Principles
##########################

**Earth Observation data product items** are sets of related measurements
of a sensor for a particular time period and a corresponding spatial
coverage. A product item consists of several, often gridded layers of
measurements. These layers are represented in variables of an EO data
product item. Other gridded information related to measurements of the
sensor is represented as variables as well. As an example, the
acquisition taken with the Sentinel-3 OLCI sensor at 2022-04-23 10:14:59
lasting for 3 minutes and processed to Level 1B is such an Earth
Observation data product item.

**Earth Observation data product types** are generalisations of EO
product items. The EO data product type defines the
variables included in all EO data product items of the
respective type. Types are usually distinguished by at least the sensor
and the processing level. As an example, Sentinel-3 OLCI L1B is a
product type.

Product types can have a large number of variables. For
example, Sentinel-3 SLSTR Level 1B comes with more than one thousand
variables. Groups help to structure these variables: An EO
data product group is a set of variables or a set of groups.
The top-level groups of such a nested hierarchy of groups and variables
are parts of the EO product type. EOPF defines common top-level groups
(measurements, conditions, quality)
for all Sentinel product types and specific group structures for
individual Sentinel product types.

Side note: While groups provide structure to variables, they do not
change the definition of an EO data product item, its information
content. The information content is still defined by the set of
variables belonging to a product. The group structure is rather on the
syntactic aspect. It allows to choose simpler names for variables that
need to be unique only within the group.

EOPF product and variables can have JSON-compatible
nested key-value structures with attributes, discovery and
specific metadata, relevant for process and interpretation, and
the processing history. Attributes of variables are defined in section 5.4.
Other attributes are part of EOProduct. The structures of the discovery
metadata of EOProduct define a STAC [STAC] extension. Details
are described in section 7.

The details of each product type structure is also accessible in the
gitlab documentation of the eopf-cpm.

5.1.1     Top-level structure and groups of EO products
*******************************************************

The top-level groups of an EO data product item are shown in Figure 5‑1.

.. image:: ../_static/figure-5-1.png 
   :width: 500
   :alt: Figure 5-1

Figure 5‑1: Top-level groups of EO data products common to all product types

Each of the groups either contains product type-specific variables.

* The measurements group shall contain variables for the sensed
  data. There may be subgroups, in particular if there are primary
  and orphan measurements (e.g. data in the overlapping area of optical
  detectors where one is primary and the other is orphan), or if there are
  different grids.
* The quality group shall contain variables with flags and quality
  information that help to filter measurements. Again, there can be
  subgroups, e.g. in case of different grids. Details for flag masks and
  flag value variables are described in section 5.4 and with the product
  type definitions in subsequent sections.
* The conditions group shall contain variables that describe
  measurement conditions. These conditions may be geometric (angles),
  meteorological (pressure, wind, etc.), and instrumental (detectors,
  clock, ...). There may be subgroups (geometry, meteo, instrument) for the
  different conditions. Details are defined in the product type
  definitions in subsequent sections.

The top-level groups are common to all Sentinel Level-0/1/2 data. The
subgroups may however differ according to the specific variables of the
respective product type.

In addition, a coordinates group is present in the EOPF ZARR storage format.
However, in an EOProduct in memory, the coordinates group does
not exist as the coordinates are present near the associated variables.
The coordinates group contains coordinate variables, i.e.
latitude, longitude, y, x, altitude, time if they exist. Coordinates
are variables that provide location information to other grid
variables with shared dimensions. There can be subgroups if there are
grids of different dimensions, in particular for an image grid and a
tie-point grid. Rules are defined in section 5.1.2. Details are provided
with the product type definitions in subsequent sections. The coordinates
are available in the mapping configuration of the EOProduct type for the sake of
definition.

5.1.2     General Rules for Group Names
***************************************

Group names shall be lower-case with \_ as word segregator. The reason
is that group names can directly be used as attributes in the
implementation, like in

meteo_group = l1b_product.conditions.meteo

The target implementation language is Python. The convention in Python
[PEP-8] is to use lower-case names with \_.

5.1.3     General Rules for Dimensions and Coordinates
******************************************************

The Climate and Forecast convention [CF] uses the concepts of dimensions
and coordinate variables. EOPF follows this approach.
In the EOPF product, the coordinates are near the variables in agreement
with the Xarray and NetCDF conventions.
This integration supports both Xarray and Unidata flavors of ZARR and the
in-memory representation harmonizes with Xarray,
facilitating data manipulation.

Dimensions are the axes of the n-dimensional arrays of variables. A
dimension has a symbolic name and a size. The combination of dimensions
of a variable defines the shape of its data array. Typical dimensions
are row, column or time, but also latitude and longitude with the
meaning of “number of latitude values”, “number of longitude values”.

Dimension names shall use underscore ‘\_’ as word segregator as well.

Each dimension can be associated with a corresponding coordinate
variable. By convention, the coordinate variable if it is 1D, shall be
named as the respective dimension. Example: A coordinate variable “time”
shall have dimension “time”. The variable provides time values to other
variables that have the “time” dimension. The same with latitude and
longitude that can be provided as 1D variables for geographic
projections. For other projections and for pixel geocoding, latitude
and longitude are 2D coordinate variables. For 2D coordinate
variables, the dimension names shall differ from the name of the
coordinate variable. Example: latitude may have the dimensions row,
column.

In defining the dimensions and coordinates, it is important to:

·       identify how many different dimensions (considering in
particular their size) are required within a product type, and also
whether there are grids of different resolutions and additional
variables beyond measurements with different dimensions. Dimension names
shall be unique within an EO data product.

·       identify the coordinate variables to locate data values in time
and space [CF, section 5]. A coordinate variable shall have the same
name as its single dimension if it is 1D.

5.1.4     General Rules for Groups
**********************************

The top-level groups are mainly motivated by a semantic distinction of
variables: measurements are variables that are derived from the sensor
signal itself. Quality collects information related to the measurement
that may limit its applicability by flags that identify invalid pixels.
Conditions contain information that has an influence on the measurement,
but which may be derived from a different internal or external source,
like meteorological variables or angles. And coordinates provide
reference between the different variables and the observed subject, in
particular the location and time. But the semantic objective is not
the only driver for grouping strategy.

The following general rules have guided the definition of group
structures described in the following sections. They also apply for
future product types.

·       **Group variables with the same dimensions / shape and the same
coordinates.** Separate variables with different shape into different
groups. The dimensions of a variable are the axes of its array and
their extent, e.g. the number of rows and columns. The coordinates of a
variable are variables that relate their dimensions to reference
information, e.g. latitude and longitude variables. Example for an
application of this rule: In SLSTR L1B products there are different
views (nadir and oblique) and grids (a, b, i, f). This rule leads to
different subgroups of measurements (and of coordinates), one for each
view and grid combination. But the variables for different wavelength of
one view and grid are in the same subgroup because they share shape and
coordinates.

·       **Collect coordinate variables** used in more than a single
other group in mapping coordinates group. Example: The quality variables
usually share their shape and coordinate variables.

·       **Group by semantic criteria** and put variables with a similar
meaning into a group. Example: variables for the different wavelengths
of a sensor but the same resolution shall be in one group.

·       **Group by pragmatic criteria** in the sense that variables used
together shall preferably be in a group, and variables rarely used are
separated. Example: orphan measurement variables with the duplicate
measurements in overlapping detector areas and related variables shall
be in different groups than the main measurements.

·       **Use top-level groups**, do not add
top-level groups for applications. Example: the OCN product type
contains three sets of variables for the “applications” owi, osw, and
rvt. owi, osw and rvt shall be subgroups of measurements
though they do not share any of the coordinates.

·       Generally, suitable variable names shall be chosen, following
the principle “harmonisation over preservation”.

·       Avoid deep-structured hierarchies, prefer to have two levels
of groups for common Sentinel product types.

·       Avoid a “misc” group of legacy formatted files, favour a clear
structure for the new EOPF format, abandoning information in the legacy
SAFE products that would be “unnecessary/obsolete” in the new EOPF
format.

The rules do not strictly imply a certain grouping way. Sometimes, two
rules lead to different solutions, and only their weight helps to decide.
But in the end, they provide reasons for a particular choice.

5.1.5     Link to the Legacy SAFE Format  
****************************************

The original SAFE format followed to define the Sentinel products is
replaced by the new EOPF format definition. The future re-engineered
versions of the Sentinel data processors will directly generate
Sentinel-1/2/3 products in EOPF format.

The EOPF format definition includes a mapping with the legacy SAFE
format allowing to convert the future products natively generated in
EOPF format into SAFE and also existing SAFE products into the new EOPF
format.

While the EOPF to SAFE conversion allows to reconstruct the essential
components of SAFE products, a complete reconstruction is not possible.
See section 4.7 for details.

5.1.6     Description and details available on internet EOPF site
*****************************************************************

The following link provide full HTML structures of main Sentinel user
products. The level of detail is the identification of all groups and
subgroups of the respective product types and the assignment of
variables to the groups, as well as variable attributes.
The values are either constants applicable for
the product type, or example values for a certain product instance,
depending on the metadata scope of the attribute (product type or
product instance). (All HTML files are in a zip archive together.)

https://eopf-public.s3.sbg.perf.cloud.ovh.net/index.html

EOPF product attributes are defined in section 7, both for EOPF in
general and for individual product types.

5.2     Groups of specific product types
########################################

Details on groups and variables for the different EOPF product types
are available in :

https://eopf.copernicus.eu/eopf-products-and-adfs/
