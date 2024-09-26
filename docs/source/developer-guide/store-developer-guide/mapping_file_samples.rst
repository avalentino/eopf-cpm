.. _mapping_file_samples:


Mapping file examples
======================

Adding variables from the legacy product
----------------------------------------

Here is a minimalistic example. This JSON contains only the mandatory attributes that allows to get some data from an input product:
the filename pattern, the paths (source and target) for the variable 'otci' and the accessor_id for the accessor used to retrieve the data.

.. code-block:: json

    {
        "recognition": {
            "filename_pattern": "SAMPLE01_S3._OL_2_LFR.*SEN3|SAMPLE01_S03OLCLFR.*",
            "product_type": "SAMPLE01_S03OLCLFR",
            "processing_version": "0.0"
        },
        "data_mapping": [
            {
                "short_name": "otci",
                "target_path": "/measurements/otci",
                "source_path": "otci.nc:OTCI",
                "accessor_id": "netcdf"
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
    mapping_path = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE01_S03OLCLFR.json")
    mf = EOPFMappingFactory(mapping_path=mapping_path)
    mm = EOPFMappingManager(mf)

    product_path = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE01_S3B_OL_2_LFR____20240430T130043_20240430T130343_20240501T004249_0179_092_252_1980_PS2_O_NT_002_VARIANT01.SEN3")
    safe_store = EOSafeStore(product_path, mask_and_scale=False, mapping_manager=mm) # legacy store to access a file on the given URL
    eop = safe_store.load(name = "SAMPLE01_S03OLCLFR") # create and return the EOProduct
    eop

What will be noticed looking at this new eop product is that the message "Dimensions without coordinates: dim_0, dim_1" is displayed in Data section of the "otci" variable. 
Also the _ARRAY_DIMENSIONS property is filled with generic "dim_0" "dim_1". 
This object lacks at this moment the geospatial coordinate data that describes the geographic locations corresponding to the data points in other related NetCDF files. 
These coordinates (like latitude, longitude) are essential for mapping the observed data onto the Earth's surface accurately. 


.. toctree::
   :maxdepth: 2

   Renaming dimensions and adding coordinates to an EOVariable <mapping_file_samples_a>
   Adding attributes to an EOVariable <mapping_file_samples_b>
   Dimensions rename when name in EOProduct and the legacy product differ <mapping_file_samples_c>
   Rechunk with chunk_sizes attr <mapping_file_samples_d>
   Mapping manager functions:find <mapping_file_samples_e>
   Dimension transpose transformation <mapping_file_samples_f>
   Adding metadata to an EOProduct <mapping_file_samples_g>
   