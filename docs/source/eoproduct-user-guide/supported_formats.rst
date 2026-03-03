.. _supported_formats:


Supported products formats
==========================


eopf-cpm currently supports reading (R) and/or writing a range of legacy Copernicus products thanks to
the different stores (EODataTreeSafeStore, EODataTreeStore,...)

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

   CPM library only support products under the responsibility of ESA; hence, marine products and NRT FRP products are not supported as they are under the responsibility of EUMETSAT.

.. note::

   Functionalities that are not implemented but planned for the near future are marked with the sign ``(+)``

========================  ===================  =================  ===============  ============  ============
Product type              EODataTreeSafeStore    EODataTreeStore    EONetCDFStore    EOCogStore     Status
========================  ===================  =================  ===============  ============  ============
S01SEWRAW                  R                     R W                                              1
S01SIWRAW                  R                     R W                                              1
S01SSxRAW                  R                     R W                                              1
S01SNxRAW                  R                     R W                                              1
S01SWVRAW                  R                     R W                                              1
S01SEWSLC                  R                     R W                                              2
S01SIWSLC                  R                     R W                                              2
S01SSMSLC                  R                     R W                                              2
S01SWVSLC                  R                     R W                                              2
S01SEWGRH                  R                     R W                                              2
S01SIWGRH                  R                     R W                                              2
S01SSMGRH                  R                     R W                                              2
S01SWVOCN                  R                     R W                                              2
S01SIWOCN                  R                     R W                                              2
S01SEWOCN                  R                     R W                                              2
S01SSMOCN                  R                     R W                                              1
S02SADRAW                  R                     R W                                              1
S02MSIRAW                  R                     R W                                              1
S02MSIL0+                  R                     R W                                              0
S02MSIL1A                  R                     R W                                              0
S02MSIL1B                  R                     R W                                              0
S02MSIL1C                  R                     R W                                              2
S02MSIL2A                  R                     R W                                              2
S03ALTL0\_                 R                     R W                                              2
S03ALTL1A                  R                     R W                                              2
S03ALTL1R                  R                     R W                                              2
S03ALTL2H                  R                     R W                                              2
S03ALTL2L                  R                     R W                                              2
S03ALTL2S                  R                     R W                                              2
S03DORDOP                  R                     R W                                              2
S03DORNAV                  R                     R W                                              2
S03GNSL0\_                 R                     R W                                              2
S03HKM2L0                  R                     R W                                              2
S03HKML0\_                 R                     R W                                              2
S03MWRL0\_                 R                     R W                                              2
S03MWRL1\_                 R                     R W                                              1
S03NATL0\_                 R                     R W                                              2
S03OLCCR0                  R                     R W                                              2
S03OLCCR1                  R                     R W                                              2
S03OLCEFR                  R                     R W                                              2
S03OLCERR                  R                     R W                                              2
S03OLCLRR                  R                     R W                                              2
S03OLCRAC                  R                     R W                                              1
S03OLCSPC                  R                     R W                                              1
S03SLSRBT                  R                     R W                                              2
S03SLSFRP                  R                     R W                                              2
S03OLCLFR                  R                     R W                                              2
S03OLCL0\_                 R                     R W                                              2
S03SLSL0\_                 R                     R W                                              2
S03SLSLST                  R                     R W                                              2
S03SRCRL0                  R                     R W                                              2
S03SYNAOD                  R                     R W                                              2
S03SYNSDR                  R                     R W                                              2
S03SYNV10                  R                     R W                                              2
S03SYNVG1                  R                     R W                                              2
S03SYNVGK                  R                     R W                                              2
S03SYNVGP                  R                     R W                                              2
========================  ===================  =================  ===============  ============  ============

Here is a comparison of disk size between SAFE/SEN3 (not zipped) and EOPFZarr by product-type computed by linux <du -sh> command; these products are some of the CPM test products. Units are bytes.

============== =============  ===========  =========================  ===============  =================================================================================================
Product type   SAFE/SEN3      EOPFZarr     EOPFZarr % of SAFE/SEN3    Number of files  Product name
============== =============  ===========  =========================  ===============  =================================================================================================
S03SLSRBT      409M           430M         105.1%                     4119             S3B_SL_1_RBT____20230315T095847_20230315T100147_20230316T030042_0179_077_150_4320_PS2_O_NT_004
S03DORDOP      860K           492K         57.20%                     31               S3A_DO_0_DOP____20240110T112733_20240110T130725_20240110T132417_5992_107_351______PS1_O_NR_004
S03DORNAV      204K           232K         113.7%                     31               S3A_DO_0_NAV____20240112T053153_20240112T071333_20240112T072942_6100_107_376______PS1_O_AL_004
S03GNSL0\_     8.2M           5.4M         65.85%                     39               S3A_GN_0_GNS____20240110T112732_20240110T130725_20240110T132417_5993_107_351______PS1_O_NR_004
S03MWRL0\_     3.4M           1.5M         44.11%                     39               S3A_MW_0_MWR____20221101T092440_20221101T110518_20221101T112141_6037_091_307______PS1_O_NR_004
S03OLCCR0      342M           86M          25.14%                     31               S3A_OL_0_CR0____20220511T202328_20220511T202413_20220511T213302_0045_085_142______PS1_O_NR_002
S03OLCL0\_     438M           372M         84.93%                     31               S3A_OL_0_EFR____20210629T044945_20210629T045145_20210629T061945_0119_073_247______LN1_O_NR_002
S03OLCEFR      951M           1.1G         115.6%                     1673             S3A_OL_1_EFR____20231011T123858_20231011T124158_20231011T143747_0179_104_209_2160_PS1_O_NR_003
S03SLSL0\_     159M           118M         74.21%                     39               S3A_SL_0_SLT____20221101T204936_20221101T205436_20221101T212249_0299_091_314______PS1_O_NR_004
S03SLSFRP      71M            76M          107.0%                     645              S3A_SL_2_FRP____20231221T213647_20231221T213947_20231223T071844_0180_107_072_0540_PS1_O_NT_004
S03SRAL0C      3.8M           2.6M         68.42%                     31               S3A_SR_0_CAL____20240402T010212_20240402T010227_20240402T022326_0014_110_373______PS1_O_NR_004
S03OLCCR1      4.8G           1.4G         29.16%                     71               S3B_OL_0_CR1____20180921T064333_20180921T081948_20180921T091503_5775_013_063______LN1_O_NR_002
S03NATL0\_     1.4M           1.2M         85.71%                     31               S3A_TM_0_NAT____20231220T020306_20231220T034540_20231220T040132_6154_107_046______PS1_O_AL_004
S03HKM2L0      1.4M           736K         52.57%                     31               S3A_TM_0_HKM2___20231220T002043_20231220T020305_20231220T021924_6142_107_045______PS1_O_NR_004
S03HKML0\_     1.4M           6.0M         428.5%                     39               S3A_TM_0_HKM2___20231220T002043_20231220T020305_20231220T021924_6142_107_045______PS1_O_NR_004
S03SYNVGT      2.4M           4M           166.6%                     166              S3A_SY_2_VGP____20191227T124211_20191227T124311_20230403T130523_0059_053_109______PS1_D_NR_002
S03SYNVGK      3.4M           3M           88.23%                     227              S3A_SY_2_VGK____20191227T124211_20191227T124311_20230403T130523_0059_053_109______PS1_D_NR_002
S03SYNV01      66M            170M         257.5%                     346              S3A_SY_2_VG1____20231221T000000_20231221T235959_20231223T201855_EUROPE____________PS1_O_NT_002
S03SYNV10      172M           178M         103.4%                     328              S3A_SY_2_V10____20231221T000000_20231231T235959_20240102T232539_EUROPE____________PS1_O_NT_002
S03SYNSDR      313M           647M         206.7%                     1778             S3A_SY_2_SYN____20220607T043506_20220607T043806_20220607T155527_0179_086_133_1620_PS1_O_ST_002
S03SYNAOD      1.6M           2.5M         156.2%                     173              S3A_SY_2_AOD____20191227T124211_20191227T124311_20230616T170045_0060_053_109______PS1_D_NR_002
S03ALTL0\_     788M           489M         62.05%                     39               S3A_SR_0_SRA____20240402T000237_20240402T001237_20240402T004211_0599_110_372______PS1_O_NR_004
S03OLCERR      1.6G           972M         60.75%                     305              S3B_OL_1_ERR____20230506T015316_20230506T015616_20230711T065804_0179_079_117______LR1_D_NR_003
S03OLCLRR      177M           333M         188.1%                     1126             S3B_OL_2_LRR____20250819T102853_20250819T111307_20250820T114129_2654_110_108______ESA_O_NT_003
S03OLCLFR      12M            26M          216.6%                     247              S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002
S03SLSLST      55M            63M          114.5%                     482              S3B_SL_2_LST____20230822T052122_20230822T052422_20230822T072255_0180_083_119_2700_PS2_O_NR_004
S02MSIL1C      439M           466M         106.1%                     1717             S2A_MSIL1C_20220306T100031_N0400_R122_T32TQQ_20220306T105713
S02MSIL2A      1.2G           1.2G         100.0%                     2607             S2A_MSIL2A_20220614T081611_N0400_R121_T36RVP_20220614T120009
S01SIWOCN      14M            7.3M         52.14%                     372              S1A_IW_OCN__2SDV_20220412T054447_20220412T054512_042736_051989_2811
S01SEWOCN      18M            11M          61.11%                     381              S1A_EW_OCN__2SDH_20240926T132021_20240926T132051_055836_06D2D7_95AA
S01SSMOCN      17M            14M          82.35%                     372              S1A_S3_OCN__2SSH_20220708T000110_20220708T000129_044001_05409A_D34C
S01SWVOCN      29M            100M         344.8%                     14652            S1A_WV_OCN__2SSV_20240926T075723_20240926T080657_055833_06D2B0_2090
S01SIWGRH      1.6G           680M         42.50%                     805              S1A_IW_GRDH_1SDV_20240925T070301_20240925T070326_055818_06D216_1DDD
S01SEWGRH      442M           189M         42.76%                     701              S1A_EW_GRDM_1SDV_20240923T071611_20240923T071716_055789_06D0F8_9061
S01SSMGRH      251M           77M          30.67%                     328              S1A_S5_GRDH_1SSH_20240925T052642_20240925T052706_055817_06D20B_6A95
S01SIWSLC      6.3G           3.4G         53.96%                     13923            S1A_IW_SLC__1SDV_20240926T060410_20240926T060432_055832_06D2A3_30C8
S01SEWSLC      3.4G           2.6G         76.47%                     30523            S1A_EW_SLC__1SDH_20240925T224704_20240925T224737_055827_06D27B_1C50
S01SSMSLC      4.1G           1.8G         43.90%                     757              S1A_S6_SLC__1SDV_20240923T195131_20240923T195150_055797_06D144_E690
S01SWVSLC      1.7G           1.4G         82.35%                     5223             S1A_WV_SLC__1SSV_20240926T013055_20240926T013507_055829_06D28D_6129
============== =============  ===========  =========================  ===============  =================================================================================================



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
