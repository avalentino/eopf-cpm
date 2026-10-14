.. _psfd_storage:

 
**************************
4      EOPF Storage Format
**************************

This section describes the “physical” storage representation of the EOPF
data products. An EOPF product can be stored in files of different
alternative formats, in particular zarr and in SAFE
format. The data to be stored and the particular structures of the
different product types are defined in later sections on
“logical” structures of EOPF data products. This section introduces
generic rules how groups, variables, and metadata of EOPF data products
are represented in the different formats.

Editors note: It may have been formally clearer to put this section at
the end after the definition of all the logical structures like groups,
variables, and attributes of the different product types. But it is
decided to present the physical representation first and use forward
references as it may be simpler to look at a concrete representation
first and to dive into the details of structure definitions afterwards.

4.1     Format Introduction
###########################

A summary of the main features of the four formats supported to store
EOPF products is provided here with some explanations how these formats
are used to represent EOPF data products. \ *However, please note that
the nominal storage format for EOPF products is the zarr format.* \

4.1.1     Zarr
**************

Zarr is a format for the storage of chunked, compressed, n-dimensional
typed arrays [Zarr v2]. An overview is available on
\ https://aws.amazon.com/blogs/publicsector/decrease-geospatial-query-latency-minutes-seconds-using-zarr-amazon-s3/ \.
The zarr format uses an abstraction of key-value pairs
to represent a complex data item. Any storage interface that
allows to store arbitrary binary data items under named keys can serve
as zarr store. In particular, a directory hierarchy of a POSIX file
system with path names as key and file content as data item fulfils this
interface. Cloud storage (S3, Swift) has this interface as well.

·       Example of a key: “measurements/b12/3.2”. The corresponding data
item is a compressed chunk of the b12 array in block row 3 and block
column 2. Chunks of the last block row and block column may be smaller
than the other chunks. Arrays and their chunks can have any number of
dimensions. The respective keys of the chunks have as many numbers
as there are dimensions, e.g. “1.0.3” for a chunk of a 3D array.
Different arrays are stored in different directories. A simple JSON file
named zarr.json (key measurements/b12/zarr.json) contains type and dimension
information for the array stored in a directory.

·       A hierarchy of directories with arrays in (leaf) directories
builds a zarr structure. The directory hierarchy, if more than a second
level, represents a group structure.

·       Attributes can be added to any level of the directories down to
the array directories. Attributes are also represented in zarr.json with  names and
values. All attributes and array properties can be consolidated into
the zarr.json file available on the top level zarr directory. Only
this single file needs to be read to access information on all variables
and attributes of the zarr data item.

There are software packages in different programming languages that
simplify the access to zarr files. Zarr files can be streamed for
reading and writing in any sequence and concurrently.

Section 4.4 explains how EOPF data products are represented in zarr.


4.1.2     SAFE
**************

The Standard Archive Format for Europe SAFE [SAFE] is a container format
with image data in binary formats and metadata in XML.

·       The data is stored in files formatted in other binary formats
like GeoTIFF, JPEG2000, NetCDF4, or GRIB, and in some cases in XML.

·       The XML metadata is formatted according to the XFDU standard
[XFDU 2008]. It contains an inventory of the files contained and
additional metadata.

There are software packages to read the various binary formats, with
different supports in different programming languages. Parsing and
writing XML is supported by many programming languages. There are tools
that read SAFE formatted EO data products, e.g. ESA SNAP and existing
data processors.

Section 4.7 explains how EOPF data products are represented in SAFE if
converted back to SAFE, and which restrictions apply for this conversion.

4.2     General Principles and Design Justification
###################################################

EO data product items are stored for two purposes: for preservation and
for transfer. Product items are preserved after acquisition and
processing until they are used in applications. And product items are
transferred from the processors that have generated them to storage and
from storage to the applications that use them.

Several storage formats have been considered for EOPF product items.
They differ in whether they support concurrent reading and writing also
for cloud storage, the number of files stored and to be copied in case
of download, and the target tools. Table 4‑1 compares these features of
the different formats.

Table 4‑2: Features of EOPF Storage Formats

.. list-table:: Features of EOPF Storage Formats
   :widths: 10 20 20 20
   :header-rows: 1

   * - Format
     - Concurrent streaming
     - #files (for download)
     - Target tools
   * - zarr
     - reading+writing
     - #vars \* #blocks
     - zarr, eopf
   * - zipped zarr
     - reading
     - 1
     - download, zarr, eopf
   * - SAFE
     - no
     - #vars / #vars_per_file
     - legacy Sentinel software

 

·       The zarr format stores a block in a file and can be read and
written with block-wise parallelisation. It is currently considered the
default format for EOPF product items because it supports both reading
and writing from cloud storage.

·       The zipped zarr is a container format for the multi-file zarr
that packages the zarr files into a single non-compressed zip file. This
can be transferred, and it can also be stream-accessed in cloud storage
(or local storage) for reading without unzipping. It is expected to be a
preferred transfer format. The command to be used is :  

.. code-block:: bash

   zip -0 -R product.zarr.zip product.zarr

·       The SAFE format is the legacy format that is supported for
reading legacy inputs and also for writing to serve as inputs
for tools that expect SAFE inputs. There are some restrictions
regarding what can be reproduced when converting from SAFE to EOPF and
back to SAFE as not all details of the former metadata files are
preserved.

The supported conversions by the eopf-cpm are:
 - EOProduct to ZARR
 - ZARR to EOProduct
 - SAFE to EOProduct
- EOProduct to SAFE (only available for select Sentinel-3 L0 products)

4.3     Zarr representation of EOPF data products
#################################################

Zarr is the default format for EOPF product items. It supports
concurrent reading, processing and writing.

Zarr storage specification 2 [Zarr v3] defines how a zarr storage is
mapped to file systems or other key-value stores.

·       One array store represents one EOProduct.

·       A directory hierarchy in the array store represents the group
hierarchy of the EOProduct. Groups for each product type are defined in
section 5.

·       Variables are stored in leaf directories. Variables per product
type are defined in section 5 as well.

·       Variable attributes are stored in JSON format in zarr.json files
in leaf directories. Concrete variable attributes are defined in
section 6.

·       The data content of a variable is an array that is stored in
chunk files in directories for variables. Chunk files that only contain
fill_value can be missing. The zarr.json also cotains the array
parameters like shape, chunks, dtype, fill_value.

·       EOProduct attributes are stored in the zarr.json file in JSON format
in the root directory of the array store.

·       Consolidated metadata are stored in the zarr.json file in the
root directory of the array store. STAC attributes and product type
specific attributes are defined in section 7.

The following tree shows an example of an OLCI L1B product in zarr format.

::

   $ tree S03OLCEFR_20200101T101517_00179_A0053_S8F1.zarr
   ├── zarr.json
   ├── measurements
   │   ├── zarr.json
   │   ├── image
   │   │   ├── zarr.json
   │   │   ├── oa01_radiance
   │   │   ├── oa02_radiance
   │   │   ├── oa03_radiance
   │   │   ├── ...
   │   │   ├── oa20_radiance
   │   │   └── oa21_radiance
   │   └── orphans
   │       ├── zarr.json
   │       ├── orphan_01_radiance
   │       ├── orphan_02_radiance
   │       ├── ...
   │       └── orphan_21_radiance
   ├── quality
   │    └── zarr.json
   │    └── quality_flags
   └── conditions
       ├── zarr.json
       ├── geometry
       │   ├── zarr.json
       │   ├── oaa
       │   ├── oza
       │   ├── saa
       │   └── sza
       ├── meteo
       │   ├── zarr.json
       │   ├── atmospheric_temperature_profile
       │   ├── horizontal_wind
       │   ├── humidity
       │   ├── reference_pressure_level
       │   ├── sea_level_pressure
       │   ├── total_columnar_water_vapour
       │   └── total_ozone
       └── instrument
           ├── zarr.json
           ├── frame_offset
           ├── fwhm
           ├── relative_spectral_covariance
           └── solar_flux

Figure 4-3: Directory structure of a Sentinel-3 OLCI Level 1B product in
zarr format with the group hierarchy and leaf directories for variables.
It is a standard zarr structure.

·       The name of the directory is <product-name>.zarr as defined in
section 3.2, e.g. S03OLCEFR_20200101T101517_00179_A0053_S8F1.zarr

·       The top-level subdirectories are the EOPF groups measurements,
quality, and conditions. Leaf directories are
variables. In-between there may be sub-groups.

·       Variable directories also contain the data chunk files for
subsets of the array. They contain the compressed subset of the array at the respective chunk
tile position. Data files are missing if all content is fill_value.
For two-dimensional (n rows, m columns) arrays, the files are named

<n>.<m>  (0.0, 0.1, 0.2, 1.0, 1.1, ...)

The zarr format can store any EOProduct structure.

The default compressor for zarr format used in eopf-cpm is

If you do not setup any particular encoding (compression), then CPM will use zarr default (zstd level 0)
If you do setup an encoding for some variables (set_vars) but not for others (unset_vars)
- variables under set_vars you will be encoded with the user defined encoding
- variables under unset_vars will be encoded with CPM default (zstd level 3)

If stored in a zip file, the zip file is named

S03OLCEFR_20200101T101517_00179_A0053_T8F1.zarr.zip

The zip file should be uncompressed for cloud access and contain the zarr files.

The zip file store can be downloaded/transferred as a single file, and
it can be read with the EOPF software without unpacking action.
However, for S3 storage, it is preferred to keep the zarr folder as it is.
Then the full zarr folder can be retrieved with the following command:

.. code-block:: bash

   s3cmd get –recursive product.zarr


4.4     SAFE representation of EOPF data products and its restrictions
######################################################################

The SAFE structure consists of a directory tree of data files and
metadata files in different formats [SAFE-S1][SAFE-S2][SAFE-S3]. It
contains one XFDU manifest XML file. Figure 4‑7 shows an example of the
directory structure and files of a legacy Sentinel-2 MSI L1C product
item.

::

   $ tree S2A_MSIL1C_20220207T101201_N0400_R022_T33UUA_20220207T122038.SAFE
   ├── AUX_DATA
   ├── DATASTRIP
   │   └── DS_VGS2_20220207T122038_S20220207T101202
   │       ├── MTD_DS.xml
   │       └── QI_DATA
   │           ├── FORMAT_CORRECTNESS.xml
   │           ├── GENERAL_QUALITY.xml
   │           ├── GEOMETRIC_QUALITY.xml
   │           ├── RADIOMETRIC_QUALITY.xml
   │           └── SENSOR_QUALITY.xml
   ├── GRANULE
   │   └── L1C_T33UUA_A034625_20220207T101202
   │       ├── AUX_DATA
   │       │   ├── AUX_CAMSFO
   │       │   ├── AUX_CAMSFO.923a8.idx
   │       │   ├── AUX_ECMWFT
   │       │   └── AUX_ECMWFT.923a8.idx
   │       ├── IMG_DATA
   │       │   ├── T33UUA_20220207T101201_B01.jp2
   │       │   ├── T33UUA_20220207T101201_B02.jp2
   │       │   ├── T33UUA_20220207T101201_B03.jp2
   │       │   ├── ...
   │       │   ├── T33UUA_20220207T101201_B12.jp2
   │       │   ├── T33UUA_20220207T101201_B8A.jp2
   │       │   └── T33UUA_20220207T101201_TCI.jp2
   │       ├── MTD_TL.xml
   │       └── QI_DATA
   │           ├── FORMAT_CORRECTNESS.xml
   │           ├── GENERAL_QUALITY.xml
   │           ├── GEOMETRIC_QUALITY.xml
   │           ├── MSK_CLASSI_B00.jp2
   │           ├── MSK_DETFOO_B01.jp2
   │           ├── MSK_DETFOO_B02.jp2
   │           ├── ...
   │           ├── MSK_DETFOO_B12.jp2
   │           ├── MSK_DETFOO_B8A.jp2
   │           ├── MSK_QUALIT_B01.jp2
   │           ├── MSK_QUALIT_B02.jp2
   │           ├── MSK\_...
   │           ├── MSK_QUALIT_B12.jp2
   │           ├── MSK_QUALIT_B8A.jp2
   │           ├── SENSOR_QUALITY.xml
   │           └── T33UUA_20220207T101201_PVI.jp2
   ├── HTML
   │   ├── banner_1.png
   │   ├── banner_2.png
   │   ├── banner_3.png
   │   ├── star_bg.jpg
   │   └── UserProduct_index.html
   ├── INSPIRE.xml
   ├── manifest.safe
   ├── MTD_MSIL1C.xml
   ├── rep_info
   │   └── S2_User_Product_Level-1C_Metadata.xsd
   └── S2A_MSIL1C_20220207T101201_N0400_R022_T33UUA_20220207T122038-ql.jpg

Figure 4‑4: SAFE directory structure and files of a legacy Sentinel-2
MSI L1C product item

·       For Sentinel-2 (the example above) there are

o   JPEG2000-formatted image data files and several masks

o   GRIB-formatted meteorological auxiliary data

o   different XML files with metadata in addition to the XFDU manifest,
among them MTD_MSIL1C.xml, MTD_TL.xml, MTD_DS.xml, INSPIRE.xml, and
several XML files with quality summary information on datastrip and
tile level.

o   a “true colour” image in JPEG2000 and a quicklook image in jpg

o   HTML pages with quality summary information

o   An XSL schema file

·       For all Sentinel-3 product types there are in a flat directory

o   NCDF files, each one grouping several variables

o   the XFDU manifest

·       For Sentinel-1 Level 1 there are in a directory structure

o   measurement GeoTIFF files

o   XML files with larger amounts of data called annotation and
calibration (conditions in EOPF groups)

o   XSL schema that describe the data format

o   the XFDU manifest.

·       For Sentinel-1 Level 2 there are in a directory structure

o   NCDF files with variables

o   an XFDU manifest

o   an HTML file with references to all files and a KML file with
footprints

o   a PDF with the AMALFI report

o   some XSL schema

When converting from legacy SAFE to EOPF, the information that fits into
the EOPF schema of the product item representation is preserved while
other information is dropped. When such an EOPF product or any new EOPF
product is converted back from EOPF to SAFE, the preserved information
can be reconstructed while other information cannot. Some XML files can
partially be reconstructed from templates that are filled with the
metadata preserved, but it remains incomplete. Some files like XSL
schema are constant for a certain version of the SAFE format of the
respective product type and can be provided as constant items without
storing them in individual EOPF product items. The following table
describes what is preserved and can be reconstructed and what is
partially filled or dropped.


Table 4‑4: Preserved and dropped information for EOPF conversion from
and to SAFE format

.. list-table:: EOPF conversion from and to SAFE format
   :widths: 20 20 20
   :header-rows: 1

   * - SAFE format
     - Mapping json
     - EOPF structure element
   * - Variable data in JPEG2000 file
     - preserved and reconstructed
     - variable
   * - Spatial reference in JPEG2000 file
     - preserved and reconstructed
     - metadata
   * - Variable data in GeoTIFF file
     - preserved and reconstructed
     - variable
   * - GCP in GeoTIFF file
     - preserved and reconstructed
     - variable
   * - Variable data in NCDF file
     - preserved and reconstructed
     - variable
   * - Dimension name in NCDF file
     - preserved unless modified by mapping, reconstructed
     - dimension name of variable
   * - Variable attribute in NCDF file
     - preserved if CF attribute (see section 6.4)
     - variable attribute
   * - Global attribute in NCDF file
     - dropped or preserved, not reconstructed
     - metadata
   * - Variable data in GRIB file
     - preserved, not reconstructed
     - variable
   * - Gridded data in XML file
     - converted to array, reconstructed
     - variable
   * - Structured elements and attributes in XML file
     - dropped or preserved, extracted with XPath expression, reconstructed with XML template
     - metadata
   * - XFDU manifest
     - same as previous
     - metadata
   * - true-colour image or quicklook
     - dropped (see section 4.8)    
     - none
   * - HTML page
     - dropped
     - none
   * - XML schema
     - kept with the conversion software
     - none
   * - Directory and file names of the SAFE directory tree
     - dropped but reconstructed with default constant names
     - none


 
Converting legacy SAFE-formatted products to one of the EOPF formats always
involves the representation of the EOPF product in memory. Conversion is
reading from an input format and writing to an output format. Note that
neither the conversion from SAFE to EOPF preserves all information, nor
does the conversion from arbitrary EOPF products to SAFE necessarily
preserve all information. For example, metadata attributes generated by
some legacy Sentinel processor may be stored in EOPF but not covered by the
mapping into XML structures of the respective SAFE format of the product
type. Such metadata get lost in the backward conversion. It is
expected that all information, not mentioned explicitly in the table
above, converted from SAFE and preserved, is also preserved when
converting back to SAFE.

The conversion from SAFE to an external format of EOProduct like ZARR
always uses an in-memory representation of EOProduct as intermediate
state. As a consequence, SAFE may be used as input format for processing
as well, without the need to convert before.
SAFE is not produced by the new nominal processors, only ZARR,
but SAFE can still be used as input.

There are a few products with more specific conversion rules.

4.4.1     Specific rules for Sentinel-1 Level-2 OCN products
************************************************************

Compared to Sentinel-1 OCN products in legacy SAFE format, ten variables
are discarded and not provided anymore in the EOPF structure:

·       Five of them correspond to gridding of OSW and RVL native
measurement on OWI grid. This can be achieved by post-processing of the
product using the proper gridding method instead.

·       The other five have never been filled by the IPF. They had been
included in the product in anticipation of future developments not
considered relevant anymore.

Table 4-4-1: Discarded variables in Sentinel-1 OCN products

.. list-table:: Discarded legacy variables in EOPF S1 OCN
   :widths: 10 40

   * - float
     - owiRadVel(owiAzSize, owiRaSize)
   * - float
     - owiHs(oswAzSize, oswRaSize, oswPartitions)
   * - float
     - owiWl(oswAzSize, oswRaSize, oswPartitions)
   * - float
     - owiDirmet(oswAzSize, oswRaSize, oswPartitions)
   * - float
     - owiWindSeaHs(oswAzSize, oswRaSize)
   * - float
     - oswEllipsLength(oswAzSize, oswRaSize, oswPartitions)
   * - float
     - oswEllipsLengthStdDev(oswAzSize, oswRaSize, oswPartitions)
   * - float
     - oswEllipsWidth(oswAzSize, oswRaSize, oswPartitions)
   * - float
     - oswEllipsWidthStdDev(oswAzSize, oswRaSize, oswPartitions)
   * - float
     - oswGroupDir(oswAzSize, oswRaSize, oswPartitions)

\

4.4.2     Specific rules for Sentinel-2 Level-1C products
*********************************************************

Compared to Sentinel-2 L1C products in legacy SAFE format, some
information is discarded in the EOPF:
the downlink station, the downlink orbit number, the downlink time, the
archiving time.

When the EOPF L1C product is converted back to SAFE, the following folders are
missing: AUX_DATA, HTML, rep_info, DATASTRIP, GRANULE/../AUX_DATA

When the EOPF L1C product is converted back to SAFE, the following files are
missing:

::

    - INSPIRE.xml
    - MTD_MSIL1C.xml
    - GRANULE/.../MTD_TL.xml
    - GRANULE/…/IMG_DATA/…TCI.jp2 (see section 4.8)
    - GRANULE/…/QI_DATA/FORMAT_CORRECTNESS.xml
    - GRANULE/…/QI_DATA/GENERAL_QUALITY.xml
    - GRANULE/…/QI_DATA/GEOMETRIC_QUALITY.xml
    - GRANULE/…/QI_DATA/SENSOR_QUALITY.xml

All these restrictions should be true for the other L1 and L2 product types.
This is to be confirmed in the coming months.

4.5     Options for quicklooks
##############################

In the current data model, quicklooks are dropped in favour of functions
within the eopf-cpm software that can generate quicklooks easily from the
main data of an EOPF product. On the other hand, there currently is no
product type-specific configuration for the generation of “good”
quicklooks for each type as it partially is contained in the existing
IPFs. There are two options to improve this:

·       Either add product type-specific configurations to the eopf-cpm
software to generate “good” quicklooks, e.g. by selecting suitable band
combinations.

·       Or add an option to add quicklook files to the storage format of
EOPF.

One problem with the second option is that it is not straightforward to
add quicklook JPEG files to some of the file formats: ZARR does not
provide a location to store JPEG files. It only
stores plain compressed binary data files for array data, and JSON files
with attributes.
The single file NCDF format would no longer be a single file
format if each NCDF file would be accompanied by a JPEG file.
The other two formats of COG and SAFE are directories with
heterogeneous content. SAFE contains quicklooks for several product
types already. To the directory of COG files, a quicklook can be added.

For ZARR, it would be an extension to add a JPEG file. Common ZARR
software would not be able to consider it as part of the ZARR structure.
For the single file NCDF, the JPEG quicklook could use the
product name with extension .jpg as file name to emphasize that they
both are part of the same product. Copy would be more cumbersome, though.

A later version of the product format may revisit the quicklook question.

4.6     EOContainer
###################

The concept of EOContainer is just a packaging function of multiple EOProducts and generally, there is no type and no mapping model for EOContainer in the CPM library. However, there are a few exceptions. For example, the Sentinel-1 level-2 product type S01SXXOCN defines an EOCOntainer in its mapping model, with 3 EOProducts inside (S01SXXOWI, S01SXXOSW and S01SXXRVL).

When adding or removing an EOProduct in an EOContainer, the assets and the name of the EOContainer can change. This makes the EOContainer difficult to manage because it is highly dependent on the context of usage. Therefore, EOContainers are in the responsibility of the ones creating or modifying them, as they know the context and what they want to put in them and how to name them. The CPM support is only about core functionalities, in this case the ability to stack several EOProducts together; everything else is context dependent and not part of the core functionalities. Hence, whether a EOContainer is STAC compliant or not is for the user to decide, enforce and check.

The EOContainer is a ZARR wrapper of several EOProducts,
with STAC and specific metadata in JSON at top level.

The EOContainer name uses the same naming convention as EOProduct:
MMMSSSCCC_YYYYMMDDTHHMMSS_UUUUU_PRRRR_XVVV[_Z*]
where Z* is mission-specific.

In the following text, the character "X" is used for the sake of reading clarity,
however, in the real file names, "X" is "_".

If all EOProducts in the EOContainer have the same product type then the EOContainer name has this product type.

If the EOProducts in the EOContainer have mixed processing levels then the processing level is replaced with XXX: e.g. S01SIWXXX

If the EOProducts in the EOContainer have mixed instruments then the instrument is replaced with XXX: e.g. S01XXXSLC

If the EOProducts in the EOContainer have mixed missions then the product type is SXXXXXXXX.

The start datetime is the one of the earliest EOProduct in the EOContainer.

The duration is the total one of all EOProducts in the EOContainer (max is 9999s).

If the EOProducts in the EOContainer have mixed platform units then the platform unit is X.

If the EOProducts in the EOContainer have mixed relative orbits then the orbit is XXX.

If the EOProducts in the EOContainer have mixed timeline tags then the tag is X.


The EOContainer contains at least the following STAC Item elements in discovery_metadata:

-	eopf:datastrip_id for Sentinel-2 and eopf:datatake_id for Sentinel-1

-	Links: list of relative paths of all EOProducts inside the EOContainer

The other_metadata part should at least provide eopf_category = eocontainer or eoproduct (if missing, it is an EOProduct by default).

**Examples of EOContainer:**

- Sentinel-1 Level-1 GRD EOContainer including both polarisations HH and HV (of the same product:type): S01SEWGRD_20240201T164915_00025_A0146_S01A_5464A_DH.zarr

- Sentinel-1 Level-0 EOContainer for several IW burst EOProducts (of the same product:type): S01SIWRAW_20220406T130116_00032_A0056_T4D6_5025C_HH.zarr

- Sentinel-2 Level-2A EOContainer for several UTM zone EOProducts (of the same product:type):
  S02MSIL2A_20240503T120923_00185_A0122_T90B.zarr







 
