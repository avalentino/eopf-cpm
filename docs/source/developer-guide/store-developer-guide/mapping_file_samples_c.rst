.. _mapping_file_samples_c:


Dimensions rename when name in EOProduct and the legacy product differ
----------------------------------------------------------------------

When the name of dimensions in the new EOProduct (for a particular variable) is desired to be different than the name used in the legacy product, it can be specified in the "transform":"dimensions" section of the JSON mapping file. For example:


.. code-block:: json

    {
     "transform": {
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
    }

Specifying the "eopf" and "safe" attributes in "dimensions" provides usefull information when the inverse conversion is performed (EOProduct to legacy), since the method presented earlier for "dimensions" definition assumes the same name in the EOProduct as in the legacy product for the dimensions.

Here is a product to be studied (for simplicity it contains only the tie_geometries.nc file):

.. jupyter-execute::
   :hide-code:

    import os
    import os.path as osp
    # Define input path
    path_to_mapping_tutorial = osp.abspath(os.path.join(os.getcwd(), 'docs', 'source', \
                               '_data', 'mapping_tutorial'))
    path = osp.join(path_to_mapping_tutorial, 'SAMPLE05_S3B_OL_2_LFR____20240430T130043_20240430T130343_20240501T004249_0179_092_252_1980_PS2_O_NT_002_VARIANT03.SEN3')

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


Let's consider the following mapping file:


.. code-block:: json

    {
        "recognition": {
            "filename_pattern": "SAMPLE05_S3._OL_2_LFR.*SEN3|SAMPLE05_S03OLCLFR.*",
            "product_type": "SAMPLE05_S03OLCLFR",
            "processing_version": "0.0"
        },
        "data_mapping": [
            {
                "short_name": "oaa",
                "target_path": "/conditions/geometry/oaa",
                "source_path": "tie_geometries.nc:OAA",
                "accessor_id": "netcdf",
                "transform": {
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


The new EOProduct is created:


.. jupyter-execute::

    from eopf.common.file_utils import AnyPath
    from eopf.store.mapping_factory import EOPFMappingFactory
    from eopf.store.mapping_manager import EOPFMappingManager
    from eopf.store.safe import EOSafeStore

    #add tutorial mapping files to mapping manager
    mp = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE05_S03OLCLFR.json")
    mf = EOPFMappingFactory(mapping_path=mp)
    mm = EOPFMappingManager(mf)

    product_path = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE05_S3B_OL_2_LFR____20240430T130043_20240430T130343_20240501T004249_0179_092_252_1980_PS2_O_NT_002_VARIANT03.SEN3")
    safe_store = EOSafeStore(product_path, mask_and_scale=False, mapping_manager=mm) # legacy store to access a file on the given URL
    eop = safe_store.load(name = "SAMPLE05_S03OLCLFR") # create and return the EOProduct
    eop


As can be seen in the created EOProduct the value for 'dimensions' is ('tp_rows', 'tp_columns'). If we look at the original legacy product, the dimensions are the ones specified in "safe" attribute: (‘tie_rows’, ‘tie_columns’).


.. jupyter-execute::

    import netCDF4 as nc
    ds = nc.Dataset(path+"/tie_geometries.nc")
    ds['OAA'].get_dims()

.. note:: This attribute definition is needed only when a conversion from EOProduct to safe format is done, since for safe to new EOProduct the mapping manager will only rename the dimensions with the ones specified in the "eopf" sub-attribute if exists.
          No verification is done if "safe" definition is as per the legacy product dimensions.
          If "dimensions" attribute in "data_mapping" contains only a list of dimensions and no "safe" / "eopf" fields are present, then these dimensions naming applies to both new and legacy format.
