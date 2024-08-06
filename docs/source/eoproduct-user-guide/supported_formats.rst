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

- When regarding supporting products we have defined 3 phases:
  - 0: not supported
  - 1: supported with product structure definition still under consolidation
  - 2: supported with mature product strucutre definition

.. note::

   Functionalities that are not implemented but planned for the near future are marked with the sign ``(+)``

========================  =============  =============  ===============  ============  ============
Product type              EOSafeStore    EOZarrStore    EONetCDFStore    EOCogStore     Phase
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
S02MSIL0_                  R               R W                                          1
S02MSIL0+                  R W             R W                                          0
S02MSIL1A                  R W             R W                                          0
S02MSIL1B                  R W             R W                                          0
S02MSIL1C                  R W             R W            R(+) W(+)        R(+) W(+)    1
S02MSIL2A                  R W             R W            R(+) W(+)        R(+) W(+)    1
S03AHRL1B                  R W             R W                                          2
S03AHRL2H                  R W             R W                                          2
S03ALTL0_                  R W             R W                                          2
S03DORDOP                  R W             R W                                          2
S03DORNAV                  R W             R W                                          2
S03GNSL0_                  R W             R W                                          2
S03HKM2L0                  R W             R W                                          2
S03HKML0_                  R W             R W                                          2
S03MWRL0_                  R W             R W                                          2
S03NATL0_                  R W             R W                                          2
S03OLCCR0                  R W             R W                                          2
S03OLCCR1                  R W             R W                                          2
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


.. |br| raw:: html

      <br>
