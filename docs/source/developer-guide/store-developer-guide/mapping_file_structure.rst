 .. _mapping_file_structure:

################################
Better understand a mapping file
################################


What is an eopf-cpm mapping file ?
==================================

A mapping file is a ``json`` file that is use by eopf-cpm in order to make the link between your input product (``e.g.`` safe product) and the
new eoproduct that you want to create.
For example, it provides eopf-cpm information such as which attributes to retrieve from the input product, where to look for them (source path),
and then where to write them in our EOProduct (target path).

All mapping files have the following structure:

.. code-block:: json

   {
	"recognition": {},
	"data_mapping": [],
	"xml_mapping": {},
	"stac_discovery": {},
	"other_metadata": {},
	"namespaces": {},
	"manifest_template_path": {}
   }

Let's try to understand the purpose of each of these attributes:

- **recognition:** this attribute contains a dictionary with information to recognize the right safe (legacy) product to use with this
  ``json`` mapping.

  Here is an exemple of such a dictionary:

  .. code-block:: json

    "recognition": {
            "filename_pattern": "S3._OL_1_EFR.*SEN3|S03OLCEFR.*",
            "product_type": "S03OLCEFR"
        },

  The main parameter to provide is:

  *filename_pattern*:  A regex pattern to match the right safe data folder

- **data mapping:** this attribute contains the main information of the mapping file: it provides information about how to get
  each attribute of your input product (e.g. the sou)

  The attributes is a dictionary containing several sub-attributes:

  .. code-block:: json

   {
        "short_name": "rows", # Name of the variable
        "target_path": "/coordinates/image_grid/rows", # Output path in your EOProduct
        "source_path": "geo_coordinates.nc:rows", # Source path to access the attribute from your input product
        "item_format": "netcdf-dimension", # Name of the accessor to use in order to access this variable
        "accessor_config": {
            "mapping": "other_metadata",
            "namespaces": "namespaces",
            "path_template": "manifest_template_path"
        }
        "parameters": {
            "dimensions": [
                "rows"
            ]
        },
        "attributes": {
            "long_name": "rows of images",
            "short_name": "rows",
            "dimensions": "rows"
        }
    },

  Let's quickly describe the most important attributes:

  * **source_path:** path to reach the variable from the input product (e.g. legacy safe product)
  * **target_path:** path to write your variable in the future EOProduct you want to create
  * **is_optional:** if true, the variable is not necessarily present in the input product
  * **item_format:** name of the accessor to use in order to retrieve thos variable
  * **accessor_config:** extra parameters to pass to the ``open`` method of the accessor. These parameters can be found in the
    ``stac_discovery`` attributes of the mapping file which allows to read xml files.

- **other_metadata:** on the same principle as for the attribute for the ``parameters`` attribute, this attribute is used to apply some
  transformations on the metadata of the future EOProduct. This attribute contains very specific information about the product that are not
  contained in the stac catalog (``stac_discovery`` attribute).

- **manifest_template_path:** this attribute is needed by each accessor: it is an ``xml`` file that is used in order to
   reconstruct a safe legacy product from a zarr product format. In thos attributen you have to provide the folder and the name of this
   ``xml`` template file.

- **namespaces:** XML namespaces are used for providing uniquely named elements and attributes in an xml document.


How is a mapping file structured ?
==================================

In this section, we break down a mapping file and explain the role of the main parameters/attributes. To do this, we analyze
the following mapping file ``EOPF_CPM_FOLDER/eopf/store/mapping/S03OLCEFR.json``. Please open it to follow the section below.


TODO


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
