.. _supported_formats:


Supported products formats
==========================


eopf-cpm currently supports reading (R) and/or writing a range of legacy Copernicus products thanks to
the different stores (EOSafeStore, EOZarrStore,...)

As a reminder:

- Reading a legacy product means extract information from the legacy product and create a corresponding EOProduct
  that the user can read.

- Writing means taking information of the current EOProduct and write it on disk or  on an S3 bucket with a specific format
  (Safe, Zarr, Cog,...)

.. note::

   Functionalities that are not implemented but planned for the near future are marked with the sign ``(+)``

========================  =============  =============  ===============  ============
Product regex              EOSafeStore    EOZarrStore    EONetCDFStore    EOCogStore
========================  =============  =============  ===============  ============
S1._IW_RAW__0S.*SAFE        R W             R W
S1._EW_RAW__0S.*SAFE        R W             R W
S1._S[1-6]_RAW__0S.*SAFE    R W             R W
S1._WV_RAW__0S.*SAFE        R W             R W
S1._.{2,}_GRD._1.*SAFE      R W(+)          R W                             R W
S1._.{2,}_SLC__1.*SAFE      R W(+)          R W                             R W
S1._IW_OCN__2S.*SAFE        R W(+)          R W             R W             R W
S1._S[1-6]_OCN__2S.*SAFE    R W(+)          R W             R W             R W
S2._OPER_MSI_L0__DS*        R               R W
S2._MSIL1C_.*SAFE           R W             R W             R W             R W
S2._MSIL2A_.*SAFE           R W             R W             R W             R W
S3._OL_0_.*SEN3             R W             R W
S3._SL_0_.*SEN3             R W             R W
S3._MW_0_.*SEN3             R W             R W
S3._SR_0_.*SEN3             R W             R W
S3._OL_1_EFR.*SEN3          R W             R W             R W             R W
S3._SL_1_RBT.*SEN3          R W             R W             R W             R W
S3._SR_1_SRA_BS.*SEN3       R W             R W             R W
S3._OL_2_LFR.*SEN3          R W             R W             R W             R W
S3._SL_2_LST.*SEN3          R W             R W             R W             R W
S3._SR_2_LAN.*SEN3          R W             R W             R W
S3._SY_2_SYN.*SEN3          R W             R W             R W             R W
========================  =============  =============  ===============  ============

|br| You can find below the supported product conversion from Safe (EOSafeStore) to other formats (EOZarrStore, EONetCDFStore,
EOCogStore...), in other words products that can be read with an EOSafeStore and then written with an other EOstore.

========================  =============  ===============  ============
Product regex              EOZarrStore    EONetCDFStore    EOCogStore
========================  =============  ===============  ============
S1._IW_RAW__0S.*SAFE        Yes             No              No
S1._EW_RAW__0S.*SAFE        Yes             No              No
S1._S[1-6]_RAW__0S.*SAFE    Yes             No              No
S1._WV_RAW__0S.*SAFE        Yes             No              No
S1._.{2,}_GRD._1.*SAFE      Yes             No              No
S1._.{2,}_SLC__1.*SAFE      Yes             No              No
S1._IW_OCN__2S.*SAFE        Yes             No              No
S1._S[1-6]_OCN__2S.*SAFE    Yes             No              No
S2._OPER_MSI_L0__DS*        Yes             No              No
S2._MSIL1C_.*SAFE           Yes             No              No
S2._MSIL2A_.*SAFE           Yes             No              No
S3._OL_0_.*SEN3             Yes             No              No
S3._SL_0_.*SEN3             Yes             No              No
S3._MW_0_.*SEN3             Yes             No              No
S3._SR_0_.*SEN3             Yes             No              No
S3._OL_1_EFR.*SEN3          Yes             No              No
S3._SL_1_RBT.*SEN3          Yes             No              No
S3._SR_1_SRA_BS.*SEN3       Yes             No              No
S3._OL_2_LFR.*SEN3          Yes             No              No
S3._SL_2_LST.*SEN3          Yes             No              No
S3._SR_2_LAN.*SEN3          Yes             No              No
S3._SY_2_SYN.*SEN3          Yes             No              No
========================  =============  ===============  ============

|br| You can find below the supported product conversion from Zarr (EOZarrStore) to other formats,
in other words products that can be read with an EOZarrStore and then written with an other EOstore.

========================  ===============  =============  ===============  ============
Product regex              EOPF Type        EOSafeStore    EONetCDFStore    EOCogStore
========================  ===============  =============  ===============  ============
S1._IW_RAW__0S.*SAFE       S1SIWRAW         Yes                 No              No
S1._EW_RAW__0S.*SAFE       S1SEWRAW         Yes                 No              No
S1._S[1-6]_RAW__0S.*SAFE   S1SSMRAW         Yes                 No              No
S1._WV_RAW__0S.*SAFE       S1SWMRAW         Yes                 No              No
S1._.{2,}_GRD._1.*SAFE     S1SIWGRH         Yes(+)              No              No
S1._.{2,}_SLC__1.*SAFE     S1SIWSLC         Yes(+)              No              No
S1._IW_OCN__2S.*SAFE       S1SIWOCN         Yes(+)              No              No
S1._S[1-6]_OCN__2S.*SAFE   S1SSMOCN         Yes(+)              No              No
S2._OPER_MSI_L0__DS*       S2MSIL0\_        No                  No              No
S2._MSIL1C_.*SAFE          S2MSIL1C         Yes                 No              No
S2._MSIL2A_.*SAFE          S2MSIL2A         Yes                 No              No
S3._OL_0_.*SEN3            S3OLCL0\_        Yes                 No              No
S3._SL_0_.*SEN3            S3SLSL0\_        Yes                 No              No
S3._MW_0_.*SEN3            S3MWRL0\_        Yes                 No              No
S3._SR_0_.*SEN3            S3ALTL0\_        Yes                 No              No
S3._OL_1_EFR.*SEN3         S3OLCEFR         Yes                 No              No
S3._SL_1_RBT.*SEN3         S3SLSRBT         Yes                 No              No
S3._SR_1_SRA_BS.*SEN3      S3AHRL1B         Yes                 No              No
S3._OL_2_LFR.*SEN3         S3OLCLFR         Yes                 No              No
S3._SL_2_LST.*SEN3         S3SLSLST         Yes                 No              No
S3._SR_2_LAN.*SEN3         S3AHRL2H         Yes                 No              No
S3._SY_2_SYN.*SEN3         S3SYNL2\_        Yes                 No              No
========================  ===============  =============  ===============  ============

.. note::

   eopf-cpm does not support EOCogStore and EONetCDFStore conversion to any other EOStores.

.. |br| raw:: html

      <br>
