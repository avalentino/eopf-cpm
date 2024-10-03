.. _mapping_file_samples_b:


Adding attributes to an EOVariable
----------------------------------

To add attributes to the items described in the "data_mapping" list "attributes" section is needed under "transform" definitions. See the example bellow:

.. code-block:: json

    {
        "recognition": {
            "filename_pattern": "SAMPLE04_S3._OL_2_LFR.*SEN3|SAMPLE03_S03OLCLFR.*",
            "product_type": "SAMPLE04_S03OLCLFR",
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
                        "scale_factor": 0.025590552,
                        "dtype": "<u1"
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


These attributes will be added under the Attributes field of the concerned EOVariable / Coordinates. See the following code snippet result.


.. jupyter-execute::

    from eopf.common.file_utils import AnyPath
    from eopf.store.mapping_factory import EOPFMappingFactory
    from eopf.store.mapping_manager import EOPFMappingManager
    from eopf.store.safe import EOSafeStore

    #add tutorial mapping files to mapping manager
    mp = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE04_S03OLCLFR.json")
    mf = EOPFMappingFactory(mapping_path=mp)
    mm = EOPFMappingManager(mf)

    product_path = AnyPath("./docs/source/_data/mapping_tutorial/SAMPLE04_S3B_OL_2_LFR____20240430T130043_20240430T130343_20240501T004249_0179_092_252_1980_PS2_O_NT_002_VARIANT02.SEN3")
    safe_store = EOSafeStore(product_path, mask_and_scale=False, mapping_manager=mm) # legacy store to access a file on the given URL
    eop = safe_store.load(name = "SAMPLE04_S03OLCLFR") # create and return the EOProduct
    eop

.. note:: The "dtype" attribute is only necessary for the inverse conversion to legacy product, as the used data type for the new EOProduct is the actual type of the data.
