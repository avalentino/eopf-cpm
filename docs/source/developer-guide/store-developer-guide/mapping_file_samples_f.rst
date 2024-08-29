.. _mapping_file_samples_f:


Dimensions rename with transpose transformation option
------------------------------------------------------

.. jupyter-execute::
   :hide-code:

    import os
    import os.path as osp
    # Define input path
    path_to_mapping_tutorial = osp.abspath(os.path.join(os.getcwd(), 'docs', 'source', \
                               '_data', 'mapping_tutorial'))
    path = osp.join(path_to_mapping_tutorial, 'SAMPLE07_S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002_VARIANT01.SEN3')

    from pathlib import Path

    # prefix components:
    space =  '    '
    branch = '│   '
    # pointers:
    tee =    '├── '
    last =   '└── '

    def tree(dir_path: Path, prefix: str=''):
        """A recursive generator, given a directory Path object
        will yield a visual tree structure line by line
        with each line prefixed by the same characters
        """
        contents = list(dir_path.iterdir())
        # contents each get pointers that are ├── with a final └── :
        pointers = [tee] * (len(contents) - 1) + [last]
        for pointer, path in zip(pointers, contents):
            yield prefix + pointer + path.name
            if path.is_dir(): # extend the prefix and recurse:
                extension = branch if pointer == tee else space
                # i.e. space because last, └── , above so no more |
                yield from tree(path, prefix=prefix+extension)

    print(path.split('/')[-1])
    for line in tree(Path(path)):
        print(line)


Here is the JSON mapping file for this example:


.. code-block:: json

    {
        "recognition": {
            "filename_pattern": "SAMPLE07_S3._OL_2_LFR.*SEN3|SAMPLE07_S03OLCLFR.*",
            "product_type": "SAMPLE07_S03OLCLFR"
        },
        "data_mapping": [
            {
                "short_name": "otci",
                "target_path": "/measurements/otci",
                "source_path": "otci.nc:OTCI",
                "accessor_id": "netcdf",
                "transform": {
                    "dimensions": [
                        "rows",
                        "columns"
                    ]
                }
            },
            {
                "short_name": "atmospheric_temperature_profile",
                "target_path": "/conditions/meteo/temperature_profile",
                "source_path": "tie_meteo.nc:atmospheric_temperature_profile",
                "accessor_id": "netcdf",
                "transform": {
                    "dimensions": {
                        "eopf": [
                            "pressure_level",
                            "tp_rows",
                            "tp_columns"
                        ],
                        "safe": [
                            "tie_rows",
                            "tie_columns",
                            "tie_pressure_levels"
                        ]
                    },
                    "transpose": {
                        "eopf": [
                            2,
                            0,
                            1
                        ],
                        "safe": [
                            1,
                            2,
                            0
                        ]
                    }
                }
            }
        ]
    }


The next code snippet loads the legacy product shown above.


.. jupyter-execute::

    from eopf.common.file_utils import AnyPath
    from eopf.store.mapping_factory import EOPFMappingFactory
    from eopf.store.mapping_manager import EOPFMappingManager
    from eopf.store.safe import EOSafeStore

    #add tutorial mapping files to mapping manager
    mappings_path = AnyPath("./docs/source/_data/mapping_tutorial/")
    mf = EOPFMappingFactory(default_mappings=False)
    mm = EOPFMappingManager(mf)
    for p in mappings_path.glob("*.json"):
        mf.register_mapping(str(p))

    path = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE07_S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002_VARIANT01.SEN3")
    safe_store = EOSafeStore(path, mask_and_scale=False, mapping_manager=mm) # legacy store to access a file on the given URL
    eop = safe_store.load(name = "SAMPLE07_S03OLCLFR") # Create and return the EOProduct
    
    path_b = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE07b_S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002_VARIANT01.SEN3")
    safe_store_b = EOSafeStore(path_b, mask_and_scale=False, mapping_manager=mm) # legacy store to access a file on the given URL
    eop_b = safe_store_b.load(name = "SAMPLE07b_S03OLCLFR") # Create and return the EOProduct


.. jupyter-execute::

    print(eop['atmospheric_temperature_profile'].dims)
    print(eop['atmospheric_temperature_profile'].shape)


.. jupyter-execute::

    print(eop['atmospheric_temperature_profile'].dims)
    print(eop['atmospheric_temperature_profile'].shape)


.. jupyter-execute::

    print(eop_b['atmospheric_temperature_profile'].dims)
    print(eop_b['atmospheric_temperature_profile'].shape)


.. jupyter-execute::

    import netCDF4 as nc
    ds = nc.Dataset(path+"/tie_meteo.nc")
    ds['atmospheric_temperature_profile'].get_dims()

