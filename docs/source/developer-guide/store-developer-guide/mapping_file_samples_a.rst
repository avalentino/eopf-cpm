.. _mapping_file_samples_a:


Renaming dimensions and adding coordinates to an EOVariable
-----------------------------------------------------------

Let's see in the following examples how this info can be described in JSON to be extracted in the new EOProduct.
First we need to add a new attribute to the ``JSON`` mapping file :``transform`` (that allows to change the dimension of the current variable).

.. code-block:: json

    {
        "recognition": {
            "filename_pattern": "SAMPLE02_S3._OL_2_LFR.*SEN3|SAMPLE02_S03OLCLFR.*",
            "product_type": "SAMPLE02_S03OLCLFR",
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


The new product now contains the changes applied by the "transform" to the EOVariable: first dimension name is 'rows' and second dimension name 'columns'.
This can be observed in _ARRAY_DIMENSIONS set to ('rows', 'columns') instead of ('dim_0', 'dim_1').

.. jupyter-execute::

    from eopf.common.file_utils import AnyPath
    from eopf.store.mapping_factory import EOPFMappingFactory
    from eopf.store.mapping_manager import EOPFMappingManager
    from eopf.store.safe import EOSafeStore

    #add tutorial mapping files to mapping manager
    mp = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE02_S03OLCLFR.json")
    mf = EOPFMappingFactory(mapping_path=mp)
    mm = EOPFMappingManager(mf)

    product_path = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE02_S3B_OL_2_LFR____20240430T130043_20240430T130343_20240501T004249_0179_092_252_1980_PS2_O_NT_002_VARIANT01.SEN3")
    safe_store = EOSafeStore(product_path, mask_and_scale=False, mapping_manager=mm) # legacy store to access a file on the given URL
    eop = safe_store.load(name = "SAMPLE02_S03OLCLFR") # create and return the EOProduct
    eop


However to add the georeferencing information we need to add other elements in the data_mapping list of the JSON mapping file, since this kind of information is found in other files inside the legacy product.
    * **geo_coordinates.nc** (georeferencing) - provide georeferencing information
    * **time_coordinates.nc** and **instrument_data.nc** - providing the necessary temporal and instrumental context to accurately interpret and analyze the observations

Here is the structure of the legacy product:

.. jupyter-execute::
   :hide-code:

    import os
    import os.path as osp
    # Define input path
    path_to_mapping_tutorial = osp.abspath(os.path.join(os.getcwd(), 'docs', 'source', \
                               '_data', 'mapping_tutorial'))
    path = osp.join(path_to_mapping_tutorial, 'SAMPLE03_S3B_OL_2_LFR____20240430T130043_20240430T130343_20240501T004249_0179_092_252_1980_PS2_O_NT_002_VARIANT02.SEN3')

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


The new JSON file that takes into account the georeferencing, temporal and instrumental information:


.. code-block:: json

    {
        "recognition": {
            "filename_pattern": "SAMPLE03_S3._OL_2_LFR.*SEN3|SAMPLE03_S03OLCLFR.*",
            "product_type": "SAMPLE03_S03OLCLFR",
            "processing_version": "0.0"
        },
        "data_mapping": [
            {
                "target_path": "coords:rows",
                "source_path": "geo_coordinates.nc:rows",
                "accessor_id": "netcdf-dimension",
                "transform": {
                    "dimensions": [
                        "rows"
                    ]
                }
            },
            {
                "target_path": "coords:columns",
                "source_path": "geo_coordinates.nc:columns",
                "accessor_id": "netcdf-dimension",
                "transform": {
                    "dimensions": [
                        "columns"
                    ]
                }
            },
            {
                "target_path": "coords:latitude",
                "source_path": "geo_coordinates.nc:latitude",
                "accessor_id": "netcdf",
                "transform": {
                    "dimensions": [
                        "rows",
                        "columns"
                    ]
                }
            },
            {
                "target_path": "coords:longitude",
                "source_path": "geo_coordinates.nc:longitude",
                "accessor_id": "netcdf",
                "transform": {
                    "dimensions": [
                        "rows",
                        "columns"
                    ]
                }
            },
            {
                "target_path": "coords:row_time",
                "source_path": "time_coordinates.nc:time_stamp",
                "accessor_id": "netcdf",
                "transform": {
                    "dimensions": [
                        "rows"
                    ]
                }
            },
            {
                "target_path": "coords:detector_index",
                "source_path": "instrument_data.nc:detector_index",
                "accessor_id": "netcdf",
                "transform": {
                    "dimensions": [
                        "rows",
                        "columns"
                    ]
                }
            },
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


As you can see now the new EOProduct has data in the Coordinates property of the "otci" variable.


.. jupyter-execute::

    from eopf.common.file_utils import AnyPath
    from eopf.store.mapping_factory import EOPFMappingFactory
    from eopf.store.mapping_manager import EOPFMappingManager
    from eopf.store.safe import EOSafeStore

    #add tutorial mapping files to mapping manager
    mp = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE03_S03OLCLFR.json")
    mf = EOPFMappingFactory(mapping_path=mp)
    mm = EOPFMappingManager(mf)

    product_path = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE03_S3B_OL_2_LFR____20240430T130043_20240430T130343_20240501T004249_0179_092_252_1980_PS2_O_NT_002_VARIANT02.SEN3")
    safe_store = EOSafeStore(product_path, mask_and_scale=False, mapping_manager=mm) # legacy store to access a file on the given URL
    eop = safe_store.load(name = "SAMPLE03_S03OLCLFR") # create and return the EOProduct
    eop


.. note:: The matching between coordinates (items that start with "coords:" for target path) and variables is based on the dimensions specified in "transform":"dimensions" section of the JSON mapping file.

The mapping mechanism supports having multiple coordinates with the same name, but not multiple dimensions with the same name.
To handle this, is possible to use different namespaces when the target path of a **coord** is specified.

The target_path of a coordinate description needs to follow these patterns:

- **without namespace:** coords:coord_name; where coord_name is defined as regex \w+

- **with namespace:** coords:namespace:coord_name; where coord_name and namespace are defined as regex \w+

For example you could use "target_path": "coords:measurements/burst_1:latitude", then the EOSafeStore will store the latitude coordinate under a list  given by the name of the namespace measurements/burst_1.
If no namespace is specified a default namespace called "global" is inferred. Using "target_path": "coords:latitude" , latitude coord will be stored in "global" namespace.
