.. _mapping_file_samples_b:


Mapping files examples 
================================================

Rechunk with chunk_sizes attr : TODO
---------------------------------------------


Dimension rename with dimensions eopf <-> safe
---------------------------------------------

.. code-block:: json

    {
        "dimensions": {
            "eopf": [
                "tp_rows",
                "tp_columns"
            ],
            "safe": [
                "tie_rows",
                "tie_columns"
            ]
        }
    }

Mapping file example S02MSIL1C. Example with accessor_id=jp2 and source_path given by find function.
``Why`` "local_path": "value" is needed ?

.. code-block:: json

    {
        "recognition": {
            "filename_pattern": "SAMPLE10_S2._MSIL1C_.*SAFE|S02MSIL1C.*",
            "product_type": "SAMPLE10_S02MSIL1C"
        },
        "data_mapping": [
            {
                "short_name": "b01_60m",
                "source_path": "@#find{'product_url': '<URL>','pattern':'GRANULE/.*/IMG_DATA/.*B01.jp2'}#@",
                "target_path": "/measurements/reflectances_60m/b01_60m",
                "accessor_id": "jp2",
                "local_path": "value"
            }
        ]
    }


SAMPLE02_S03OLCLFR


.. jupyter-execute::

    from eopf.common.file_utils import AnyPath
    from eopf.store.safe import EOSafeStore
    path = AnyPath("../../eopf_data/mappings/SAMPLE10_S2A_MSIL1C_20220306T100031_N0400_R122_T32TQQ_20220306T105713_VARIANT01.SAFE")
    safe_store = EOSafeStore(path, mask_and_scale=False) # legacy store to access a file on the given URL
    eop = safe_store.load(name = "SAMPLE10_S2A_MSIL1C") # Create and return the EOProduct
    eop


.. note:: Some note with *mappings* and
   *other_mappings*