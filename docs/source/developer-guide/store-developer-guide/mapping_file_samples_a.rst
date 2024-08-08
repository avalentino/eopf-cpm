.. _mapping_file_samples_a:


Mapping files examples 
================================================

Simple examples for SEN3 legacy product
---------------------------------------------

Here is a minimalistic example. This JSON contains only the mandatory attributes that allows to get some data from an input product:
the filename pattern, the paths (source and target) for the variable 'otci' and the accessor_id for the accessor used to retrieve the data.

.. code-block:: json

    {
        "recognition": {
            "filename_pattern": "SAMPLE01_S3._OL_2_LFR.*SEN3|SAMPLE01_S03OLCLFR.*",
            "product_type": "SAMPLE01_S03OLCLFR"
        },
        "data_mapping": [
            {
                "short_name": "otci",
                "target_path": "/measurements/otci",
                "source_path": "otci.nc:OTCI",
                "accessor_id": "netcdf"
            }
        ]
    }

Let's say you want to use the following safe product:

.. jupyter-execute::
   :hide-code:

    import os
    import os.path as osp
    # Define input path
    path_to_mapping_tutorial = osp.abspath(os.path.join(os.getcwd(), 'docs', 'source', \
                               '_data', 'mapping_tutorial'))
    path = osp.join(path_to_mapping_tutorial, 'SAMPLE01_S3B_OL_2_LFR____20240430T130043_20240430T130343_20240501T004249_0179_092_252_1980_PS2_O_NT_002_VARIANT01.SEN3')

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


We load it with the following code:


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

    product_path = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE01_S3B_OL_2_LFR____20240430T130043_20240430T130343_20240501T004249_0179_092_252_1980_PS2_O_NT_002_VARIANT01.SEN3")
    safe_store = EOSafeStore(product_path, mask_and_scale=False, mapping_manager=mm) # legacy store to access a file on the given URL
    eop = safe_store.load(name = "SAMPLE01_S03OLCLFR") # create and return the EOProduct
    eop

What will be noticed looking at this new eop product is that the message "Dimensions without coordinates: dim_0, dim_1" is displayed in Data section of the "otci" variable. 
Also the _ARRAY_DIMENSIONS property is filled with generic "dim_0" "dim_1". 
This object lacks at this moment the geospatial coordinate data that describes the geographic locations corresponding to the data points in other related NetCDF files. 
These coordinates (like latitude, longitude) are essential for mapping the observed data onto the Earth's surface accurately. 

Let's see in the following examples how this info can be described in JSON to be extracted in the new eop.

.. code-block:: json

    {
        "recognition": {
            "filename_pattern": "SAMPLE02_S3._OL_2_LFR.*SEN3|SAMPLE02_S03OLCLFR.*",
            "product_type": "SAMPLE02_S03OLCLFR"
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
                    ],
                    "attributes": {
                        "fill_value": 255,
                        "add_offset": 0.0,
                        "long_name": "OLCI Terrestrial Chlorophyll Index of the current land pixel",
                        "scale_factor": 0.025590552
                    }
                }
            }
        ]
    }


This new product now contains the changes applied by the "transform" set of modifications. Like attributes and _ARRAY_DIMENSIONS set to ('rows', 'columns')

.. jupyter-execute::

    from eopf.common.file_utils import AnyPath
    from eopf.store.safe import EOSafeStore
    product_path = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE02_S3B_OL_2_LFR____20240430T130043_20240430T130343_20240501T004249_0179_092_252_1980_PS2_O_NT_002_VARIANT01.SEN3")
    safe_store = EOSafeStore(product_path, mask_and_scale=False, mapping_manager=mm) # legacy store to access a file on the given URL
    eop = safe_store.load(name = "SAMPLE02_S03OLCLFR") # create and return the EOProduct
    eop


However to add the georeferencing information we need to add other elements in the data_mapping list of the JSON mapping file, since this kind of information is found in other files inside the legacy product.
geo_coordinates.nc (georeferencing) - provide georeferencing information 
time_coordinates.nc and instrument_data.nc providing the necessary temporal and instrumental context to accurately interpret and analyze the observations 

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
            "product_type": "SAMPLE03_S03OLCLFR"
        },
        "data_mapping": [
            {
                "target_path": "coords:rows",
                "source_path": "geo_coordinates.nc:rows",
                "accessor_id": "netcdf-dimension",
                "transform": {
                    "dimensions": [
                        "rows"
                    ],
                    "attributes": {
                        "long_name": "rows of images"
                    }
                }
            },
            {
                "target_path": "coords:columns",
                "source_path": "geo_coordinates.nc:columns",
                "accessor_id": "netcdf-dimension",
                "transform": {
                    "dimensions": [
                        "columns"
                    ],
                    "attributes": {
                        "long_name": "columns of images"
                    }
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
                    ],
                    "attributes": {
                        "fill_value": -2147483648,
                        "long_name": "DEM corrected latitude",
                        "scale_factor": 1e-06,
                        "standard_name": "latitude",
                        "units": "degrees_north",
                        "valid_max": 90000000,
                        "valid_min": -90000000
                    }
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
                    ],
                    "attributes": {
                        "fill_value": -2147483648,
                        "long_name": "DEM corrected longitude",
                        "scale_factor": 1e-06,
                        "standard_name": "longitude",
                        "units": "degrees_east",
                        "valid_max": 180000000,
                        "valid_min": -180000000
                    }
                }
            },
            {
                "target_path": "coords:row_time",
                "source_path": "time_coordinates.nc:time_stamp",
                "accessor_id": "netcdf",
                "transform": {
                    "dimensions": [
                        "rows"
                    ],
                    "attributes": {
                        "fill_value": 9999,
                        "long_name": "elapsed time since 01 Jan 2000 00:00:00 as time stamp for each row",
                        "standard_name": "time",
                        "units": "microseconds"
                    }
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
                    ],
                    "attributes": {
                        "fill_value": 9999,
                        "long_name": "detector index for each pixel",
                        "valid_max": 3699,
                        "valid_min": 0
                    }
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
                    ],
                    "attributes": {
                        "fill_value": 255,
                        "add_offset": 0.0,
                        "long_name": "OLCI Terrestrial Chlorophyll Index of the current land pixel",
                        "scale_factor": 0.025590552
                    }
                }
            }
        ]
    }


As you can see now the new eoproduct has data in the Coordinates property of the "otci" variable. 


.. jupyter-execute::

    from eopf.common.file_utils import AnyPath
    from eopf.store.safe import EOSafeStore
    product_path = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE03_S3B_OL_2_LFR____20240430T130043_20240430T130343_20240501T004249_0179_092_252_1980_PS2_O_NT_002_VARIANT02.SEN3")
    safe_store = EOSafeStore(product_path, mask_and_scale=False, mapping_manager=mm) # legacy store to access a file on the given URL
    eop = safe_store.load(name = "SAMPLE03_S03OLCLFR") # create and return the EOProduct
    eop


.. note:: Some note with *mappings* and
   *other_mappings*