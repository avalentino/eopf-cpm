.. _mapping_impl:


In this first page, let's understand what is a mapping file and then create a new one.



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
    * **item_format:** name of the accessor to use in order to retrieve thos variable
    * **accessor_config:** extra parameters to pass to the ``open`` method of the accessor. These parameters can be found in the
      ``stac_discovery`` attributes of the mapping file which allows to read xml files.


- **other_metadata: ** on the same principle as for the attribute for the ``parameters`` attribute, this attribute is used to apply some
  transformations on the metadata of the future EOProduct. This attribute contains very specific information about the product that are not
  contained in the stac catalog (``stac_discovery`` attribute).

- **manifest_template_path: ** this attribute is needed by each accessor: it is an ``xml`` file that is used in order to
   reconstruct a safe legacy product from a zarr product format. In thos attributen you have to provide the folder and the name of this
   ``xml`` template file.

- **namespaces: ** TODO


Now that you know the structure of a mapping file, let's create a simple one for a new product that you want to integrate in eopf-cpm.


How to create your first mapping  file ?
========================================


- Let's say you want to use the following product::

  S3A_OL_1_EFR____20220116T092821_20220116T093121_20220117T134858_0179_081_036_2160_LN1_O_NT_002.SEN3

  The goal is to integrate this product in the eopf-cpm platform, that's to say to be able to create an EOProduct from this input
  product, and then be able to use all eopf-cpm features on this EOProduct (e.g. reading, modifying, applying computation or whole
  processors on this EOProduct).

  In the frame of this tutorial, we use a simplify version of this product that will only contain one ``netcdf`` file.

  Here is the structure of our input ``safe`` product: TODO

  The aim is to try to access some variables from the ``netcdf`` file of this product and then create an EOProduct containing
  these variables. To do this, let's write the following mapping file:

  .. code-block:: json
        TODO A COMPLETER
        {
            "short_name": "total_ozone",
            "target_path": "/conditions/meteo/total_ozone",
            "source_path": "tie_meteo.nc:total_ozone",
            "item_format": "netcdf",
            "parameters": {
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
            },
            "attributes": {
                "fill_value": -1.0,
                "coordinates": "tp_latitude tp_longitude",
                "long_name": "total columnar ozone content",
                "standard_name": "atmosphere_mass_content_of_ozone",
                "short_name": "total_ozone",
                "dimensions": "tp_rows tp_columns",
                "units": "kg.m-2",
                "dtype": "<f4",
                "valid_max": 100.0,
                "valid_min": 0.0
            }
        },
