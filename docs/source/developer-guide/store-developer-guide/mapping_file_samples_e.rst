.. _mapping_file_samples_e:


Mapping manager functions : find
--------------------------------

When the path in the legacy product is not completely known the "find" formatter from the mapping manager can be used in the JSON mapping file to indicate the "source_path" of a variable.
Here is a safe product to be studied (for simplicity it contains only one .jp2 file):


.. jupyter-execute::
   :hide-code:

    import os
    import os.path as osp
    # Define input path
    path_to_mapping_tutorial = osp.abspath(os.path.join(os.getcwd(), 'docs', 'source', \
                               '_data', 'mapping_tutorial'))
    path = osp.join(path_to_mapping_tutorial, 'SAMPLE10_S2A_MSIL1C_20220306T100031_N0400_R122_T32TQQ_20220306T105713_VARIANT01.SAFE')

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


To get the "b01_60m" variable the "source_path" attribute must be specified using the "find" formatter: "@#find{'product_url': '<URL>','pattern':'GRANULE/.*/IMG_DATA/.*B01.jp2'}#@"
Additionally "local_path": "value" is needed so that the accessor knows to return the data, not the attributes from the source path.
Here is the JSON mapping file for this example:

.. code-block:: json

    {
        "recognition": {
            "filename_pattern": "SAMPLE10_S2._MSIL1C_.*SAFE|S02MSIL1C.*",
            "product_type": "SAMPLE10_S02MSIL1C",
            "processing_version": "0.0"
        },
        "data_mapping": [
            {
                "short_name": "b01_60m",
                "source_path": "@#find{'product_url': '<URL>','pattern':'GRANULE/.*/IMG_DATA/.*B01.jp2'}#@",
                "target_path": "/measurements/reflectances_60m/b01_60m",
                "accessor_id": "jp2",
                "local_path": "value"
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
    mp = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE10_S02MSIL1C.json")
    mf = EOPFMappingFactory(mapping_path=mp)
    mm = EOPFMappingManager(mf)

    path = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE10_S2A_MSIL1C_20220306T100031_N0400_R122_T32TQQ_20220306T105713_VARIANT01.SAFE")
    safe_store = EOSafeStore(path, mask_and_scale=False, mapping_manager=mm) # legacy store to access a file on the given URL
    eop = safe_store.load(name = "SAMPLE10_S2A_MSIL1C") # Create and return the EOProduct
    eop
