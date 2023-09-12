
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

    ========================  =============  ===============  ============
    Product regex              EOSafeStore    EONetCDFStore    EOCogStore
    ========================  =============  ===============  ============
    S1._IW_RAW__0S.*SAFE        Yes             No              No
    S1._EW_RAW__0S.*SAFE        Yes             No              No
    S1._S[1-6]_RAW__0S.*SAFE    Yes             No              No
    S1._WV_RAW__0S.*SAFE        Yes             No              No
    S1._.{2,}_GRD._1.*SAFE      Yes(+)          No              Yes
    S1._.{2,}_SLC__1.*SAFE      Yes(+)          No              Yes
    S1._IW_OCN__2S.*SAFE        Yes(+)          Yes             Yes
    S1._S[1-6]_OCN__2S.*SAFE    Yes(+)          Yes             Yes
    S2._OPER_MSI_L0__DS*        No              No              No
    S2._MSIL1C_.*SAFE           Yes             Yes             Yes
    S2._MSIL2A_.*SAFE           Yes             Yes             Yes
    S3._OL_0_.*SEN3             Yes             No              No
    S3._SL_0_.*SEN3             Yes             No              No
    S3._MW_0_.*SEN3             Yes             No              No
    S3._SR_0_.*SEN3             Yes             No              No
    S3._OL_1_EFR.*SEN3          Yes             Yes             Yes
    S3._SL_1_RBT.*SEN3          Yes             Yes             Yes
    S3._SR_1_SRA_BS.*SEN3       Yes             No              No
    S3._OL_2_LFR.*SEN3          Yes             Yes             Yes
    S3._SL_2_LST.*SEN3          Yes             Yes             Yes
    S3._SR_2_LAN.*SEN3          Yes             No              No
    S3._SY_2_SYN.*SEN3          Yes             Yes             Yes
    ========================  =============  ===============  ============


    EOPF-CPM does not support EOCogStore and EONetCDFStore conversion to any other EOStores.
