.. _psfd_concepts:


*************************************
2 Overview of main EOPF data concepts
*************************************

This section is an overview of the main concepts of the EOPF product
data representation.



2.1 Earth Observation data, product type, and product item
##########################################################

Earth observation satellite sensors generate data streams of sensor
data. Often, for scanning sensors this is a continuous series of scan
lines that undergoes transformations from sensor signals to data, and
that is segregated into items of certain temporal length (e.g. 3
minutes) or spatial extent (the Sentinel-2 granules) in a later step
after downlink. This segregation provides units easier to manage than
the complete stream, in particular for identification, for transfer, and
for processing purpose. It may be a disadvantage in other cases, often
mitigated by providing some overlap between adjacent items.

The term commonly used for these data items is "Earth Observation data
product”. The concept of product comes with two aspects:

* Product type encompasses the commonalities of all product items
  of a series, i.e. the kind of data included, the variables (see below)
* Product item identifies the individual member of a series, i.e.
  the acquisition of a certain sensor during a certain time period
  processed to a certain level

Earth observation data products contain data that are referenced to the
observed domain, in particular spatial reference of gridded data, and
temporal reference. This is sometimes complicated as the observed object
may be the Earth surface, but it may also be something else, e.g. a
cloud, which is information that may also be part of the EO product if
determined somehow. EO products often combine data related to each
other, e.g. in variables for different wavelength that form a spectrum.

Product types are distinguished by criteria like

* In-orbit sensor
* Processing level [Levels]
* Set of variables (which depends on the first two criteria)
* Attributes like sensor mode or spatial resolution

Purposes of the distinction into product types are:

* To define a common data representation schema, in particular the
  set of variables and attributes expected for each item of the respective
  product type.
* To use the type like a collection, to identify all items that
  can be used together in a time series.

There can be different approaches for a type system, depending on
whether to focus on the representation schema (same variables=same type)
or on the collection aspect (same mode, same resolution, maybe same
platform). Criteria that are not part of the type can still be part of
identifying information for a product item. Example: In addition to
start time and type, the platform A or B is identifying for a product
item. The product type definitions and product item naming rules for
EOPF are provided in section 3.

Legacy SAFE manifest metadata files contain a product type field as
well. Examples of legacy product types are SLC, S2_MSI_1C, and
OL_1_EFR. This shows that sensor mode was not part of the type, nor
was the platform, but the resolution of OLCI products (EFR, ERR) was
part of the type.

2.2 Variables and Groups
########################

A variable is a representation of measurements that share common
properties. All data contained in a variable has the same geophysical or
technical origin, the same physical unit, and also the same data type in
a technical sense (floating point, integer, etc.). The data of a
variable is in most cases stored as a grid of equidistant single
acquisitions, the pixels.

The set of variables are the main constituent of the product type. Each
product type has a certain set of variables (more formal, types of
variables) to represent the measurements and additional data for that
type. Variables can be 1D, 2D, 3D, 4D or more. Variables that
represent a single value by product definition should be kept as a top-level attribute.
Variables may contain a single value when represented with one or more dimensions.
They may represent measurements of the sensor, geometric information, quality
information like flags, or conditions of the acquisition like
atmospheric data. Each product instance of a product type has its set of
variables with individual data.

The set of variables for certain product types is rather large and
ranges up to 1000 for Sentinel data. Therefore, the EOPF model uses
groups of variables and groups of groups to structure variables in a
tree (xarray datatree).

Note that the introduction of groups does not change
the possible data content that can be represented by a product type. It
is rather a syntactic means to provide structure and to have simpler
variable names.

2.3 Dimensions and coordinate variables
#######################################

Dimensions determine the size of variables. Each product type has a set
of dimension names. Within the product type, each variable has a tuple
of dimension names according to its dimensionality: a 2-D variable has
two dimension names, e.g. row and column in that sequence. The dimension
names are part of the interpretation of the data array of the variable.
Dimension names are unique within a product type.

Each product item has a set of dimension names and integer-valued sizes.
The dimension names are those of the respective product type. The values
determine the actual sizes of the variables. For the sake of homogenization
of the multidimensional variables, the last 2 dimensions are y and x whenever possible:
e.g. rows, columns, polarizations becomes polarizations, rows, columns.

When possible, the dimensions are defined and associated with coordinates.
For example, in the S03OLCEFR product type,
the measurement variable oa05_radiance has two dimensions rows and
columns. There are associated coordinate variables latitude and longitude
with the same dimensions.
The coordinate variables provide the spatial reference for each pixel on
the Earth surface. In this case, the spatial reference is provided as
geographic coordinates per pixel. In EOPF, coordinates are usually
specified for pixel centres.

The way spatial reference is specified for variables for EOPF data
products follows the CF convention [NetCDF CF v1.9]. Depending on the
spatial projection, coordinate variables may be 1D for regular grids,
may be with metric units instead of degrees, and a projection may be
specified as coordinate reference system (CRS) with a name and certain
parameters usually at the product type level.
For other dimensions, there may be coordinate variables as
well. Coordinate variables provide meaning to dimensions.

For example, the Sentinel-2 Level-1C product type contains radiance variables
with different spatial resolutions that use different dimension names and
different coordinate variables to represent their grids. So the grids can be
spatially related by the values of their respective coordinate variables.

2.4 Option of stacking 2-dimensional variables
##############################################

There are cases where several 2-dimensional variables of the same shape
and type exist in a data product. Examples are the bands of a
multi-spectral image product or the polarizations available in a SAR
product. They can either be represented as n variables, one for each
wavelength or polarization, or as a 3-dimensional array with the
wavelength or polarization as additional dimension.

.. code-block:: text

   oa01_radiance(rows, columns), oa02_radiance(rows, columns)

or

.. code-block:: text

   radiance(wavelength, rows, columns)

The second representation is suitable for hyperspectral data and may
also be used for multi-spectral data. On the other hand, there is no
simple name any more to access a certain band. The current
representation uses 2-dimensional representations in most cases. But it
does not exclude 3-dimensional representations. Future evolutions may
modify this choice.

Note also that a 3D or 4D variable cannot be directly converted to the COG
format. In such case, the variable is split in 2D arrays and results in
several 2D TIFF images inside the COG product.

2.5 Stored chunks and in-memory blocks
######################################

EOPF makes use of Dask, a framework for concurrent computation in Python.
EOPF variables in memory are represented by Dask arrays. Dask arrays are
organized in blocks of smaller Numpy arrays. These blocks are key to
Dask concurrency. In many cases, all blocks of a Dask array can be
processed concurrently. Therefore, the choice of block sizes for EO
product variables is essential for performance.

.. image:: ../_static/figure-2-5-a.png
   :width: 500
   :alt: Figure 2-5-a


.. image:: ../_static/figure-2-5-b.png
   :width: 500
   :alt: Figure 2-5-b

\
Figure 2‑5: Possible chunks/blocks of two variables that allow for a
concurrency of 16 or 25 respectively. Blocks in the last row or column
may have a smaller size than the other blocks.

Furthermore, EOPF products are stored in compressed formats that are
chunked. Each chunk is independently compressed such that it can be read
and – depending on the storage format – also written independently of
other chunks. For this to work the block sizes for processing task are
preferably aligned somehow to the chunk sizes of the stored inputs.

There is a trade-off regarding chunk sizes. Dask recommends rather large
chunks (of 100 MBytes) because of the overhead of organizing the dask
graph that controls the process. For compression, the chunks should not
get too small either. Same for storage in zarr as there is one
file/object per chunk which means one file access or http request per
chunk to access a complete array. On the other hand, large chunks limit
concurrency, and the recommendation of 100 MBytes would result in a
single chunk per variable.

Processing job usually involves several input variables and combines
them to new variables into the output product. For block-wise algorithms,
this requires that the blocks of variables to be combined share the same
structure, splitting the input into e.g. 4 times 4 blocks. If a variable
has a different block structure like in Figure 2‑5 then one of them must
be re-chunked which is often inefficient due to large memory consumption
or duplicate computations.

Accessing only a spatial subset of a data product and processing with
high concurrency benefits from (smaller) chunks. For highly concurrent
processing, there is the option to re-chunk the input before processing
it. Each chunk may be sub-divided into smaller blocks in memory that can
be processed concurrently afterwards.

EOPF data products are time slices. They are not optimal for time series
access. Other data organizations are better suited for that, e.g. data
cubes. They come with two different representations of the data, one
suitable for spatial access of a time slice with spatially larger
chunks, and one suitable for time series access with spatially smaller
and temporally larger chunks. Note that low-level satellite data not
projected to a common grid is not directly suitable for temporal
stacking. Nevertheless, if time series access is an important
application, the introduction of duplicate storage with two different
chunk sizes could be considered for specific collections.

EOPF processors can select the adequate Dask chunk size.

Note that the minimum data unit and the chunk size are different.
The minimum data unit is the minimum area or time amount of data required for the correct execution
of the processor, while the optimum chunk size is the best chunk size
regarding the processor performance depending on the available computing power and the cloud configuration.

2.6 Attributes
##############

While variables are able to represent uniform gridded data, attributes
are means to represent scalar or structured information.
The use of NaN or NaT is not recommended as it can induce problems with json and some coding languages.

::

  "measurements/image/oa05_radiance/.zattrs": {
       "long_name": "TOA radiance for OLCI acquisition band 05",
       "short_name": "ao05_radiance",
       "standard_name": "toa_upwelling_spectral_radiance",
       "units": "mW.m-2.sr-1.nm-1",
       "scale_factor": 0.010095260106027126,
       "add_offset": 0.0,
       "valid_min": 0,
       "valid_max": 65534,
       "fill_value": 65535,
       "coordinates": "latitude longitude",
       "dimensions": "rows columns"
  }

Figure 2‑6: Attributes of variable oa05_radiance of OLCI Level-1
product type

In EOPF, attributes are used in two places:

* Variable attributes follow the CF convention and describe
  features of variables like name, unit, value range, scale and offset.
  They are flat. An example is shown in Figure 2‑6.

* Product attributes, called metadata, are structured depending on each
  product type. The value of an attribute may be either a string
  of characters, a single value or a structure of attributes again.
  Among the product attributes there is one structured tree with discovery
  metadata. The discovery_metadata follow the STAC core and extensions.
  The other product type-specific attribute structure is called other_metadata.
  It contains record structures or simple tabular data.
  The use of NaN or NaT is not recommended as it can induce problems with json and some coding languages.

2.7 Storage
###########

The default storage for EOPF products is ZARR.
However, other formats can be optionally chosen in EOPF: SAFE, COG and NetCDF.
More details on the different storages and comparisons are available in another chapter.
