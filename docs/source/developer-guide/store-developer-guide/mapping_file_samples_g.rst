.. _mapping_file_samples_g:


Adding metadata to an EOProduct
-------------------------------

In an eopf EOProduct, metadata can be added in the Attributes of the product (attrs field of EOProduct).
This dictionary can hold "stac_discovery" metadata, that is metadata following the SpatioTemporal Asset Catalogue (STAC) standard for general geospatial information data,
or "other_metadata": metadata that are specific to each product.

The JSON mapping file describes this metadata structure under "data_mapping" attribute with "target_path": "attrs:/:stac_discovery", "target_path": "attrs:/:other_metadata", respectively.

To read the metadata from a specific file, the correct "source_path" must be specified together with the "accessor_id" and, if necessary, the "accessor_config" (extra parameters to pass to the "open" method of the accessor).

Please consult the API documentation in order to know which parameters to use for each accessor.

Let's analyse an EOProduct Attributes that contains 'stac_discovery' data under "attrs":


.. jupyter-execute::

    from eopf.common.file_utils import AnyPath
    from eopf.store.mapping_factory import EOPFMappingFactory
    from eopf.store.mapping_manager import EOPFMappingManager
    from eopf.store.safe import EOSafeStore

    #add tutorial mapping files to mapping manager
    mp = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE08_S03OLCLFR.json")
    mf = EOPFMappingFactory(mapping_path=mp)
    mm = EOPFMappingManager(mf)

    path = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE08_S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002_VARIANT02.SEN3")
    safe_store = EOSafeStore(path, mask_and_scale=False, mapping_manager=mm) # legacy store to access a file on the given URL
    eop = safe_store.load(name = "SAMPLE08_S03OLCLFR") # Create and return the EOProduct
    eop


.. jupyter-execute::

    eop.attrs


To obtain it, the JSON mapping must have the "attrs:/:stac_discovery" object under "data_mapping" list. The "source_path" is "xfdumanifest.xml" that is part of the legacy product:

.. jupyter-execute::
   :hide-code:

    import os
    import os.path as osp
    # Define input path
    path_to_mapping_tutorial = osp.abspath(os.path.join(os.getcwd(), 'docs', 'source', \
                               '_data', 'mapping_tutorial'))
    path = osp.join(path_to_mapping_tutorial, 'SAMPLE08_S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002_VARIANT02.SEN3')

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


The used accessor in this example is XMLManifestAccessor registered as "xmlmetadata", with "accessor_config" parameters "mapping" and "namespaces" set as bellow.
Attribute "manifest_template_path" is missing from this example, as it is needed only to reconstruct a safe legacy product from a zarr product format.
See the implemented JSON mappings in eopf.store package and the API documentation on existing accessors.

Here is the JSON mapping used for the product above:

.. code-block:: json

    {
        "recognition": {
            "filename_pattern": "SAMPLE08_S3._OL_2_LFR.*SEN3|SAMPLE08_S03OLCLFR.*",
            "product_type": "SAMPLE08_S03OLCLFR",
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
                "target_path": "attrs:/:stac_discovery",
                "source_path": "xfdumanifest.xml",
                "accessor_id": "xmlmetadata",
                "accessor_config": {
                    "mapping": "@#copy{'map':'<SELF[stac_discovery]>'}#@",
                    "namespaces": "@#copy{'map':'<SELF[namespaces]>'}#@"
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
        ],
        "stac_discovery": {
            "stac_discovery": {
                "type": "Text(Feature)",
                "id": "metadataSection/metadataObject[@ID='generalProductInformation']/metadataWrap/xmlData/sentinel3:generalProductInformation/sentinel3:productName",
                "bbox": "to_bbox(metadataSection/metadataObject[@ID='measurementFrameSet']/metadataWrap/xmlData/sentinel-safe:frameSet/sentinel-safe:footPrint/gml:posList)",
                "collection": "metadataSection/metadataObject[@ID='generalProductInformation']/metadataWrap/xmlData/sentinel3:generalProductInformation/sentinel3:baselineCollection",
                "properties": {
                    "start_datetime": "metadataSection/metadataObject[@ID='acquisitionPeriod']/metadataWrap/xmlData/sentinel-safe:acquisitionPeriod/sentinel-safe:startTime",
                    "end_datetime": "metadataSection/metadataObject[@ID='acquisitionPeriod']/metadataWrap/xmlData/sentinel-safe:acquisitionPeriod/sentinel-safe:stopTime",
                    "created": "to_ISO8601(metadataSection/metadataObject[@ID='generalProductInformation']/metadataWrap/xmlData/sentinel3:generalProductInformation/sentinel3:creationTime)",
                    "platform": "to_str_lower(concat(metadataSection/metadataObject[@ID='platform']/metadataWrap/xmlData/sentinel-safe:platform/sentinel-safe:familyName, metadataSection/metadataObject[@ID='platform']/metadataWrap/xmlData/sentinel-safe:platform/sentinel-safe:number))",
                    "instrument": "Text(olci)",
                    "mission": "Text(Sentinel-3)",
                    "gsd": "to_number(metadataSection/metadataObject[@ID='olciProductInformation']/metadataWrap/xmlData/olci:olciProductInformation/olci:samplingParameters/olci:acSpatialSampling)"
                }
            }
        },
        "namespaces": {
            "gml": "http://www.opengis.net/gml",
            "safe": "http://www.esa.int/safe/sentinel/1.1",
            "sentinel-safe": "http://www.esa.int/safe/sentinel/1.1",
            "sentinel3": "http://www.esa.int/safe/sentinel/sentinel-3/1.0",
            "olci": "http://www.esa.int/safe/sentinel/sentinel-3/olci/1.0"
        }
    }


Because the parameters for the accessor configuration can become quite substantial the "copy" formatter is used in "data_mapping" for "attrs:/:stac_discovery" to describe the "accessor_config" components.

The "copy" formatter mechanism in the mapping manager will build the mapping copying the structure from "stac_discovery", "namespaces" respectively.

The "namespaces" attribute is necessary to add the information context to the acccessor as defined by the appropriate XML vocabularies.

Also "stac_discovery" can contain formatters for its attributes.
For example:

- **Text** : returns the input as text. In eop.attrs 'type': 'Feature'
- **to_ISO8601** : formatter for ISO8601 (time) conversion
- **bbox** : formatter for computing coordinates of a polygon bounding box
- **to_str_lower** : formatter for string conversion to lowercase
- **to_number** : formatter for number representation

Please consult the API documentation on eopf.formatting package for available formatters.
