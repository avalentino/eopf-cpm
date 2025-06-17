.. _psfd_variable:



**********************************************
6      Variable Representation in EOPF Product
**********************************************

This section defines a set of rules for variables. Variable attributes
shall follow the CF convention. There are rules for dimensions and
corresponding coordinate variables to ensure proper spatial reference
for the product grids. The last sub-section defines chunking of
variables for the EOPF product types.

6.1     General Principles and Design Justification
###################################################

What is a variable? In section 5.1 variables have been introduced as
parts of EO product types to represent gridded information related to
measurements of a sensor. EOPF mainly distinguishes array-structured
information represented in variables and structured attributes. The main
purpose of variables is the concise representation of gridded data,
mainly 2D. But variables can have other numbers of dimensions as shown
by the following examples.

Examples of 1D, 2D, and 3D variables (from SLSTR L1B):

.. container::

   variables:

           int8  s2_radiance_an(rows_an, columns_an)

           int64 time_stamp_a(rows_an)

           float s2_solar_irradiances(visible_detectors, views)

           float s3_bb1_sd(visible_detectors, views, integrators)

   dimensions:

           columns_an = 3000

           rows_an = 2400

           integrators = 2

           views = 2

           visible_detectors = 4


Variables that represent a single value shall be avoided. This
information usually is better represented by a data content-related
attribute. Tie-point grids shall be represented
in variables and not in attributes. More on variable names, data types,
and dimensions follows in sub-sections 6.2, 6.3, and 6.5.

CF shall be used to represent variable metadata in variable attributes.
The reasons for that are:

·       CF defines suitable pieces of information for variables like
units or fill values.

·       CF is widely accepted.

·       CF is supported by the Python software stack EOPF is based on,
mainly xarray and zarr.

CF further attempts to provide meaning to values, as in the definition
of units including time units, valid ranges, flag masks, flag values,
and flag meanings. Standard names are backed by the controlled
vocabulary of a standard name table and a controlled process of standard
name registration. More on
attributes and on spatial reference follows in sub-sections 6.4 and 6.5.

One goal of the EOPF model is harmonization. What can be harmonized on
the level of variables?

·       **variable names** – they shall be lower-case with \_ as word
segregator. The reason is that variable names can directly be used as
attributes in the implementation. The convention in Python [PEP-8] is to
use lower-case names with \_.

·       **spatial reference and coordinates** – There shall be coordinate
variables to provide spatial and other reference to variables. The
reason is that this is essential information that must be automatically
decodable to interpret the measurements. It is part of the
self-descriptiveness of the data.

·       **flag masks and flag values** – The notion of binary or
multi-valued masks is common to many EO data products. They shall make
use of bit patterns to combine binary masks into a packed variable or
flag values for multi-valued masks. The reason is that this can be
supported by EOPF software in a common way and is ready-to-use in the
software together with measurements available as gridded data as well.


6.2     Variable Names
######################

There is a weak goal to preserve variable names of the
former SAFE format (except for the conversion to lower case). The reason
for that is that this makes the EOPF products familiar to the community
that is used to these names. On the other hand, some of the names may be
in conflict with the new group structure or other rules. Therefore, the
principle is “harmonization over preservation”. If in doubt whether the
new name is better, do not stick to the historic name.

Variable names shall be lower-case with \_ as word segregator. The
reason is that variable names can directly be used as attributes in the
implementation, like in

sza_variable = l1b_product.conditions.meteo.sza

The target implementation language is Python. The convention in Python
[PEP-8] is to use lower-case names with \_.

Variable names shall be selected such that they are composed of

·       either widely accepted acronyms – like sza

·       or self-descriptive names – like total_column_ozone

Variable names must be unique within their group. Different from CF that
does not provide any meaning to variable names beyond identification,
variable names shall be selected such that they indicate their content.

Each variable shall have a short name. The short name shall be unique
within the product. Example:

·       variable name longitude in a group coordinates/image_grid_10m

·       short name longitude_10m

To make short names of variables with the same name unique, the variable
name shall be suffixed with underscore and the name of the grid or
group, e.g. longitude_10m.

short_name is an attribute of each variable. The short name can be used
to find a variable in an EOProduct.

6.3     Variable Data Types
###########################

Data types (dtype) of variables shall be selected from the Numpy
fundamental numeric types supported by xarray and dask:

::

    bool, byte, ubyte, int8, uint8, int16, uint16, int32, uint32, int64, uint64
    float32, float64
    complex64 (Complex number type composed of 2 32-bit-precision floating-point numbers)
    complex128 (Complex number type composed of 2 64-bit-precision floating-point numbers)
    datetime64

Simple data types are encoded within the array metadata as a string, following the NumPy array
protocol type string (typestr) format. The format consists of 3 parts:

::

    - One character describing the byteorder of the data
      ( "<" : little-endian; ">" : big-endian; "|" : not-relevant)
    - One character code giving the basic type of the array
      ( "b" : bool (True or False); "i" : integer; "u" : unsigned integer; "f" : floating point;
      "c" : complex floating point; "m" : timedelta; "M" : datetime; "S" : string of characters)
    - An integer specifying the number of bytes the type uses.

The byte order MUST be specified. E.g., "<f8" , ">i4" , "\|b1" and "\|S12" are valid data types.

For datetime64 ("M") and timedelta64 ("m") data types, these MUST also include the units
within square brackets. A list of valid units and their definitions is provided in :

https://numpy.org/doc/stable/reference/arrays.datetime.html#arrays-dtypes-dateunits


A variable can use an integer type with the two attributes scale_factor
and add_offset to represent float geophysical values. The details are
defined in [CF] and called “packed data” there. Example:

        uint16 oa08_radiance(rows, columns)

                scale_factor = 0.00876539f

                add_offset = 0.0f

                fill_value = 65535US

                valid_max = 65534US

                valid_min = 0US


Compared to a float32, this saves half of the memory on the cost of the
conversion where the float value is required. It is suitable for
variables where the sensor provides a lower intensity resolution (14
bits in this case) anyway. A choice shall consider that the distribution
of values is non-logarithmic for integer, but logarithmic for float.
Float can distinguish about as many values between 0 and 1 as between 1
and MAX_FLOAT.

For variables that represent flag-masks, the data type shall be an unsigned integer
type sufficient to distinguish the different values. Up to 8 binary
masks can be represented by an uint8. The same for a multi-valued flag-mask
that shall distinguish up to 255 values. For more combined flag-masks or
values, a larger integer type is required. See the example
of quality_flags in OLCI L1B product type.

Another example of a multi-valued flag-mask with the flag_values attribute
from MSI L1C product type:

    uint8 msk_detfoo_b01(y_60m, x_60m)

        flag_values = 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12

        flag_meanings = "D01 D02 D03 D04 D05 D06 D07 D08 D09 D10 D11 D12"

Gridded flag masks shall be represented in EOPF using such attributes and
suitable integer data types.

6.4     Variable Attributes
###########################

The CF conventions define a set of variable attributes that shall be
represented as attributes of the EOPF variable objects. The attributes
are listed in Table 6‑4.

Table 6‑4: Variable attributes for EOPF products, taken from CF

.. list-table:: Variable Attributes for EOPF Products
   :widths: 20 10 40
   :header-rows: 1

   * - Variable Attribute
     - Obligation
     - Description
   * - long_name
     - required
     - descriptive name that indicates the variable content
   * - standard_name
     - if existing
     - values from controlled vocabulary of the CF standard name table
   * - short_name
     - required
     - variable name unique within the product (extension to CF)
   * - units
     - if applicable
     - units of variable content, from International System of Units
   * - add_offset (scaled variable)
     - if applicable
     - offset to add to the (scaled) value of the variable to get the geophysical value
   * - scale_factor (scaled variable)
     - if applicable
     - factor to multiply the variable value with, applied before adding the offset
   * - fill_value (masked variable)
     - if applicable
     - value of a variable for masked data
   * - valid_min (masked variable)
     - if applicable
     - minimum value of a masked variable
   * - valid_max (masked variable)
     - if applicable
     - maximum value of a masked variable
   * - flag_values
     - if applicable
     - list of flag values
   * - flag_masks
     - if applicable
     - list of values matching unique bit fields
   * - flag_meanings
     - if applicable
     - list of descriptive words
   * - coordinates
     - if applicable
     - identifies coordinate variables (of geophysical variables)
   * - dimensions
     - optional
     - identifies the dimensions of the array
   * - dtype
     - optional
     - numerical type of the unpacked variable data

 

All required and applicable attributes for a variable shall be present.

The standard_name shall
be present if a standard name exists for the variable. It must
not be present else. Do not invent standard names without the process of
standardization offered by CF.

The coordinates attribute is a space-separated list of variable names.

The flag\_\* attributes are applicable only to flag-mask variables.

An example (from OLCI L1 EFR product type) of a variable with its attributes is:

::

           uint8 oa08_radiance(rows, columns)
                   fill_value = 65535
                   add_offset = 0.0
                   coordinates = "latitude longitude"
                   dimensions = "rows columns"
                   long_name = "TOA radiance for OLCI acquisition band 08"
                   short_name = "oa08_radiance"
                   scale_factor = 0.00876539
                   units = "mW.m-2.sr-1.nm-1"
                   valid_max = 1000.0
                   valid_min = 0.0
                   dtype = "<f4"

\

6.5     Scaling and Masking
###########################

**Packed Data** refers to the data array as it is stored in the ZARR file,
which may be in a packed representation to save space.

**Unpacked Data** refers to the data array after it has been read
from the ZARR file and decoded into its original form.

1.	**Scaling**: Scaling involves converting packed data values
to their corresponding unpacked (decoded) values by applying scaling factors.
Scaling factors are used to convert the packed integer or floating-point values
stored in the file to their actual physical units or meaningful values.
For example, if the data is stored as packed integers with a scale factor of 0.1,
unpacking would involve multiplying the packed integer values by 0.1
to obtain the actual values.

2.	**Masking**: Masking involves applying a mask to the unpacked data
to identify and handle missing or invalid values. Masks are often specified
using variable attributes such as fill_value, valid_min, and valid_max.
These attributes define values that are considered missing or invalid,
and they are typically applied after scaling to identify
and handle such values in the unpacked data.

So, the typical order of operations when unpacking data is scaling followed by masking.
This ensures that the packed data is first converted to its actual values
using scaling factors before applying any masking to handle missing or invalid values.

NB: In ZARR format, the fill_value and dtype in the .zarray file
of the zarr product are related to data inside the zarr,
they are not applicable to the unpacked data.
https://zarr.readthedocs.io/en/stable/api/creation.html
On the contrary, fill_value and dtype in the variable attributes
(in the .zattrs) apply to the unpacked data.

6.5.1     Scaling
*****************

The scaling function uses the “scale_factor” and “add_offset” variable attributes.
The “scale_factor” or “add_offset” (or both) is mandatory to use the scaling function.
The scaling operation is automatically applied if scale_factor or add_offset is provided,
with the formula stored_values * scale_factor + add_offset. If add_offset is missing,
it is set to uint(0). If scale_factor is missing, it is set to uint(1).
Note that the “dtype” variable attribute gives the data type of the unpacked variable.
unpacked_value = packed_value * scale_factor + add_offset
The type of the stored variable is the type of the packed data type,
typically byte or integer.

The type of the scale_factor and add_offset attributes should be
the type of the unpacked data, typically float or double.
The dtype attribute helps define the data type of the unpacked data,
which is crucial for interpreting and working with the data correctly in Python.

6.5.2     Masking
*****************

The valid_max and valid_min variable attributes apply to the unpacked (decoded) data.
These attributes are used to define the valid range of values for the variable
in question after it has been unpacked from the packed representation.
When one reads the data in Python, the CPM automatically handles unpacking the data
according to the packing information stored in the map (if any).
After unpacking, the data is represented as EOPF variables
and the valid_max and valid_min attributes define
the valid range for these unpacked values.
The valid_max and valid_min attributes help define the valid range
of values for the unpacked data. These attributes are typically used
for quality control purposes to identify potentially erroneous
or out-of-range values in the data.

The masking function uses the following variable attributes:
valid_min, valid_max, fill_value

The mask is automatically determined from the variable dtype and these attributes.
The mask is applicable only if at least one of the three attributes is provided.
If the fill_value is provided, it is used; if not,
the python numpy.ma default fill_value is used.
The masking operation is automatically applied if at least
one of the three attributes is provided.
The valid_min and valid_max are used only to select the unpacked valid/unvalid data,
so their dtype is identical to the dtype of the unpacked variable,
provided in the variable attributes.
The unpacked array values equal to fill_value are automatically masked by default.
The use of NaN is not allowed in EOPF products, for the sake of code reliability.
The mask and unmask operations follow the dask.ma module.

The fill_value must be of the same data type as the unpacked masked variable data.


6.6     Dimensions and Coordinates
##################################

Variables represent gridded data. The n-dimensional grid is defined
by the dimensions of the variable.

dimensions: columns = 4865 ; rows = 4091 ;

In the previous example, oa08_radiance has the shape of 4091 rows (outer
index) and 4865 columns (inner index). The sequence of dimensions
matters. For EOPF product variables, it shall preferably be rows-columns,
latitude-longitude, y-x, or however the dimensions of a 2D grid are
named. This example also shows how coordinates of an irregular
(non-projected) grid are specified. The coordinates attribute contains a
list of coordinate variable names. These variables have some or all dimensions of
the measurement variable.

Latitude, longitude, and altitude provide the spatial reference for each
pixel of the measurement variable. The time can provide a
temporal reference of the row of the measurement variable. There can be
more coordinate variables than just space and time. Considerations can
be found in [CF].

If a product is projected to some regular grid then the representation
of latitude and longitude of each pixel is not required as it can be
computed from the CRS, provided in the product metadata.
This applies to Sentinel-2 MSI L1C and L2A.

Unless specified differently for a particular product type, coordinates
shall represent the centre of a pixel. (Note that this means that the
spatial extent of the image exceeds the extreme coordinates by half a
pixel.)

6.7     Chunking
################

Chunking is a feature of a variable. It denotes how the data array is
split into parts. The purpose of the chunks mainly is to be able to
handle these parts independent of each other, e.g. for compression and
decompression, or for processing. Usually, several variables of a
product share how they are chunked to support processing of variable
combinations.

Though chunking is very important for concurrent processing, reading,
and writing, there is no simple rule how to chunk EO data products. It
depends on the use. What can be stated:

·       For each EO data product type the selection of chunk sizes for
each variable is an essential step.

·       Variables that are used together shall be chunked homogeneously,
with the same chunk size for variables of the same dimensions.

·       Variables with small amounts of data (< 1 MB) shall usually not
be chunked. Note that dask chunks are rather large compared to tiles
that may be optimal for display.

·       Specific algorithms may take advantage of having complete (sets
of) rows in memory. If other algorithms or the storage representation
preferably use smaller blocks then re-chunking during processing can
help to merge smaller blocks into full-width blocks. They can be split
later in the chain into smaller blocks again.

·       The number of chunks usually shall be in the order of the target
concurrency aimed at for processing the data. The number of chunks may
be a small multiple of the target concurrency.

·       The other aspect of chunks is that they are the smallest unit
that must fit into memory uncompressed during processing. Chunks shall
be selected small enough that they easily fit into memory. As many
chunks of different variables as required for a single processing step
need to fit into memory.

As a very draft rule of thumb, large grids shall be split into between
2*2 to 4*4 chunks.

Chunk sizes are used when writing products into storage and when reading
them from storage. When writing, they physically determine how the data
is written. For the zarr format the number of chunks directly
corresponds to the number of files written, and to be opened later when
reading the data. Defaults are defined per product type.

For product types in EOPF the default chunking is defined with the
dimensions. This ensures that variables that share dimensions are
chunked in the same blocks. Furthermore,

·       Chunking shall be defined in a way that spatially corresponding
grids in different resolutions are chunked into spatially corresponding
blocks.

·       Dimensions of axis that are usually used together have a chunk
size identical to the dimension, i.e. they are not chunked.

·       Dimensions of axis that are usually used one by one shall have a
chunk size 1, splitting the n-D array into separate (n-1)-D arrays.

·       In addition to a chunk size number the specification shall allow
to specify that a dimension shall not be chunked.

6.7.1     Dimensions and chunk sizes of Level-0 products
********************************************************
This section will be written by mid 2024.

6.7.2     Dimensions and chunk sizes of Sentinel-1 products
***********************************************************
This section will be written by mid 2024.

6.7.3     Dimensions and chunk sizes of Sentinel-2 products
***********************************************************

The Sentinel-2 products have measurement grids in three different
resolutions, in addition to a coarse angles grid and a
meteorological grid with different projection. The measurement grids
shall be chunked into 6x6 chunks. This way, variables of different
resolutions have spatially matching chunks and can be processed
block-wise.

Table 6‑7-3 lists dimensions and chunk sizes for S02MSIL1C products. The
three main grids are divided into 6x6 chunks. The angles grid and the
meteorological grid are small enough to fit into memory and are not
chunked.

Table 6‑7-3: Chunk sizes of Sentinel-2 MSI Level-1C products

.. list-table:: Chunk sizes of Sentinel-2 MSI Level-1C products
   :widths: 20 20 20
   :header-rows: 1

   * - Dimension name
     - Typical size
     - Default chunk size
   * - y_10m
     - 10980
     - 1830
   * - x_10m
     - 10980
     - 1830
   * - y_20m
     - 5490
     - 915
   * - x_20m
     - 5490
     - 915
   * - y_60m
     - 1830
     - 305
   * - x_60m
     - 1830
     - 305
   * - y_a
     - 23
     - 0
   * - x_a
     - 23
     - 0
   * - latitude_meteo
     - 9
     - 0
   * - longitude_meteo
     - 9
     - 0
   * - bands
     - 13
     - 0
   * - detectors
     - 12
     - 0


 
Dimensions and chunking sizes for Sentinel-2 Level 2A are identical
to the L1C ones.

6.7.4     Dimensions and chunk sizes of Sentinel-3 products
***********************************************************

The optical Sentinel-3 products have a tie-point grid for angles and
meteorological conditions in addition to one or several measurement
grids. The measurement grids shall be chunked into 2x2 to 4x5 chunks.
Chunks of different variables are automatically aligned by using one
chunk size per dimension. The legacy SAFE products partially had
different chunks for measurements like radiances and for geo-coding and
quality flags. And they had odd chunk sizes that could not be divided
evenly.

Table 6‑7-4-a lists dimensions and chunk sizes for S3OLCEFR products. There
is one main grid chunked into 4x5 blocks. The tie-point grid and the
orphans grid are small enough to fit into memory and are not chunked.

Table 6‑7-4-a: Chunk sizes of Sentinel-3 OLCI Level-1 EFR products

.. list-table:: Chunk sizes of Sentinel-3 OLCI Level-1 EFR products
   :widths: 20 20 20
   :header-rows: 1

   * - Dimension name
     - Typical size
     - Default chunk size
   * - rows
     - 4091
     - 1024
   * - columns
     - 4865
     - 1024
   * - tp_rows
     - 4091
     - 0
   * - tp_columns
     - 77
     - 0
   * - removed_pixels
     - 135
     - 0
   * - pressure_level
     - 25
     - 0
   * - wind_vector
     - 2
     - 0
   * - bands
     - 21
     - 0
   * - detectors
     - 3700
     - 0

\

Table 6‑7-4-b shows the same for S3OLCERR. The reduced resolution product
is usually half an orbit long. It has a coarser resolution and has e.g.
8x3 chunks, depending on the actual length.

Table 6‑7-4-b: Chunk sizes of Sentinel-3 OLCI Level-1 ERR products

.. list-table:: Chunk sizes of Sentinel-3 OLCI Level-1 ERR products
   :widths: 20 20 20
   :header-rows: 1

   * - Dimension name
     - Typical size
     - Default chunk size
   * - rows
     - 15104
     - 2048
   * - columns
     - 1217
     - 512
   * - tp_rows
     - 15104
     - 0
   * - tp_columns
     - 77
     - 0
   * - removed_pixels
     - 135
     - 0
   * - pressure_level
     - 25
     - 0
   * - wind_vector
     - 2
     - 0
   * - bands
     - 21
     - 0
   * - detectors
     - 3700
     - 0


 
The dimensions and chunk sizes for the OLCI Level-2 LFR
product are identical to the OLCI Level-1 EFR product ones.

Table 6‑7-4-c lists dimensions and chunk sizes for the 8 grids of the SLSTR
Level-1 product. Since the sizes are even numbers, the chunk sizes are
selected as dividers of them, not as powers of 2. Each grid is divided
into 2x2 chunks.

Table 6‑7-4-c: Chunk sizes of Sentinel-3 SLSTR Level-1 RBT products

.. list-table:: Chunk sizes of Sentinel-3 SLSTR Level-1 RBT products
   :widths: 20 20 20
   :header-rows: 1

   * - Dimension name
     - Typical size
     - Default chunk size
   * - rows_an
     - 2400
     - 1200
   * - columns_an
     - 3000
     - 1500
   * - rows_ao
     - 2400
     - 1200
   * - columns_ao
     - 1800
     - 900
   * - rows_bn
     - 2400
     - 1200
   * - columns_bn
     - 3000
     - 1500
   * - rows_bo
     - 2400
     - 1200
   * - columns_bo
     - 1800
     - 900
   * - rows_in
     - 1200
     - 600
   * - columns_in
     - 1500
     - 750
   * - rows_io
     - 1200
     - 600
   * - columns_io
     - 900
     - 450
   * - rows_fn
     - 1200
     - 600
   * - columns_fn
     - 1500
     - 750
   * - rows_fo
     - 1200
     - 600
   * - columns_fo
     - 1500
     - 750
   * - rows_tp
     - 1200
     - 0
   * - columns_tp
     - 130
     - 0
   * - orphan_pixels_an
     - 374
     - 0
   * - orphan_pixels_ao
     - 224
     - 0
   * - orphan_pixels_bn
     - 374
     - 0
   * - orphan_pixels_bo
     - 224
     - 0
   * - orphan_pixels_fn
     - 187
     - 0
   * - orphan_pixels_fo
     - 112
     - 0
   * - orphan_pixels_in
     - 187
     - 0
   * - orphan_pixels_io
     - 112
     - 0
   * - detectors_an
     - 4
     - 0
   * - detectors_ao
     - 4
     - 0
   * - detectors_bn
     - 4
     - 0
   * - detectors_bo
     - 4
     - 0
   * - detectors_in
     - 2
     - 0
   * - detectors_io
     - 2
     - 0
   * - detectors_fn
     - 2
     - 0
   * - detectors_fo
     - 2
     - 0
   * - integrators
     - 2
     - 0
   * - t_series
     - 5
     - 0
   * - p_atmos
     - 25
     - 0

 

Table 6‑7-4-d lists dimensions and chunk sizes of the SLSTR Level-2 LST
product. It has just one main grid and a tie-point grid. The number of
rows is slightly larger than the number of rows of the respective Level-1
input. The main grid is divided into 2x2 chunks.

Table 6‑7-4-d: Chunk sizes of Sentinel-3 SLSTR Level-2 LST products

.. list-table:: Chunk sizes of Sentinel-3 SLSTR Level-2 LST products
   :widths: 20 20 20
   :header-rows: 1

   * - Dimension name
     - Typical size
     - Default chunk size
   * - rows_in
     - 1202
     - 601
   * - columns_in
     - 1500
     - 750
   * - orphan_pixels_in
     - 187
     - 0
   * - rows_tp
     - 1202
     - 0
   * - columns_tp
     - 130
     - 0
   * - nval
     - 256
     - 0
   * - t_series
     - 5
     - 0
   * - p_atmos
     - 25
     - 0



Table 6‑7-4-e lists dimensions and chunk sizes of the SYNERGY Level-2
product. As SLSTR has been reprojected to the OLCI grid, there is just
one main grid divided into 4x5 chunks as for the OLCI Level-1 product.

Table 6‑7-4-e: Chunk sizes of Sentinel-3 SYN Level 2 products

.. list-table:: Chunk sizes of Sentinel-3 SYN Level-2 products
   :widths: 20 20 20
   :header-rows: 1

   * - Dimension name
     - Typical size
     - Default chunk size
   * - rows
     - 4091
     - 1024
   * - columns
     - 4865
     - 1024
   * - tp_rows
     - 4091
     - 0
   * - tp_columns
     - 77
     - 0
   * - removed_pixels
     - 122
     - 0
