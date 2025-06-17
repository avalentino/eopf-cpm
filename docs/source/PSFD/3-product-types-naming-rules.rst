.. _psfd_naming:


***********************************************
3      EOPF product types and file naming rules
***********************************************

This section defines EOPF product types and the EOPF file name
convention.

Product types distinguish between data product items of different
structure in the sense of having different variables. Example: There are
variables for radiances of 21 bands in a Sentinel-3 OLCI Level-1
product, while there are variables for 13 reflectance bands of different
resolutions in a Sentinel-2 MSI Level-1 product. These are two different
types. Within a product type, the product items of the type share having
the same variables and the same attributes. The definition of their
structures is the subject of sections 5 and 7. The product items of a
type usually have different measurement data values and attribute values
but represented in the same structure. Sentinel product types are
defined in subsection 3.1.

Product (file) names of EOPF products are formatted as a logical
identifier made up of different fields. The identifier shall be unique
in the sense that two different product items shall have different
names. Most of the fields are common for different product types to
harmonize Sentinel file names and make them easy to recognize. The
logical identifier helps to find out which product is identified, but it
is not intended to replace the function of a catalogue to find products
with certain features. Discovery metadata, useful for catalogues, are
defined in section 7. Sentinel product names are defined in subsection
3.2.

3.1     EOPF Sentinel Product Type Definition
#############################################

Sentinel product type identifiers are build using a schema

 

MMMSSSCCC  (mission, sensor, code)

with

MMM two characters for the mission, S01, S02, S03, etc

SSS three characters for sensor and – where necessary – sensor mode

CCC three characters for a processing code

Example:

            \ S01SEWSLC

with

S01 mission Sentinel-1

SEW sensor S(AR), mode EW

SLC processing code

Legacy Sentinel product type names had a different length and had been
padded by underscores. For the new names, this has been changed in favour
of shorter type names because in most cases a small part of the legacy
name is sufficient to identify the type. A shorter name, e.g. SLC, has
been used when talking about a type anyway. This is now reflected in the
shorter type names, with the decision to start with an S to distinguish
Sentinel products from products of other missions, to include the mode
where helpful, and to use a common length for harmonization. This common
length has consequences for a very few types that get abbreviated (GRM
for GRD M) to fit into the three characters, in particular for GRD and SRAL
products. The platform (A, B, …) is not considered part of the type as
the data structure of different platforms is identical. Platform is part
of the file name defined in subsection 3.2, though.

 

For now, the supported product types are italic in the following table:

 

Table 3‑1: EOPF Sentinel Product Types

.. list-table:: Sentinel Product Types
   :widths: 15 10 20 20 15
   :header-rows: 1

   * - Product type
     - Sensor
     - Acquisition mode
     - Processing code
     - Legacy type
   * - *S01SIWRAW*
     - SAR
     - IW
     - RAW
     - IW_RAW__0S
   * - *S01SEWRAW*
     - SAR
     - EW
     - RAW
     - EW_RAW__0S
   * - *S01SSMRAW*
     - SAR
     - SM
     - RAW
     - SM_RAW__0S
   * - *S01SWVRAW*
     - SAR
     - WV
     - RAW
     - WV_RAW__0S
   * - S01AIWRAW
     - Annot.+Calib.+Noise
     - IW
     - RAW
     - IW_RAW__0A
   * - S01AEWRAW
     - Annot.+Calib.+Noise
     - EW
     - RAW
     - EW_RAW__0C
   * - S01AWVRAW
     - Annot.+Calib.+Noise
     - WV
     - RAW
     - WV_RAW__0N
   * - S01SEWGRH
     - SAR
     - EW
     - GRH
     - EW_GRDH_1S
   * - S01SIWGRH
     - SAR
     - IW
     - GRH
     - IW_GRDH_1S
   * - *S01SIWOCN*
     - SAR
     - IW
     - OCN
     - IW_OCN__2S
   * - *S01SSMOCN*
     - SAR
     - SM
     - OCN
     - SM_OCN__2S
   * - S01SEWGRM
     - SAR
     - EW
     - GRM
     - EW_GRDM_1S
   * - S01SIWGRM
     - SAR
     - IW
     - GRM
     - IW_GRDM_1S
   * - S01SEWSLC
     - SAR
     - EW
     - SLC
     - EW_SLC__1S
   * - S01SIWSLC
     - SAR
     - IW
     - SLC
     - IW_SLC__1S
   * - S01SWVOCN
     - SAR
     - WV
     - OCN
     - WV_OCN__2S
   * - S01GPSRAW
     - GPS
     -
     - RAW
     - GP_RAW__0\_
   * - S01HKMRAW
     - HKTM
     -
     - RAW
     - HK_RAW__0\_
   * - S01AISRAW
     - AIS
     -
     - RAW
     -
   * - *S02MSIL0\_*
     - MSI
     -
     - L0
     - MSI_L0__DS
   * - S02MSIL1A
     - MSI
     -
     - L1A
     - MSI_L1A_DS
   * - S02MSIL1B
     - MSI
     -
     - L1B
     - MSI_L1B_DS
   * - *S02MSIL1C*
     - MSI
     -
     - L1C
     - MSI_L1C_DS
   * - *S02MSIL2A*
     - MSI
     -
     - L2A
     - MSI_L2A_DS
   * - S02MSISCA
     - MSI
     - ABSR
     - Sun Calibration
     -
   * - S02MSIDCA
     - MSI
     - DASC
     - Dark Calibration
     -
   * - S03ALTL0\_
     - SRAL
     -
     - L0
     - SR_0_SRA___
   * - S03AHRL1A
     - SRAL
     - HR
     - L1A
     - SR_1_SRA_A\_
   * - S03AHRL1B
     - SRAL
     - HR
     - L1B
     - SR_1_SRA_BS
   * - S03AHRL2H
     - SRAL
     - HR
     - Hydrology
     - SR_2_LAN_HY
   * - S03ALRL1A
     - SRAL
     - LR
     - L1A
     - SR_1_SRA_A\_
   * - S03ALRL1B
     - SRAL
     - LR
     - L1B
     - SR_1_SRA_BS
   * - S03ALRL2H
     - SRAL
     - LR
     - Hydrology
     - SR_2_LAN_HY
   * - S03ALTCAL
     - SRAL
     -
     - CAL1/CAL2
     - SR_1_CAL
   * - S03MWRL0\_
     - MWR
     -
     - L0
     - MW_0_MWR
   * - S03MWRL1\_
     - MWR
     -
     - L1
     - MW_1_MWR
   * - S03MWRCAL
     - MWR
     -
     - CAL
     - MW_1_CAL
   * - *S03OLCL0\_*
     - OLCI
     -
     - L0
     - OL_0_EFR
   * - *S03OLCEFR*
     - OLCI
     -
     - EFR
     - OL_1_EFR
   * - *S03OLCERR*
     - OLCI
     -
     - ERR
     - OL_1_ERR
   * - S03OLCRAC
     - OLCI
     -
     - RAC
     - OL_1_RAC
   * - S03OLCSPC
     - OLCI
     -
     - SPC
     - OL_1_SPC
   * - *S03OLCLFR*
     - OLCI
     -
     - LFR
     - OL_2_LFR
   * - *S03OLCLRR*
     - OLCI
     -
     - LRR
     - OL_2_LRR
   * - *S03SLSL0\_*
     - SLSTR
     -
     - L0
     - SL_0_SLT
   * - *S03SLSRBT*
     - SLSTR
     -
     - RBT
     - SL_1_RBT
   * - *S03SLSLST*
     - SLSTR
     -
     - LST
     - SL_2_LST
   * - *S03SLSFRP*
     - SLSTR
     -
     - FRP
     - SL_2_FRP
   * - *S03SYNSDR*
     - SYNERGY
     -
     - L2
     - SY_2_SYN
   * - S03SYNMIS
     - SYNERGY
     -
     - L1
     - SY_1_MISR
   * - S03SYNAOD
     - SYNERGY
     -
     - L2
     - SY_2_AOD
   * - S03SYNVGT
     - SYNERGY
     -
     - L2
     - SY_2_VGT
   * - S03SYNVGK
     - SYNERGY
     -
     - L2
     - SY_2_VGK
   * - S03SYNV01
     - SYNERGY
     -
     - L2
     - SY_2_VG1
   * - S03SYNV10
     - SYNERGY
     -
     - L2
     - SY_2_V10
   * - SXXACQREP
     - XX = 01,02,03,etc
     -
     - L0 acquisition report
     - REP_PASS


This is an open list of type names that is progressively extended
by the ongoing product definition activities.

The type name definition for a sensor may be
changed in a harmonized way within the schema if there are better
proposed abbreviations.

The product type is the initial part of each Sentinel product file name
as defined in the next section.

The product type in the file name is linked to the corresponding json
mapping data structure in the eopf-cpm.

The product type is also available in the STAC discovery metadata product:type.

 

3.2     EOPF Sentinel Product Name Definition
#############################################

Sentinel product (file) names are build using a schema:

MMMSSSCCC_YYYYMMDDTHHMMSS_UUUU_PRRR_XVVV[\_Z\*]

(type, time, duration, platform and relative orbit, aux level and quasi-unique identification,
type-specific part)

with

MMMSSSCCC 9 characters product type

YYYYMMDDTHHMMSS acquisition start time (time of first instrumental
measurement without milliseconds and microseconds) in ISO 8601 format

UUUU acquisition duration in seconds, 0000..9999 (9999 is used when the duration is more than 9999s)

P platform, A, B, C, …

RRR relative orbit number or pass/track number for MWR&SRAL, 000..999

X auxiliary data consolidation level, T (forecasT) or S (analysiS),
(S and T are used instead of A and F to distinguish them from the
hexadecimal number and from the platform identifier); note that this
field is based on the product:timeline metadata.
- product:timeline = NRT  <==>  X = T
- product:timeline = STC  <==>  X = _
- product:timeline = NTC  <==>  X = S

For product types where the auxiliary data quality level is not applicable, X is‘\_’.

VVV quasi-unique hexadecimal number (0..9,A..F), like a CRC checksum
(to avoid overwriting files in case of reprocessing action)

Z\* type-specific name extension, e.g. :

·       5 characters ZZZZZ data take hexadecimal identifier for Sentinel-1

·       2 characters ZZ polarization for Sentinel-1, DV (dual
polarization VV-VH), DH (dual polarization HH-HV), SH (single
polarization HH), SV (single polarization VV), HH (if HH component is
extracted), VV (if VV component is extracted), separated by \_ from
datatake ID

·       5 characters ZZZZZ MGRS granule identifier or 3 characters ZZZ
UTM zone identifier for Sentinel-2

·       3 digits ZZZ processing baseline for SRAL and MSI products

These extensions are rather free and are not yet defined for the nominal production.

Example:

S01SEWOCN_20210926T090903_0064_B175_S28C_5464A_SV

with

S01SEWOCN type name

20210926T090903 acquisition start time in UTC

0064 duration of 64 seconds

B platform Sentinel-1 B, 175 relative orbit 175

S analysis level of consolidated auxiliary data, 28C quasi-unique number

5464A datatake identifier (possible extension field for Sentinel-1)

SV polarisation (possible extension field for Sentinel-1)

Legacy file names had more fields. Start and stop times have been replaced
by the shorter start and duration. Processing time has been dropped in
favour of a shorter quasi-unique number. Cycle and frame (where
applicable) has been dropped. Product generation centre has been
dropped. A catalogue and STAC metadata inspection can be used to find this
information.

File names are build from the product name by adding an extension:

 - <product_name>.zarr : a directory in zarr format

 - <product_name>.nc : a single-file NetCDF

 - <product_name>.cog : a directory with COG TIFF files

 - <product_name>.safe : a directory in SAFE format

 - <product_name>.zarr.zip : a ZIP file containing a zarr directory

 - <product_name>.cog.zip : a ZIP file containing a COG directory

Details of these formats are defined in section 4.


Examples of product names:

 - S01SEWOCN_20210926T090903_0064_B175_S28C_5464A_SV

 - S01SEWGRM_20210926T090903_0064_B175_S4A9_5464B_DH

 - S02MSIL1C_20190313T123122_0028_A015_T7F0_35VPH

 - S03AHRL1A_20230121T070448_3029_B075_T1EC_004

 - S03OLCEFR_20220119T092920_0180_B061_S34C

 - S03SLSRBT_20220512T023357_0180_A085_S852

Examples of EOPF products are available on
\ https://eopf-public.s3.sbg.perf.cloud.ovh.net/index.html\

Intermediate products are products optionally generated during the processing chain, but not officially distributed.
The naming convention of these products is the same as for the user products.
Sentinel-1 Level-1 intermediate types are, for example, S01SEWGR2 and S01SIWSL2.
Sentinel-2 Level-0 intermediate types are, for example, S02MSIISP and S02HKMISP.
