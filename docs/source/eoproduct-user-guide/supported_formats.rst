.. _supproted_formats:


Supported products formats
==============================

    EOPF-CPM currently supports reading (R) and writing (W) the following legacy products, via EOSafeStore.

    Moreover, reading and writing capabilities are also available for the other EOStores from/to their respective formats.

    Some capabilities are planned and will be added in the near future, marked with (+).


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


    EOSafeStore conversion to other EOStores, i.e., read with EOSafeStore and write with other EOStores.

    ========================  =============  ===============  ============
    Product regex              EOZarrStore    EONetCDFStore    EOCogStore
    ========================  =============  ===============  ============
    S1._IW_RAW__0S.*SAFE        Yes             No              No
    S1._EW_RAW__0S.*SAFE        Yes             No              No
    S1._S[1-6]_RAW__0S.*SAFE    Yes             No              No
    S1._WV_RAW__0S.*SAFE        Yes             No              No
    S1._.{2,}_GRD._1.*SAFE      Yes             No              Yes
    S1._.{2,}_SLC__1.*SAFE      Yes             No              Yes
    S1._IW_OCN__2S.*SAFE        Yes             Yes             Yes
    S1._S[1-6]_OCN__2S.*SAFE    Yes             Yes             Yes
    S2._OPER_MSI_L0__DS*        Yes             No              No
    S2._MSIL1C_.*SAFE           Yes             Yes             Yes
    S2._MSIL2A_.*SAFE           Yes             Yes             Yes
    S3._OL_0_.*SEN3             Yes             No              No
    S3._SL_0_.*SEN3             Yes             No              No
    S3._MW_0_.*SEN3             Yes             No              No
    S3._SR_0_.*SEN3             Yes             No              No
    S3._OL_1_EFR.*SEN3          Yes             Yes             Yes
    S3._SL_1_RBT.*SEN3          Yes             Yes             Yes
    S3._SR_1_SRA_BS.*SEN3       Yes             Yes             No
    S3._OL_2_LFR.*SEN3          Yes             Yes             Yes
    S3._SL_2_LST.*SEN3          Yes             Yes             Yes
    S3._SR_2_LAN.*SEN3          Yes             Yes             No
    S3._SY_2_SYN.*SEN3          Yes             Yes             Yes
    ========================  =============  ===============  ============


    EOZarrStore conversion to other EOStores, i.e., read from EOZarrStore and write with other EOStores.

    ========================  ===============  =============  ===============  ============
    Product regex              EOPF Type        EOSafeStore    EONetCDFStore    EOCogStore
    ========================  ===============  =============  ===============  ============
    S1._IW_RAW__0S.*SAFE       S1SIWRAW         Yes             No              No
    S1._EW_RAW__0S.*SAFE       S1SEWRAW         Yes             No              No
    S1._S[1-6]_RAW__0S.*SAFE   S1SSMRAW         Yes             No              No
    S1._WV_RAW__0S.*SAFE       S1SWMRAW         Yes             No              No
    S1._.{2,}_GRD._1.*SAFE     S1SIWGRH         Yes(+)          No              Yes
    S1._.{2,}_SLC__1.*SAFE     S1SIWSLC         Yes(+)          No              Yes
    S1._IW_OCN__2S.*SAFE       S1SIWOCN         Yes(+)          Yes             Yes
    S1._S[1-6]_OCN__2S.*SAFE   S1SSMOCN         Yes(+)          Yes             Yes
    S2._OPER_MSI_L0__DS*       S2MSIL0\_         No              No              No
    S2._MSIL1C_.*SAFE          S2MSIL1C         Yes             Yes             Yes
    S2._MSIL2A_.*SAFE          S2MSIL2A         Yes             Yes             Yes
    S3._OL_0_.*SEN3            S3OLCL0\_         Yes             No              No
    S3._SL_0_.*SEN3            S3SLSL0\_         Yes             No              No
    S3._MW_0_.*SEN3            S3MWRL0\_         Yes             No              No
    S3._SR_0_.*SEN3            S3ALTL0\_         Yes             No              No
    S3._OL_1_EFR.*SEN3         S3OLCEFR         Yes             Yes             Yes
    S3._SL_1_RBT.*SEN3         S3SLSRBT         Yes             Yes             Yes
    S3._SR_1_SRA_BS.*SEN3      S3AHRL1B         Yes             No              No
    S3._OL_2_LFR.*SEN3         S3OLCLFR         Yes             Yes             Yes
    S3._SL_2_LST.*SEN3         S3SLSLST         Yes             Yes             Yes
    S3._SR_2_LAN.*SEN3         S3AHRL2H         Yes             No              No
    S3._SY_2_SYN.*SEN3         S3SYNL2\_         Yes             Yes             Yes
    ========================  ===============  =============  ===============  ============


    EOPF-CPM does not support EOCogStore and EONetCDFStore conversion to any other EOStores.
