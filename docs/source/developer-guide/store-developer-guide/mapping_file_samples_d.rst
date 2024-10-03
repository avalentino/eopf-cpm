.. _mapping_file_samples_d:


Rechunk a dataset
-----------------

To perform a rechunk for an existing dataset (EOVariable) the "rechunk" attribute must be present in "transform" section of "data_mapping".
This uses the "copy" formatter in the mapping manager to get the new chunk sizes from "chunk_sizes" attribute : "@#copy{'map':'<SELF[chunk_sizes]>'}#@" .
Here is an example of a JSON mapping file with rechunk option for "otci" variable.


.. code-block:: json

    {
        "recognition": {
            "filename_pattern": "SAMPLE06_S3._OL_2_LFR.*SEN3|SAMPLE06_S03OLCLFR.*",
            "product_type": "SAMPLE06_S03OLCLFR",
            "processing_version": "0.0"
        },
        "chunk_sizes": {
            "rows": 512,
            "columns": 512
        },
        "data_mapping": [
            {
                "short_name": "otci",
                "target_path": "/measurements/otci",
                "source_path": "otci.nc:OTCI",
                "accessor_id": "netcdf"
                "transform": {
                    "dimensions": [
                        "rows",
                        "columns"
                    ],
                    "rechunk": "@#copy{'map':'<SELF[chunk_sizes]>'}#@"
                }
            },
            {
                "target_path": "attrs:/:other_metadata",
                "source_path": "xfdumanifest.xml",
                "accessor_id": "xmlmetadata",
                "accessor_config": {
                    "mapping": {"eopf_category": "Text(eoproduct)"},
                    "namespaces": {},
                    "path_template": {}
                }
            }
        ]
    }


As comparison we load the EOProduct with no rechunk option in mapping:


.. jupyter-execute::

    from eopf.common.file_utils import AnyPath
    from eopf.store.mapping_factory import EOPFMappingFactory
    from eopf.store.mapping_manager import EOPFMappingManager
    from eopf.store.safe import EOSafeStore

    #add tutorial mapping files to mapping manager
    mp = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE01_S03OLCLFR.json")
    mf = EOPFMappingFactory(mapping_path=mp)
    mm = EOPFMappingManager(mf)

    product_path = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE01_S3B_OL_2_LFR____20240430T130043_20240430T130343_20240501T004249_0179_092_252_1980_PS2_O_NT_002_VARIANT01.SEN3")
    safe_store = EOSafeStore(product_path, mask_and_scale=False, mapping_manager=mm) # legacy store to access a file on the given URL
    eop = safe_store.load(name = "SAMPLE01_S03OLCLFR") # create and return the EOProduct
    eop


And than the EOProduct with rechunk option in mapping (dask array chunksize has been modified as per "chunk_sizes" attribute):


.. jupyter-execute::

    #add tutorial mapping files to mapping manager
    mp = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE06_S03OLCLFR.json")
    mf = EOPFMappingFactory(mapping_path=mp)
    mm = EOPFMappingManager(mf)

    product_path = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE06_S3B_OL_2_LFR____20240430T130043_20240430T130343_20240501T004249_0179_092_252_1980_PS2_O_NT_002_VARIANT01.SEN3")
    safe_store = EOSafeStore(product_path, mask_and_scale=False, mapping_manager=mm) # legacy store to access a file on the given URL
    eop = safe_store.load(name = "SAMPLE06_S03OLCLFR") # create and return the EOProduct
    eop

.. note:: Rechunk chunk sizes are defined referring the "dimensions" on which rechunk is performed. Since this option is dimension related, rechunk will only be done if the dimensions are renamed / correlated as per "transform" attribute.
