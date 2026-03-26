.. _mapping_file_structure:


###############################
Better understand mapping files
###############################

What is an eopf-cpm mapping file ?
==================================

A mapping file is a ``json`` format file that is used by eopf-cpm to correlate the content of the input product (``e.g.`` safe product)
with the content of the new ``EOProduct`` that is to be created.
``EODataTreeSafeReader`` uses the mapping file to obtain information on each data variable, including where to locate these variables in the legacy product (source path),
where to store them in the ``EOProduct`` (target path), and which accessor to use for reading them. It selects the appropriate accessor for each variable to extract
specific data from the legacy product. After all data have been retrieved by the accessors, ``EODataTreeSafeReader`` aggregates this data and creates the ``EOProduct``.
The ``EODataTreeSafeReader`` will use the ``EOMappingFactory`` to select the right mapping file associated to the given input product (based on the file naming pattern).

How is a mapping file structured ?
==================================

In this section, we break down a mapping file and explain the role of the main parameters/attributes
Let's now take a look at the content of a mapping file: all mapping files respect the following mandatory structure:

.. code-block:: json

   {
        "recognition": {},
        "data_mapping": []
   }

Let's try to understand the purpose of each of these attributes:

- **recognition:** this attribute contains a dictionary with the information (such as a regexp) to recognise the right safe (legacy) product to use with this ``json`` mapping.

  Here is an example of such a dictionary:

  .. code-block:: json

    {
        "recognition": {
            "filename_pattern": "S3._OL_1_EFR.*SEN3|S03OLCEFR.*",
            "product_type": "S03OLCEFR",
            "processing_version": "01.00"
        }
    }

  The main parameter to provide is ``filename_pattern`` that contains the regex pattern to match the right safe (legacy) data folder. The other, ``product_type`` contains the name for the type of product and will be used when product type is referred (such as the log messages).
  The parameter ``processing_version`` was added to differentiate between the same type of product for which the structure has updated (or might be updated in the future).

  The recognition of the legacy product can be also done with a ``recognition function``.
  This approach is used when regexp alone cannot be effective because the legacy products can differ (for the same product type) as per different specification version.

  Here is an example of recognition attribute defined in two JSON mappings: S02MSIL2A_PSD14.json and S02MSIL2A_PSD15.json (check the eopf.store package for the existing mappings) :


  .. code-block:: json

    {
        "recognition": {
            "function_uid": "rec_S02MSIL2A_PSD14",
            "product_type": "S02MSIL2A",
            "processing_version": "04.00"
        },

        "recognition": {
            "function_uid": "rec_S02MSIL2A_PSD15",
            "product_type": "S02MSIL2A",
            "processing_version": "05.00"
        }
    }


  To use function recognition, one must extend the EOProductRecognition class and implement the *guess_can_read* function in the new class. The new class must be registered within the EOPFProductRecognitionFactory with the "function_uid" that will be used in the JSON mapping.
  Please consult the API documentation for eopf.store.mapping_factory module and the implemented examples: EOS02MSIL2APSD14Recognition and EOS02MSIL2APSD15Recognition.
  There the *guess_can_read* function is implemented to perform the recognition based on the namespaces in MTD_MSIL2A.xml file included in S02MSIL2A products.


- **data mapping:** this attribute contains the main content of the mapping file: it provides information about how to get each data of the input product,
  that's to say where to find it in the input product, which accessor to use in order to retrieve the data (and how to configure this accessor) and where to write data in the new EOProduct.

  This attribute is a dictionary containing sub-attributes (here is an example):

  .. code-block:: json

    {
        "short_name": "oa01_radiance",
        "target_path": "/measurements/image/oa01_radiance",
        "source_path": "Oa01_radiance.nc:Oa01_radiance",
        "accessor_id": "netcdf",
        "transform": {
            "dimensions": [
                "rows",
                "columns"
            ],
            "mask_and_scale": {
                "fill_value": 65535,
                "scale_factor": 0.01394646,
                "valid_max": 65534,
                "valid_min": 0,
                "add_offset": 0.0
            },
            "attributes": {
                "units": "mW.m-2.sr-1.nm-1",
                "long_name": "TOA radiance for OLCI acquisition band 01"
            }
        }
    }

  Let's quickly describe the most important attributes:

  * **short_name:** short name of the current variable. This is necessary to be able to access the variable by this name directly (otherwise the entire target path is necessary to access it)
  * **source_path:** path to reach the variable in your input Safe product (e.g. legacy safe product)
  * **target_path:** path to write your variable in the future EOProduct you want to create
  * **accessor_id:** identifier of the accessor to use in order to retrieve the current variable. It is a registration string of
    an accessor/store in the ``EOAccessorRegistry``. We currently provide the following accessor identifiers: ``grib``, ``jp2``, ``netcdf``,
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

  * **transform:** defines the set of modifications applied by the EODataTreeSafeReader on an object (e.g. variable) once it has been
    retrieved by the accessor, and before giving it to the EOProduct.
    This attribute is **NOT** managed by the accessor, they are transformations applied to the gotten items. It should be used in preference
    for simple/available transformation (e.g: changing dimensions name). Note that it is possible for the user to add additional
    transformation types. It contains the following sub-attributes:

    * **dimensions:** Change dimensions names to the passed list. Applied after pack_bits/sub_array. Must have the same dimension
      count as the value after all the others transformations.
    * **mask_and_scale:** Mask and scale operations, based on provided attributes.
    * **pack_bits:** Pack the bits in the passed dimension. The dimension is removed. Aka replace a dimension of bit by an integer.
    * **sub_array:** Index the key dimensions in the passed dictionary with the dictionary values indexes. If this result in a size
        1 dimension it is removed. In the example it's used to remove a dims by only taking it's first line.

    For example, the following configuration allows to change the dimension of the current variable:

  .. code-block:: json

    {
        "transform": {
            "dimensions": [
                "rows",
                "columns"
            ]
        }
    }


  * **attributes:** attributes of the current variable

Other attributes that can be defined in the JSON mapping files are:

- **init_function:** Initialize class to initialise your eoproduct or eocontainer before mapping execution.
  This function shall implement the EOSafeInit class functions. It will receive the attributes dict and other info
  useful to initialize the structure.

  .. code-block:: json

    {
       "init_function": {
          "module" : "tests.store.fake_init_function",
          "class" : "DefaultInitClass"
       }
    }

- **finalize_function:** Finalize class to finalize your eoproduct or eocontainer.
  This function shall implement the EOSafeFinalize class functions. It will receive the eoproduct/eocontainer
  after the init_function (if any) and after the mapping execution. Useful to compute some elements that can not be
  retrieved using the mappings.

  .. code-block:: json

    {
      "finalize_function": {
          "module" : "tests.store.fake_init_function",
          "class" : "DefaultFinalizeClass"
      }
    }

- **external_accessors:** Allow to load external accessor to be used in the mapping. These accessors should implement
  the EOAccessor functionalities and should register to the EOAccessorRegistry with the accessor_id that will be used in
  the data_mapping section.

  .. code-block:: json

    {
      "external_accessors": [
          {
            "module" : "my_module.accessors.custom_accessor",
            "class" : "CustomAccessor"
          }
      ]
    }

  .. code-block:: python

      @EOAccessorRegistry.register_accessor("custom_accessor")
      class CustomAccessor(EOAccessor):
            ...

  Then in the data_mapping section:

  .. code-block:: json

    {
        "short_name": "oa01_radiance",
        "target_path": "/measurements/image/oa01_radiance",
        "source_path": "Oa01_radiance.nc:Oa01_radiance",
        "accessor_id": "custom_accessor",
        "transform": {
            "dimensions": [
                "rows",
                "columns"
            ],
            "mask_and_scale": {
                "fill_value": 65535,
                "add_offset": 0.0,
                "scale_factor": 0.01394646,
                "valid_max": 65534,
                "valid_min": 0
            },
            "attributes": {
                "long_name": "TOA radiance for OLCI acquisition band 01",
                "units": "mW.m-2.sr-1.nm-1"
            }
        }
    }


- **stac_discovery:** stac format data that might be needed several time by some accessors .
  For example, if you use an accessor that needs a specific xml file, you can specify information to access this file in
  this stac_discovery attribute. This attribute will then be used by the ``accessor_config`` attribute that will provide
  the accessor extra parameters including this xml auxiliary file.

- **xml_mapping:** additional xml data that can be used by the accessors

- **other_metadata:** on the same principle as for the attribute for the ``transform`` attribute, this attribute is used to apply some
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


To recognize between an ``eoproduct`` or an ``eocontainer`` the attribute "attrs:/:other_metadata" must be defined in "data_mapping".
This information is encoded in the mapping file under the "accessor_config":"mapping":"eopf_category" as :

- "eopf_category": "Text(eoproduct)" , for EOProduct.
- "eopf_category": "Text(eocontainer)" , for EOContainer.

Here is an example:


.. code-block:: json

    {
        "data_mapping": [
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


The *source_path* and *accessor_id* are not relevant at this moment, but they should be defined with valid values.
This section is mandatory in a mapping file, and if is missing will raise an exception *'KeyError: attributes' eo_path: /; is not defined in the mapping'*
More on adding metadata to an EOProduct (via *attrs:/:other_metadata* or *attrs:/:stac_discovery*) in :ref:`Adding metadata to an EOProduct <mapping_file_samples_g>`.


Masking and scalling of EOVariables
===================================

For masking and scalling of EOVariables please use the ``mask_and_scale`` transformation. This is separated from the attributes since its actions have a direct impact on the data.

The following attributes can be for masking, none are mandatory:
- fill_value, value to be used as mask for data which is invalid or outside the valid interval. If not provided it will automatically be inferred based on the data type.
- valid_min, the minimum value which is valid, lower values will be masked
- valid_max. the maximym value which is valid, higher values will be masked

.. note::

   The data types of the fill_value, valid_min and valid_max must be compatible with the data type of the data.

The following attributes can be for scalling, none are mandatory:
- add_offset, offset to be added when scalling, or substracted when unscalling
- scale_factor, multiplication factor when scalling, or division factor when unscalling
- eopf_target_dtype, when scalling the data type after conversion can be forced with this attribute. Normally the data type is inferred from the scale scale_factor and/or add_offset


Data type conversion of EOVariables
===================================

Data type conversion can be carried via two attribuytes, ``dtype`` and ``eopf_target_dtype``, as follows:
- ``dtype`` under transform attributes, will convert the the data type to the one specified (using numpy data type conventions). This will be the data type of the data on disk.
- ``eopf_target_dtype`` under transform mask_and_scale, converts the data type only when scalling is applied.

.. note::

   When both ``dtype`` and ``eopf_target_dtype`` are present, ``dtype`` specifies the data type of the packed data (data on disk), while ``eopf_target_dtype`` specifies the
   data type of unpacked data (data in memory) when mask_and_scale is applied.


  .. code-block:: json

    {
        "short_name": "oa01_radiance",
        "target_path": "/measurements/image/oa01_radiance",
        "source_path": "Oa01_radiance.nc:Oa01_radiance",
        "accessor_id": "custom_accessor",
        "transform": {
            "dimensions": [
                "rows",
                "columns"
            ],
            "mask_and_scale": {
                "fill_value": 65535,
                "add_offset": 0.0,
                "scale_factor": 0.01394646,
                "valid_max": 65534,
                "valid_min": 0
                "eopf_target_dtype": "<f2"
            }
            "attributes": {
                "long_name": "TOA radiance for OLCI acquisition band 01",
                "units": "mW.m-2.sr-1.nm-1",
                "dtype": "<u4"
            }
        }
    }

In the example above, the data type will be ``<u4`` (uint32), when scalling not applied. However, when scalling is applied the data type will ``<f2`` (float32).

.. note::

   Due to Xarray issues on the support of various datetime formats, it was decided that all datetime conversions should have as target data type nano-secods (<M8[ns]).
   This also has the benefit the benefit of using one sigle date time format for all Sentinel products.


  .. code-block:: json

        {
            "target_path": "coords:image:time_stamp",
            "source_path": "time_coordinates.nc:time_stamp",
            "accessor_id": "netcdf",
            "transform": {
                "dimensions": [
                    "rows"
                ],
                "mask_and_scale": {
                    "fill_value": -1
                },
                "attributes": {
                    "long_name": "elapsed time since 01 Jan 2000 00:00:00 as time stamp for each row",
                    "standard_name": "time",
                    "dtype": "<M8[ns]",
                    "units": "microseconds since 2000-01-01 00:00:00",
                    "fill_value": -1
                },
                "rechunk": "@#copy{'map':'<SELF[chunk_sizes]>'}#@"
            }
        },

Above their is an example on a propper datetime conversion.
