 .. _mapping_file_structure:

###############################
Better understand mapping files
###############################

What is an eopf-cpm mapping file ?
==================================

Let's first look to how a mapping file looks like. Here is an example:

.. code-block:: json

     {
        "recognition": {
            "filename_pattern": "S2._MSIL1C_.*SAFE",
        },
        "init_function": {
            "module" : "a_module",
            "class" : "an_init_function_implementing_EOSafeInit"
        },
        "finalize_function": {
            "module" : "a_module",
            "class" : "an_init_function_implementing_EOSafeFinalize"
        },
        "data_mapping": [
            {
                "source_path": "GRANULE/[^/]*/AUX_DATA/AUX_ECMWFT:tcwv",
                "target_path": "/conditions/meteo/tcwv",
                "item_format": "grib",
                "parameters": {
                    "attributes": {
                        "long_name": "total column water vapour"
                    },
                    "dimensions": [ "latitude_meteo", "longitude_meteo" ]
                }
            },
            {
                "source_path": "GRANULE/[^/]*/IMG_DATA/.*B02.jp2",
                "target_path": "/coordinates/image_grid_10m/y_10m",
                "item_format": "jp2",
                "local_path": "n1:Geometric_Info/Tile_Geocoding/Geoposition[@resolution='10']/ULY",
                "parameters": {
                    "dimensions": [ "y_10m" ],
                    "attributes": {
                        "standard_name": "longitude",
                        "units": "degrees_east"
                    },
                    "sub_array" : {
                        "dim_0": 0
                    },
                    "pack_bits": 0
                },
                "accessor_config": {
                    "namespace": "xml_mapping/namespace",
                    "step_path": "xml_mapping/xmltp/step_y"
                },
            }
        ],
        "xml_mapping": {
            "namespace":{
                "n1": "https://psd-14.sentinel2.eo.esa.int/PSD/S2_PDI_Level-1C_Tile_Metadata.xsd"
            },
            "xmltp": {
                "step_x": "n1:Geometric_Info/Tile_Angles/Sun_Angles_Grid/Zenith/COL_STEP",
                "step_y": "n1:Geometric_Info/Tile_Angles/Sun_Angles_Grid/Zenith/ROW_STEP",
                "values": "n1:Geometric_Info/Tile_Angles/Sun_Angles_Grid/Zenith/Values_List/VALUES"
            }
        }
         },
        "manifest_template_path": {
            "template_folder": "$EOPF_ROOT/store/templates",
            "template_name": "S03OLCEFR_manifest.xml"
        },
    }

A mapping file is a ``json`` file that is use by eopf-cpm in order to make the link between your input product (``e.g.`` safe product)
and the new eoproduct that you want to create. It provides information for the EOSafeStore such as which data to retrieve from the input product,
where to look for them (source path), and then where to write them in our EOProduct (target path).
For each input legacy product, the safe store uses a json mapping file to match the target_path (in the new EOProduct) given to
the SAFE store to the current source path.


How is a mapping file structured ?
==================================

In this section, we break down a mapping file and explain the role of the main parameters/attributes
Let's now take a look at the content of a mapping file: all mapping files respect the following structure:

.. code-block:: json

   {
        "recognition": {},
        "init_function": {},
        "finalize_function": {},
        "data_mapping": [],
        "xml_mapping": {},
        "stac_discovery": {},
        "other_metadata": {},
        "namespaces": {},
        "manifest_template_path": {}
   }

Let's try to understand the purpose of each of these attributes:

- **recognition:** this attribute contains a dictionary with some information (such as a regexp) to recognise the right safe (legacy) product
  to use with this ``json`` mapping.

  Here is an example of such a dictionary:

  .. code-block:: json

    "recognition": {
            "filename_pattern": "S3._OL_1_EFR.*SEN3|S03OLCEFR.*",
            "product_type": "S03OLCEFR"
        },

  The main parameter to provide is:

  *filename_pattern*:  A regex pattern to match the right safe data folder

- **init_function:** This optional attribute define the location of an init class implementing the :py:class:`~eopf.store.safe.EOSafeInit`
  interface. This init class will be used to initialize the EOProduct before filling the data_mapping data elements. Attrs will already be
  available at this point.

  This attribute is a dictionary containing sub-attributes:

  .. code-block:: json
     {
            "module" : "a_module",
            "class" : "an_init_function_implementing_EOSafeInit"
     }

  Let's quickly describe the most important attributes:

  * **module:** module name accessible in the python env
  * **class:** class name to use in the module

- **finalize_function:** This optional attribute define the location of a finalizing class implementing the :py:class:`~eopf.store.safe.EOSafeFinalize`
  interface. This init class will be used to finalize the EOProduct after all the initialization and data_mapping filling.

  This attribute is a dictionary containing sub-attributes:

  .. code-block:: json
     {
            "module" : "a_module",
            "class" : "an_init_function_implementing_EOSafeFinalize"
     }

  Let's quickly describe the most important attributes:

  * **module:** module name accessible in the python env
  * **class:** class name to use in the module

- **data mapping:** this attribute contains the main content of the mapping file: it provides information about how to get
  each data of your input product, that's to say where to find it in the input product, which accessor to use in order to
  retrieve the data (and how to configure this accessor) and where to write data in your new EOProduct.

  This attribute is a dictionary containing sub-attributes:

  .. code-block:: json

    {
            "short_name": "rows", # Name of the variable
            "target_path": "/coordinates/image_grid/rows", # Output path in your EOProduct
            "source_path": "geo_coordinates.nc:rows", # Source path to access the attribute from your input product
            "is_optional": true,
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
        }

  Let's quickly describe the most important attributes:

  * **short_name:** short name of the current variable
  * **source_path:** path to reach the variable in your input Safe product (e.g. legacy safe product)
  * **target_path:** path to write your variable in the future EOProduct you want to create
  * **is_optional:** (optional) a boolean indicating if the presence of this data is optional (default to false)

  * **item_format:** identifier of the accessor to use in order to retrieve the current variable. It is a registration string of
    an accessor/store in the EOStoreFactory. We currently provide the following accessor identifiers: ``grib``, ``jp2``, ``netcdf``,
    ``netcdf_string_to_time``, ``xmlangles``, ``xmlmetadata``, ``xmltp``, ``zarr``. Please consult the API documentation in order to
    know the available accessors.

  * **local_path**: (optional) an alternative way of passing the local_path used by the accessor to get the item.
      It's not recommended to use both local_path and source_path:local_path.
  * **accessor_config:** extra parameters to pass to the ``open`` method of the accessor. These parameters can be found in the
    ``stac_discovery`` attributes of the mapping file which allows to read xml files. These xml files are then used by the accessor
    to retrieve some data. The accessor_config attribute is a dictionary of ``argv`` key to path in the json of the ``argv`` value given to the accessor when
    it is opened. For example, the passed ``argv`` could be:

    .. code-block:: python

        argv = {
            "namespace": {
                "n1": "https://psd-14.sentinel2.eo.esa.int/PSD/S2_PDI_Level-1C_Tile_Metadata.xsd"
            },
            "step_path": "n1:Geometric_Info/Tile_Angles/Sun_Angles_Grid/Zenith/ROW_STEP"
        }

    Please consult the API documentation in order to know which parameters to use for each accessor.

  * **parameters:** defines the set of modifications applied by the EOSafeStore on an object (e.g. variable) once it has been
    retrieved by the accessor, and before giving it to the EOProduct.
    This attribute is **NOT** managed by the accessor, they are transformations applied to the gotten items. It should be used in preference
    for simple/available transformation (e.g: changing dimensions name). Note that it is possible for the user to add additional
    transformation types. It contains the following sub-attributes:

    * **dimensions:** Change dimensions names to the passed list. Applied after pack_bits/sub_array. Must have the same dimension
      count as the value after all the others transformations.
    * **pack_bits:** Pack the bits in the passed dimension. The dimension is removed. Aka replace a dimension of bit by an integer.
    * **sub_array:** Index the key dimensions in the passed dictionary with the dictionary values indexes. If this result in a size
        1 dimension it is removed. In the example it's used to remove a dims by only taking it's first line.

    For example, the following configuration allows to change the dimension of the current variable:

    .. code-block:: json

       "parameters": {
                "dimensions": [
                    "rows",
                    "columns"
                ]
            },

  * **attributes:** attributes of the current variable

- **stac_discovery:** stac format data that might be needed several time by some accessors .
  For example, if you use an accessor that needs a specific xml file, you can specify information to access this file in
  this stac_discovery attribute. This attribute will then be used by the ``accessor_config`` attribute that will provide
  the accessor extra parameters including this xml auxiliary file.

- **xml_mapping:** additional xml data that can be used by the accessors

- **other_metadata:** on the same principle as for the attribute for the ``parameters`` attribute, this attribute is used to apply some
  transformations on the metadata of the future EOProduct. This attribute contains very specific information about the product that are not
  contained in the stac catalog (``stac_discovery`` attribute).

- **namespaces:** XML namespaces are used for providing uniquely named elements and attributes in an xml document.

- **manifest_template_path:** this attribute is needed by each accessor: it contains an ``xml`` file that is used in order to
  reconstruct a safe legacy product from a zarr product format. This attribute is a dictionary in which you have to provide the
  folder and the name of this ``xml`` template file.

.. note::

   You can use environment variables in your mapping file. In the example above, $EOPF_ROOT will refer to the path of the
   eopf module. For example "$EOPF_ROOT/product/store/templates" would be replaced by the absolute path to the templates
   folder.


Registering your mapping location in eopf-cpm
---------------------------------------------

To add new mapping in a ``eopf-cpm`` plugin, you can reference a new *entry points* section named **eopf.store.mapping_folder**
in the **setup.cfg** or **pyproject.toml**,

* ``pyproject.toml`` **flit** format::

    [project.entry-points."store.mapping_folder"]
    newfoldername = path.to.my.mapping.folder

* ``setup.cfg`` **setuptools** format:
    .. code-block:: toml

        [options.entry_points]
        eopf.store.mapping_folder =
            newfoldername = path.to.my.mapping.folder

You can also copy your mapping in the CPM folder.


Dynamically registering your mapping file
-----------------------------------------

There are two ways to do it:

- Register your mapping via eopf-cpm configuration: use the ``mapping__folder`` parameter in your EOConfiguration to register an additional
  mapping folder:

  .. jupyter-execute::

     import os
     import os.path as osp
     from eopf.config.config import EOConfiguration

     # Define path to your mapping file
     path_to_mapping_tutorial  = osp.abspath(os.path.join(os.getcwd(), 'docs', 'source', 'developer-guide', 'store-developer-guide', 'tutorial_inputs'))
     path_to_mapping_file = osp.join(path_to_mapping_tutorial, 'simple_mapping_file.json')

     import eopf
     EOConfiguration().load_dict({"mapping" : {"folder" : path_to_mapping_tutorial}})


- Create a EOMappingFactory, register your mapping to it and initialize your SafeStore with it as *mapping_factory*

  By default, eopf-cpm uses the following default mapping folder: ``eopf/store/mapping``.
  If you don't want to use the default mapping folder, you can use parameter default_mappings

  .. jupyter-execute::

     from eopf.store.mapping_factory import EOPFMappingFactory
     from eopf.store.mapping_manager import EOPFMappingManager
     my_mapping_factory = EOPFMappingFactory(default_mappings=False)

  |

  To register your new mapping file, use:

  .. jupyter-execute::

     my_mapping_factory = EOPFMappingFactory()
     my_mapping_factory.register_mapping(path_to_mapping_file)
     safe_store = eopf.EOSafeStore("", mapping_manager=EOPFMappingManager(mapping_factory=my_mapping_factory))



Once your accessor is created (see next section), you can initialize an EOProduct by specifying parameters:

* ``storage_driver=eopf.EOSafeStore``
*  ``url=path_to_your_product``
* If you used the EOMappingFactory to register your mapping file, you also have to specify the parameter:
  mapping_factory=your_mapping_factory

.. note:: You can also provide custom accessors or parameter transformations to the SAFE Store with *store_factory* and
   *parameters_transformations*
