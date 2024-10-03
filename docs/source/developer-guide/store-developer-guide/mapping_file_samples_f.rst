.. _mapping_file_samples_f:


Dimensions rename with transpose transformation option
------------------------------------------------------

Let's examine the following legacy product:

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


Looking at "tie_meteo.nc:atmospheric_temperature_profile" variable, its dimensions can be revealed as 'tie_rows', 'tie_columns', 'tie_pressure_levels':


.. jupyter-execute::

    from eopf.common.file_utils import AnyPath
    path = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE07_S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002_VARIANT01.SEN3")

    import netCDF4 as nc
    ds = nc.Dataset(path+"/tie_meteo.nc")
    ds['atmospheric_temperature_profile'].get_dims()


Let's consider that the dimensions we want to use in the new product will be "pressure_level", "tp_rows" and "tp_columns"; and we want them correlated with the correct dimensions of the legacy product. Otherwise we end up with wrong mapping.
Here is a possible JSON mapping file for this example:


.. code-block:: json

    {
        "recognition": {
            "filename_pattern": "SAMPLE07b_S3._OL_2_LFR.*SEN3|SAMPLE07b_S03OLCLFR.*",
            "product_type": "SAMPLE07b_S03OLCLFR",
            "processing_version": "0.0"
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
                    }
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


Let's load and explore the new product:


.. jupyter-execute::

    from eopf.common.file_utils import AnyPath
    from eopf.store.mapping_factory import EOPFMappingFactory
    from eopf.store.mapping_manager import EOPFMappingManager
    from eopf.store.safe import EOSafeStore

    #add tutorial mapping files to mapping manager
    mp = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE07b_S03OLCLFR.json")
    mf = EOPFMappingFactory(mapping_path=mp)
    mm = EOPFMappingManager(mf)

    path_b = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE07b_S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002_VARIANT01.SEN3")
    safe_store_b = EOSafeStore(path_b, mask_and_scale=False, mapping_manager=mm) # legacy store to access a file on the given URL
    eop_b = safe_store_b.load(name = "SAMPLE07b_S03OLCLFR") # Create and return the EOProduct
    eop_b


Looking at the resulted product, is observed that the dimensions are erroneously mapped :


.. jupyter-execute::

    print(eop_b['atmospheric_temperature_profile'].dims)
    print(eop_b['atmospheric_temperature_profile'].shape)


Normally we would want 'pressure_level' mapped to 'tie_pressure_levels', not 'tie_rows'; 'tp_rows' to 'tie_rows', not 'tie_columns'; and 'tp_columns' to 'tie_columns', not 'tie_pressure_levels'. This happens because the "transform" with "dimensions" "eopf" and "safe" attributes only performs the renaming of the attributes.
To correct this the "transpose" attribute will be added to add the correlation information between the dimensions in the new product and the legacy product. Here is the new JSON mapping:


.. code-block:: json

    {
        "recognition": {
            "filename_pattern": "SAMPLE07_S3._OL_2_LFR.*SEN3|SAMPLE07_S03OLCLFR.*",
            "product_type": "SAMPLE07_S03OLCLFR",
            "processing_version": "0.0"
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


The next code snippet loads the legacy product shown above.


.. jupyter-execute::

    from eopf.common.file_utils import AnyPath
    from eopf.store.mapping_factory import EOPFMappingFactory
    from eopf.store.mapping_manager import EOPFMappingManager
    from eopf.store.safe import EOSafeStore

    #add tutorial mapping files to mapping manager
    mp = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE07_S03OLCLFR.json")
    mf = EOPFMappingFactory(mapping_path=mp)
    mm = EOPFMappingManager(mf)

    path = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE07_S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002_VARIANT01.SEN3")
    safe_store = EOSafeStore(path, mask_and_scale=False, mapping_manager=mm) # legacy store to access a file on the given URL
    eop = safe_store.load(name = "SAMPLE07_S03OLCLFR") # Create and return the EOProduct
    eop

By correlating the position index of the dimensions from the safe (legacy) product with the position in the new eopf product ,

- **safe** : (0) 'tie_rows', (1) 'tie_columns', (2) 'tie_pressure_levels'
- **eopf** : (0) "pressure_level", (1) "tp_rows", (2) "tp_columns"

'pressure_level' eopf (2) is mapped to 'tie_pressure_levels' safe (1) ; 'tp_rows' eopf (0) is mapped to 'tie_rows' safe (2) ; 'tp_columns' eopf (1) is mapped to 'tie_columns' safe (0)
as per JSON file above. We can check that the shape of the "atmospheric_temperature_profile" has changed to correct data representation.


.. jupyter-execute::

    print(eop['atmospheric_temperature_profile'].dims)
    print(eop['atmospheric_temperature_profile'].shape)
