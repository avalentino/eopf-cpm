 .. _mapping_file_structure:

#################################
 Better understand a mapping file
#################################

In this section, we break down a mapping file and explain the role of the main parameters/attributes. To do this, we analyze
the following mapping file ``EOPF_CPM_FOLDER/eopf/store/mapping/S03OLCEFR.json``. Please open it to follow the section below.

  {
        "recognition": {
            "filename_pattern": "S3._OL_1_EFR.*SEN3|S03OLCEFR.*", // Create a regexp so that the mapping file can recognize your product
            "product_type": "S03OLCEFR" // Optionnal: add the corresponding type of your product
        },
        "chunk_sizes": { // Select how you want to chunk your product for later Dask computations
            "rows": 1024,
            "columns": 1024
        },
        "data_mapping": [

            // For each atttribute...
            {
                "short_name": "total_ozone", // edit the name of your attribute
                "target_path": "/conditions/meteo/total_ozone", // edit the target path (path in your future eoproduct)
                "source_path": "tie_meteo.nc:total_ozone", // edit source path whete to find the variable from your input product
                "item_format": "netcdf", // Select the name of the accessor to use in order to retrieve this variable
                "parameters": { // Select specific transformations that you want to apply to your variable (here we renamed the "dimensions" attribute)
                    "dimensions": {
                        "eopf": [ // Set the new dimension name (that will be used in the future eoproduct)
                            "tp_rows",
                            "tp_columns"
                        ],
                        "safe": [ // Edit the old dimension name (from your input product)
                            "tie_rows",
                            "tie_columns"
                        ]
                    }
                },
                // Edit the attriutes associated to the variable
                "attributes": {
                    "fill_value": -1.0, // Edit value to fill nodata
                    "coordinates": "tp_latitude tp_longitude", // Edit coordinates name
                    "long_name": "total columnar ozone content", // Edit long name for your variable
                    "standard_name": "atmosphere_mass_content_of_ozone", // Edit standard name for your variable
                    "short_name": "total_ozone",  // Edit short name for your variable
                    "dimensions": "tp_rows tp_columns", // Edit dimensions of your variable
                    "units": "kg.m-2",  // Edit units  your variable
                    "dtype": "<f4", // Edit the type of the data inside your variable
                    "valid_max": 100.0, // Minimum value for this variable
                    "valid_min": 0.0 // MAximum value for this variable
                }
            }
        ],
        "stac_discovery": {}, // Optional: Edit your STAC metadata
        "other_metadata": {}, // Optional: Edit other metadata that are specific to the input product
        "manifest_template_path": {}, // Optional: Add path to the manifest template file to be able to reconstruct a safe product from a zarr product
        "namespaces": {} // Optional: add you namespaces
    }

TODO: expliquer plus en détail quoi mettre dans "accessor_config"
