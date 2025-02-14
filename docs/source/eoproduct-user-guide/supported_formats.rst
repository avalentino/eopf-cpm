.. _supported_formats:


Supported products formats
==========================


eopf-cpm currently supports reading (R) and/or writing a range of legacy Copernicus products thanks to
the different stores (EOSafeStore, EOZarrStore,...)

As a reminder:

- Reading a legacy product means extract information from the legacy product and create a corresponding EOProduct
  that the user can read.

- Writing means taking information of the current EOProduct and write it on local disk or  on an S3 bucket with a specific format
  (Safe, Zarr, Cog,...)

Product support status:

- 0: not supported
- 1: supported with product structure definition still under consolidation
- 2: supported with mature product structure definition

.. note::

  We only support products under the responsibility of ESA; hence, marine products are not supported as they are under the responsibility of EUMETSAT.

.. note::

   Functionalities that are not implemented but planned for the near future are marked with the sign ``(+)``

========================  =============  =============  ===============  ============  ============
Product type              EOSafeStore    EOZarrStore    EONetCDFStore    EOCogStore     Status
========================  =============  =============  ===============  ============  ============
S01SEWRAW                  R W             R W                                          0
S01SIWRAW                  R W             R W                                          0
S01SSMRAW                  R W             R W                                          0
S01SWVRAW                  R W             R W                                          0
S01SEWSLC                  R W             R W                             R(+) W(+)    0
S01SIWSLC                  R W             R W                             R(+) W(+)    0
S01SSMSLC                  R W             R W                             R(+) W(+)    0
S01SWVSLC                  R W             R W                             R(+) W(+)    0
S01SEWGRH                  R W             R W                             R(+) W(+)    0
S01SIWGRH                  R W             R W                             R(+) W(+)    0
S01SSMGRH                  R W             R W                             R(+) W(+)    0
S01SWVGRH                  R W             R W                             R(+) W(+)    0
S01SIWOCN                  R W             R W            R(+) W(+)        R(+) W(+)    0
S01SEWOCN                  R W             R W            R(+) W(+)        R(+) W(+)    0
S02MSIL0\_                 R               R W                                          1
S02MSIL0+                  R W             R W                                          0
S02MSIL1A                  R W             R W                                          0
S02MSIL1B                  R W             R W                                          0
S02MSIL1C                  R W             R W            R(+) W(+)        R(+) W(+)    1
S02MSIL2A                  R W             R W            R(+) W(+)        R(+) W(+)    1
S03AHRL1B                  R W             R W                                          1
S03AHRL2H                  R W             R W                                          1
S03ALTL0\_                 R W             R W                                          1
S03DORDOP                  R W             R W                                          1
S03DORNAV                  R W             R W                                          1
S03GNSL0\_                 R W             R W                                          1
S03HKM2L0                  R W             R W                                          1
S03HKML0\_                 R W             R W                                          1
S03MWRL0\_                 R W             R W                                          1
S03NATL0\_                 R W             R W                                          1
S03OLCCR0                  R W             R W                                          1
S03OLCCR1                  R W             R W                                          1
S03OLCEFR                  R W             R W            R(+) W(+)        R(+) W(+)    1
S03OLCERR                  R W             R W            R(+) W(+)        R(+) W(+)    1
S03SLSRBT                  R W             R W            R(+) W(+)        R(+) W(+)    1
S03SLSFRP                  R W             R W            R(+) W(+)        R(+) W(+)    1
S03OLCLFR                  R W             R W            R(+) W(+)        R(+) W(+)    1
S03SLSLST                  R W             R W            R(+) W(+)        R(+) W(+)    1
S03SYNAOD                  R W             R W            R(+) W(+)        R(+) W(+)    1
S03SYNSDR                  R W             R W            R(+) W(+)        R(+) W(+)    1
S03SYNV10                  R W             R W            R(+) W(+)        R(+) W(+)    1
S03SYNVG1                  R W             R W            R(+) W(+)        R(+) W(+)    1
S03SYNVGK                  R W             R W            R(+) W(+)        R(+) W(+)    1
S03SYNVGP                  R W             R W            R(+) W(+)        R(+) W(+)    1
========================  =============  =============  ===============  ============  ============



|br| Although we strive to support as many product versions per product type as possible, some product-versions are not yet supported; mainly due to the continuous evolution of legacy SAFE/SEN3 products.
Below we mention the list of legacy products used for testing, just to give the user a broad idea on the supported product versions.


::

  ├── Sentinel-1
  │   ├── S1A_EW_RAW__0SDH_20221111T114657_20221111T114758_045846_057C1E_9592.SAFE
  │   ├── S1A_EW_RAW__0SDH_20230103T225516_20230103T225554_046625_059698_E497.SAFE
  │   ├── S1A_IW_OCN__2SDV_20220412T054447_20220412T054512_042736_051989_2811.SAFE
  │   ├── S1A_IW_RAW__0SDH_20220406T130116_20220406T130148_042653_0516C6_6FA3.SAFE
  │   ├── S1A_S3_OCN__2SSH_20220708T000110_20220708T000129_044001_05409A_D34C.SAFE
  │   └── S1A_S3_RAW__0SDV_20230103T171935_20230103T172005_046622_059673_0753.SAFE
  ├── Sentinel-2
  │   ├── S2A_MSIL1C_20220306T100031_N0400_R122_T32TQQ_20220306T105713.SAFE
  │   ├── S2A_MSIL2A_20220614T081611_N0400_R121_T36RVP_20220614T120009.SAFE
  │   ├── S2B_MSIL1C_20220721T085559_N0400_R007_T35UPP_20220721T094331.SAFE
  │   └── S2B_OPER_MSI_L0__DS_2BPS_20221223T230531_S20221223T220352_N05.09
  └── Sentinel-3
      ├── S3A_DO_0_DOP____20240110T112733_20240110T130725_20240110T132417_5992_107_351______PS1_O_NR_004.SEN3
      ├── S3A_DO_0_NAV____20240112T053153_20240112T071333_20240112T072942_6100_107_376______PS1_O_AL_004.SEN3
      ├── S3A_GN_0_GNS____20240110T112732_20240110T130725_20240110T132417_5993_107_351______PS1_O_NR_004.SEN3
      ├── S3A_MW_0_MWR____20221101T092440_20221101T110518_20221101T112141_6037_091_307______PS1_O_NR_004.SEN3
      ├── S3A_OL_0_CR0____20220511T202328_20220511T202413_20220511T213302_0045_085_142______PS1_O_NR_002.SEN3
      ├── S3A_OL_0_EFR____20210629T044945_20210629T045145_20210629T061945_0119_073_247______LN1_O_NR_002.SEN3
      ├── S3A_OL_0_EFR____20221101T162118_20221101T162318_20221101T180111_0119_091_311______PS1_O_NR_002.SEN3
      ├── S3A_SL_0_SLT____20221101T204936_20221101T205436_20221101T212249_0299_091_314______PS1_O_NR_004.SEN3
      ├── S3A_SL_2_FRP____20231221T213647_20231221T213947_20231223T071844_0180_107_072_0540_PS1_O_NT_004.SEN3
      ├── S3A_SR_0_CAL____20240402T010212_20240402T010227_20240402T022326_0014_110_373______PS1_O_NR_004.SEN3
      ├── S3A_SR_0_SRA____20240402T000237_20240402T001237_20240402T004211_0599_110_372______PS1_O_NR_004.SEN3
      ├── S3A_SY_2_AOD____20191227T124211_20191227T124311_20230616T170045_0060_053_109______PS1_D_NR_002.SEN3
      ├── S3A_SY_2_SYN____20220607T043506_20220607T043806_20220607T155527_0179_086_133_1620_PS1_O_ST_002.SEN3
      ├── S3A_SY_2_V10____20231221T000000_20231231T235959_20240102T232539_EUROPE____________PS1_O_NT_002.SEN3
      ├── S3A_SY_2_VG1____20231221T000000_20231221T235959_20231223T201855_EUROPE____________PS1_O_NT_002.SEN3
      ├── S3A_SY_2_VGK____20191227T124211_20191227T124311_20230403T130523_0059_053_109______PS1_D_NR_002.SEN3
      ├── S3A_SY_2_VGP____20191227T124211_20191227T124311_20230403T130523_0059_053_109______PS1_D_NR_002.SEN3
      ├── S3A_TM_0_HKM____20231220T002042_20231220T020305_20231220T021924_6143_107_045______PS1_O_NR_004.SEN3
      ├── S3A_TM_0_HKM2___20231220T002043_20231220T020305_20231220T021924_6142_107_045______PS1_O_NR_004.SEN3
      ├── S3A_TM_0_NAT____20231220T020306_20231220T034540_20231220T040132_6154_107_046______PS1_O_AL_004.SEN3
      ├── S3B_OL_0_CR1____20180921T064333_20180921T081948_20180921T091503_5775_013_063______LN1_O_NR_002.SEN3
      ├── S3B_OL_1_EFR____20230506T015316_20230506T015616_20230711T065802_0180_079_117______LR1_D_NR_003.SEN3
      ├── S3B_OL_1_ERR____20230506T015316_20230506T015616_20230711T065804_0179_079_117______LR1_D_NR_003.SEN3
      ├── S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3
      ├── S3B_SL_1_RBT____20230315T095847_20230315T100147_20230316T030042_0179_077_150_4320_PS2_O_NT_004.SEN3
      └── S3B_SL_2_LST____20230822T052122_20230822T052422_20230822T072255_0180_083_119_2700_PS2_O_NR_004.SEN3

.. |br| raw:: html




      <br>
