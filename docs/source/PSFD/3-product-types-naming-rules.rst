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

Sentinel product type identifiers are built using a schema

 

MMMSSSCCC  (mission, sensor, code)

with

MMM three characters for the mission, S01, S02, S03, etc

SSS three characters for sensor and – where necessary – sensor mode

CCC three characters for a processing code

Example:

            \ S01SEWSLC

with

S01 mission Sentinel-1

SEW sensor S(AR), mode EW

SLC processing code

Legacy Sentinel product type names had a different length and were
padded by underscores. For the new names, this has been changed in favour
of shorter type names because in most cases a small part of the legacy
name is sufficient to identify the type. A shorter name, e.g. SLC, has
been used when talking about a type anyway. This is now reflected in the
shorter type names, with the decision to start with an S to distinguish
Sentinel products from products of other missions, to include the mode
where helpful, and to use a common length for harmonization. The platform
(A, B, …) is not considered part of the type as
the data structure of different platforms is identical.
The platform is part of the file name defined in subsection 3.2, though.



 

Table 3‑1: EOPF Sentinel Product Types

.. list-table:: Sentinel Product Types
   :widths: 15 10 20 20 15
   :header-rows: 1

   * - Product type
     - Sensor
     - Acquisition mode
     - Processing code
     - Legacy type
   * - S01SIWRAW
     - SAR
     - IW
     - RAW
     - IW_RAW__0S
   * - S01SEWRAW
     - SAR
     - EW
     - RAW
     - EW_RAW__0S
   * - S01SSMRAW
     - SAR
     - SM
     - RAW
     - S[1..6]_RAW__0S
   * - S01SWVRAW
     - SAR
     - WV
     - RAW
     - WV_RAW__0S
   * - S01SIWANC
     - SAR Annotations+Noise+Calibration
     - IW
     - ANC
     - IW_RAW__0A
       IW_RAW__0N
       IW_RAW__0C
   * - S01SEWANC
     - SAR Annotations+Noise+Calibration
     - EW
     - ANC
     - EW_RAW__0A
       EW_RAW__0N
       EW_RAW__0C
   * - S01SSMANC
     - SAR Annotations+Noise+Calibration
     - SM
     - ANC
     - S[1..6]_RAW__0A
       S[1..6]_RAW__0N
       S[1..6]_RAW__0C
   * - S01SWVANC
     - SAR Annotations+Noise+Calibration
     - WV
     - ANC
     - WV_RAW__0A
       WV_RAW__0N
       WV_RAW__0C
   * - S01SEWGRD
     - SAR + Annotations
     - EW
     - GRD
     - EW_GRDH_1S
       EW_GRDH_1A
       EW_GRDM_1S
       EW_GRDM_1A
   * - S01SIWGRD
     - SAR + Annotations
     - IW
     - GRD
     - IW_GRDH_1S
       IW_GRDH_1A
       IW_GRDM_1S
       IW_GRDM_1A
   * - S01SSMGRD
     - SAR + Annotations
     - SM
     - GRD
     - S[1..6]_GRDF_1S
       S[1..6]_GRDF_1A
       S[1..6]_GRDH_1S
       S[1..6]_GRDH_1A
       S[1..6]_GRDM_1S
       S[1..6]_GRDM_1A
   * - S01SWVGRD
     - SAR + Annotations
     - WV
     - GRD
     - WV_GRDM_1S
       WV_GRDM_1A
   * - S01SEWOCN
     - SAR + Annotations
     - EW
     - OCN
     - EW_OCN__2S
       EW_OCN__2A
   * - S01SIWOCN
     - SAR + Annotations
     - IW
     - OCN
     - IW_OCN__2S
       IW_OCN__2A
   * - S01SSMOCN
     - SAR + Annotations
     - SM
     - OCN
     - S[1..6]_OCN__2S
       S[1..6]_OCN__2A
   * - S01SWVOCN
     - SAR + Annotations
     - WV
     - OCN
     - WV_OCN__2S
       WV_OCN__2A
   * - S01SEWSLC
     - SAR + Annotations
     - EW
     - SLC
     - EW_SLC__1S
       EW_SLC__1A
   * - S01SIWSLC
     - SAR + Annotations
     - IW
     - SLC
     - IW_SLC__1S
       IW_SLC__1A
   * - S01SSMSLC
     - SAR + Annotations
     - SM
     - SLC
     - S[1..6]_SLC__1S
       S[1..6]_SLC__1A
   * - S01SWVSLC
     - SAR + Annotations
     - WV
     - SLC
     - WV_SLC__1S
       WV_SLC__1A
   * - S01SRFRAW
     - SAR
     - RF
     - RAW
     - RF_RAW__0S
   * - S01SENRAW
     - SAR
     - EN
     - RAW
     - EN_RAW__0S
   * - S01SANRAW
     - SAR
     - AN
     - RAW
     - N[1..6]_RAW__0S
   * - S01SZMRAW
     - SAR
     - ZM
     - RAW
     - Z[1..6]_RAW__0S
   * - S01SZIRAW
     - SAR
     - ZI
     - RAW
     - ZI_RAW__0S
   * - S01SZERAW
     - SAR
     - ZE
     - RAW
     - ZE_RAW__0S
   * - S01SZWRAW
     - SAR
     - ZW
     - RAW
     - ZW_RAW__0S
   * - S01S__OBS
     - SAR
     -
     - OBS
     - ___OBS__SS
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
     - AI_RAW__0\_
   * - S02MSIL0\_
     - MSI
     -
     - L0
     - MSI_L0__DS
       MSI_L0__GR
   * - S02MSIL1A
     - MSI
     -
     - L1A
     - MSI_L1A_DS
       MSI_L1A_GR
   * - S02MSIL1B
     - MSI
     -
     - L1B
     - MSI_L1B_DS
       MSI_L1B_GR
   * - S02MSIL1C
     - MSI
     -
     - L1C
     - MSI_L1C_DS
       MSI_L1C_TL
       MSI_L1C_TC
   * - S02MSIL2A
     - MSI
     -
     - L2A
     - MSI_L2A_DS
       MSI_L2A_TL
       MSI_L2A_TC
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
   * - S02HKMRAW
     - HKTM
     -
     - RAW
     - PRD\_HKTM\_\_
   * - S02SADL0\_
     - SAD
     -
     - L0
     - AUX\_SADATA
   * - S03DORDOP
     - DOR
     -
     - DOP
     - DO\_0_DOP__G
       DO\_0_DOP__\_
   * - S03DORNAV
     - DOR
     -
     - NAV
     - DO\_0_NAV\_\_G
       DO\_0_NAV\_\_\_
   * - S03GNSL0\_
     - GNSS
     -
     - L0
     - GN\_0\_GNS\_\_G
       GN_0_GNS\_\_\_
   * - S03SRAL0\_
     - SRAL
     -
     - L0 observation
     - SR\_0\_SRA_\_\_
       SR\_0\_SRA\_\_G
   * - S03SRAL0C
     - SRAL
     -
     - L0 calibration
     - SR\_0_CAL\_\_\_
       SR\_0\_CAL\_\_G
   * - S03SRAL1A
     - SRAL
     -
     - L1A
     - SR\_1_SRA\_A\_
   * - S03SRAL1B
     - SRAL
     -
     - L1B
     - SR\_1\_SRA\_BS
   * - S03SRAL1R
     - SRAL
     -
     - Echos parameters
     - SR\_1\_LAN\_RD
   * - S03ALTL2H
     - SRAL
     -
     - Hydrology
     - SR\_2\_LAN\_HY
   * - S03ALTL2L
     - SRAL
     -
     - Land Ice
     - SR\_2\_LAN\_LI
   * - S03ALTL2S
     - SRAL
     -
     - Sea Ice
     - SR\_2\_LAN\_SI
   * - S03SRACAL
     - SRAL
     -
     - CAL1/CAL2
     - SR\_1\_CAL\_\_\_
   * - S03MWRL0\_
     - MWR
     -
     - L0
     - MW_0_MWR\_\_\_
       MW\_0\_MWR\_\_G
   * - S03MWRL1\_
     - MWR
     -
     - L1
     - MW\_1_MWR\_\_\_
   * - S03MWRCAL
     - MWR
     -
     - CAL
     - MW\_1_CAL__\_
   * - S03OLCCR0
     - OLCI
     -
     - L0 CR0 calibration
     - OL\_0\_CR0\_\_G
       OL\_0\_CR0\_\_\_
   * - S03OLCCR1
     - OLCI
     -
     - L0 CR1 calibration
     - OL\_0\_CR1\_\_G
       OL\_0\_CR1\_\_\_
   * - S03OLCL0\_
     - OLCI
     -
     - L0 observation
     - OL\_0\_EFR\_\_\_
       OL\_0\_EFR\_\_G
   * - S03OLCEFR
     - OLCI
     -
     - EFR
     - OL\_1\_EFR_\_\_
   * - S03OLCERR
     - OLCI
     -
     - ERR
     - OL\_1\_ERR\_\_\_
   * - S03OLCRAC
     - OLCI
     -
     - RAC
     - OL\_1\_RAC__\_
   * - S03OLCSPC
     - OLCI
     -
     - SPC
     - OL\_1\_SPC\_\_\_
   * - S03OLCLFR
     - OLCI
     -
     - LFR
     - OL\_2\_LFR\_\_\_
   * - S03OLCLRR
     - OLCI
     -
     - LRR
     - OL\_2\_LRR\_\_\_
   * - S03SLSL0\_
     - SLSTR
     -
     - L0
     - SL\_0\_SLT\_\_\_
       SL_0_SLT__G
   * - S03SLSRBT
     - SLSTR
     -
     - RBT
     - SL\_1\_RBT\_\_\_
   * - S03SLSLST
     - SLSTR
     -
     - LST
     - SL\_2\_LST\_\_\_
   * - S03SLSFRP
     - SLSTR
     -
     - FRP
     - SL\_2\_FRP\_\_\_
   * - S03SYNSDR
     - SYNERGY
     -
     - L2
     - SY\_2\_SYN\_\_\_
   * - S03SYNMIS
     - SYNERGY
     -
     - L1
     - SY\_1\_MISR\_\_
   * - S03SYNAOD
     - SYNERGY
     -
     - L2
     - SY\_2\_AOD\_\_\_
   * - S03SYNVGT
     - SYNERGY
     -
     - L2
     - SY\_2\_VGP\_\_\_
   * - S03SYNVGK
     - SYNERGY
     -
     - L2
     - SY\_2\_VGK\_\_\_
   * - S03SYNV01
     - SYNERGY
     -
     - L2
     - SY\_2\_VG1\_\_\_
   * - S03SYNV10
     - SYNERGY
     -
     - L2
     - SY\_2\_V10\_\_\_
   * - S03HKML0\_
     - HKTM
     -
     - L0
     - TM\_0\_HKM\_\_\_
       TM\_0\_HKM\_\_G
   * - S03HKMRAW
     - HKTM
     -
     - RAW
     - TM\_0\_HKM\_\_\_
       TM\_0\_HKM\_\_G
   * - S03HKM2L0
     - HKTM
     -
     - 2L0
     - TM\_0\_HKM2\_\_
       TM\_0\_HKM2\_G
   * - S03NATL0\_
     - NAVATT
     -
     - L0
     - TM\_0\_NAT\_\_\_
       TM\_0\_NAT\_\_G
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

Sentinel product (file) names are built using a schema:

MMMSSSCCC_YYYYMMDDTHHMMSS_UUUUU_PRRRR_XVVV[\_Z\*]

(type, time, duration, platform and relative orbit, aux level and quasi-unique identification,
type-specific part)

with

MMMSSSCCC 9 characters product type

YYYYMMDDTHHMMSS acquisition start time (time of first instrumental
measurement without milliseconds and microseconds) in ISO 8601 format

UUUUU acquisition duration in seconds, 00000..99999 (99999 is used when the duration is more than 99999s)

P platform, A, B, C, …

RRRR relative orbit number or pass/track number for MWR&SRAL, 0000..9999

X auxiliary data consolidation level, T (forecasT), \_ (short-term) or
S (analysiS); S and T are used instead of A and F to distinguish them
from the hexadecimal number and from the platform identifier. This field
is based on the ``product:timeliness_category`` metadata.

* ``product:timeliness_category`` in ``NR``, ``NRT``, ``NRT-3h``,
  ``FTD-6h``  <==>  X = ``T``
* ``product:timeliness_category`` in ``ST``, ``24H``, ``STC``,
  ``Fast-24h``, ``AL``  <==>  X = ``_``
* ``product:timeliness_category`` in ``NTC``, ``NT``  <==>  X = ``S``

For product types where the auxiliary data quality level is not applicable, X is ‘\_’.

VVV quasi-unique hexadecimal number (0..9,A..F), like a CRC checksum
(to avoid overwriting files in case of reprocessing action)

Z\* type-specific name extension, e.g. :

* 5 characters ZZZZZ data take hexadecimal identifier for Sentinel-1
* 2 characters ZZ polarization for Sentinel-1, DV (dual
  polarization VV-VH), DH (dual polarization HH-HV), SH (single
  polarization HH), SV (single polarization VV), HH (if HH component is
  extracted), VV (if VV component is extracted), separated by \_ from
  datatake ID
* 5 characters ZZZZZ MGRS granule identifier or 3 characters ZZZ
  UTM zone identifier for Sentinel-2
* 3 digits ZZZ processing baseline for SRAL and MSI products

These extensions are rather free and are not yet defined for the nominal production.

Example:

S01SEWOCN_20210926T090903_00064_B0175_S28C_5464A_SV

with

S01SEWOCN type name

20210926T090903 acquisition start time in UTC

00064 duration of 64 seconds

B platform Sentinel-1 B, 0175 relative orbit 175

S analysis level of consolidated auxiliary data, 28C quasi-unique number

5464A datatake identifier (possible extension field for Sentinel-1)

SV polarisation (possible extension field for Sentinel-1)

Legacy file names had more fields. Start and stop times have been replaced
by the shorter start and duration. Processing time has been dropped in
favour of a shorter quasi-unique number. Cycle and frame (where
applicable) has been dropped. Product generation centre has been
dropped. A catalogue and STAC metadata inspection can be used to find this
information.

File names are built from the product name by adding an extension:

- <product_name>.zarr : a directory in zarr format
- <product_name>.nc : a single-file NetCDF
- <product_name>.cog : a directory with COG TIFF files
- <product_name>.safe : a directory in SAFE format
- <product_name>.zarr.zip : a ZIP file containing a zarr directory
- <product_name>.cog.zip : a ZIP file containing a COG directory

Details of these formats are defined in section 4.


Examples of product names:

- ``S01SEWOCN_20210926T090903_00064_B0175_S28C_5464A_SV``
- ``S01SEWGRD_20210926T090903_00064_B0175_S4A9_5464B_DH``
- ``S02MSIL1C_20190313T123122_00028_A0015_T7F0_35VPH``
- ``S03ALTL2H_20230121T070448_03029_B0075_T1EC_004``
- ``S03OLCEFR_20220119T092920_00180_B0061_S34C``
- ``S03SLSRBT_20220512T023357_00180_A0085_S852``

Examples of EOPF products are available on
\ https://dpr-common.s3.sbg.io.cloud.ovh.net/index.html\

Intermediate products are products optionally generated during the processing chain,
but not officially distributed.
The naming convention of these products is the same as for the user products.

- Sentinel-1 SAR Level-1 intermediate types are : S01SEWGR2 and S01SIWSL2.
- Sentinel-1 SAR Level-0 intermediate types are : S01SARISP and S01HKMISP.
- Sentinel-1 AIS Level-0 intermediate type is : S01AISISP
- Sentinel-1 GPS Level-0 intermediate type is : S01GPSISP
- Sentinel-2 MSI Level-0 intermediate types are : S02MSIISP, S02HKMISP, S02SADISP.
- Sentinel-3 OLCI Level-0 intermediate type is : S03OLCISP
- Sentinel-3 SLSTR Level-0 intermediate type is : S03SLSISP
- Sentinel-3 SRAL Level-0 intermediate type is : S03SRAISP
- Sentinel-3 MWR Level-0 intermediate type is : S03MWRISP
- Sentinel-3 DORIS Level-0 intermediate type is : S03DORISP
- Sentinel-3 GNSS Level-0 intermediate type is : S03GNSISP
- Sentinel-3 NAVATT Level-0 intermediate type is : S03NATISP

Intermediate products are not Auxiliary Data Files (ADF).
Intermediate products are generated by the processing chain, while ADF come from external sources.
