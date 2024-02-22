.. _mapping_acessor_tutorial:


How to handle a new legacy product in eopf-cpm ?
================================================

In this first page, let's how to integrate and handle a new input legacy product in eopf-cpm

Before starting , let's define all necessary imports for this section:

.. jupyter-execute::

    import os
    import os.path as osp
    import logging
    from netCDF4 import Dataset
    from typing import TYPE_CHECKING, Any, Iterator, Optional

    import eopf
    from eopf.config.config import EOConfiguration
    from eopf.logging.log import EOLogging
    from eopf.product.eo_variable import EOVariable
    from eopf.store.mapping_factory import EOMappingFactory
    from eopf.accessor import EOAccessor, EOAccessorFactory
    from eopf.common.constants import OpeningMode
    from eopf.formatting.decorators import (
        formatable_method,
        reverse_formatable_method,
        unformatable_method,
    )
    from eopf.accessor.abstract import EOReadOnlyAccessor
    from eopf.exceptions import AccessorNotOpenError

    if TYPE_CHECKING:  # pragma: no cover
        from eopf.product.eo_object import EOObject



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


Now that you know the structure of a mapping file, let's create a simple one for a new product that you want to integrate in eopf-cpm.


How to create your first mapping  file and use it in eopf-cpm ?
===============================================================

Create your first mapping file
------------------------------

Let's say you want to use the following safe product::

    S3A_OL_1_EFR____20220116T092821_20220116T093121_20220117T134858_0179_081_036_2160_LN1_O_NT_002.SEN3

The goal is to integrate this product in the eopf-cpm platform, that's to say to be able to create an EOProduct from this input
product, and then be able to use all eopf-cpm features on this EOProduct (e.g. reading, modifying, applying computation or whole
processors on this EOProduct).

In the frame of this tutorial, we use a simplified version of this product that will only contain one ``netcdf`` file.

The aim is to try to access some variables from the ``netcdf`` file of this product and then create an EOProduct containing
these variables. To do this, let's a very basic mapping file that will allow you to get the variable ``total_ozone`` from
the ``tie_meateo.nc`` file which is inside the safe input product::

.. code-block:: json

    {
        "recognition": {
            "filename_pattern": "test_product.SEN3",
            "product_type": "new_product_type"
        },
        "chunk_sizes": {
            "rows": 1024,
            "columns": 1024
        },
        "data_mapping": [
            {
                "short_name": "total_ozone",
                "target_path": "/conditions/meteo/total_ozone",
                "source_path": "tie_meteo.nc:total_ozone",
                "item_format": "simple_netcdf_accessor",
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
            {
                "short_name": "tp_latitude",
                "target_path": "/coordinates/tiepoint_subgrid/tp_latitude",
                "source_path": "tie_geo_coordinates.nc:latitude",
                "item_format": "simple_netcdf_accessor",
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
                    "fill_value": -2147483648,
                    "long_name": "latitude of tie points",
                    "short_name": "tp_latitude",
                    "dimensions": "tp_rows tp_columns",
                    "scale_factor": 1e-06,
                    "standard_name": "latitude",
                    "units": "degrees_north",
                    "valid_max": 90000000,
                    "valid_min": -90000000,
                    "dtype": "<i8"
                }
            },
            {
                "short_name": "tp_longitude",
                "target_path": "/coordinates/tiepoint_subgrid/tp_longitude",
                "source_path": "tie_geo_coordinates.nc:longitude",
                "item_format": "simple_netcdf_accessor",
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
                    "fill_value": -2147483648,
                    "long_name": "longitude of tie points",
                    "short_name": "tp_longitude",
                    "dimensions": "tp_rows tp_columns",
                    "scale_factor": 1e-06,
                    "standard_name": "longitude",
                    "units": "degrees_east",
                    "valid_max": 180000000,
                    "valid_min": -180000000,
                    "dtype": "<i8"
                }
            }
        ],
        "stac_discovery": {},
        "other_metadata": {},
        "manifest_template_path": {},
        "namespaces": {}
    }

To understand the purpose of each parameter used in your mapping file, please refer to the
:ref:`Mapping file structure <mapping_file_structure>` page. TODO construire la page

Once your mapping file is created, it has to be registered so that eopf-cpm can recognized it.

Register your mapping file in eopf-cpm
--------------------------------------

There are two ways to do it:

- Register your mapping via eopf-cpm configuration: use the "mapping__folder" parameter in your EOConfiguration to register an additional
  mapping folder:

  .. jupyter-execute::

     # Define path to your mapping file
     path_to_mapping_tutorial  = osp.abspath(os.path.join(os.getcwd(), 'docs', 'source', 'developer-guide', 'store-developer-guide', 'tutorial'))
     path_to_mapping_file = osp.join(path_to_mapping_tutorial, 'simple_mapping_file.json')

     import eopf
     EOConfiguration().load_dict({"mapping" : {"folder" : path_to_mapping_tutorial}})

- Create a EOMappingFactory, register your mapping to it and initialize your SafeStore with it as *mapping_factory*

  .. jupyter-execute::

        my_mapping_factory = EOMappingFactory()
        my_mapping_factory.register_mapping(path_to_mapping_file)

How to implement a new accessor ?
=================================

The first step to implement your accessor is to create a new class which unherits from the  :py:class:`~eopf.accessor.abstract.EOAccessor`
abstract class which represents an abstract accessor representation to access a specific data. In this case, you will have to implement
the different methods of this class in your accessor.
However, if you just want to create an accessor that will read some data, your class can instead unherits from
the :py:class:`~eopf.accessor.abstract.EOReadOnlyAccessor` (that's what we'll do in our example): in this case, you don't need to implement
the :py:meth:`~eopf.accessor.abstract.EOReadOnlyAccessor.write_attrs` method.


Create your accessor
--------------------

Let's fist set a debug level for our logging in your eopf-cpm configuration

.. jupyter-execute::

    eopf.EOLogging().setup_basic_config(level=logging.DEBUG)


Let's first create the structure of your new accessor:


.. jupyter-execute::

    @EOAccessorFactory.register_accessor("simple_netcdf_accessor")
    class simple_netcdf_accessor(EOReadOnlyAccessor):
        """
        Simple example of accesssor to retrieve a specific variable from a netcdf file contained in the following Safe
        product: S3A_OL_1_EFR____20220116T092821_20220116T093121_20220117T134858_0179_081_036_2160_LN1_O_NT_002.SEN3
        """
        # docstr-coverage: inherited
        def __init__(self, url: str, **kwargs: Any) -> None:
            """
            Initialization step for our accessor
            """
            pass
        # docstr-coverage: inherited
        def open(self, mode: OpeningMode = OpeningMode.OPEN, **kwargs: Any) -> "EOAccessor":
            """
            Method to open the netcdf dataset contained in the file
            """
            pass

        # docstr-coverage: inherited
        @formatable_method()
        def __getitem__(self, key: str) -> "EOObject":
            """
            Get a specific item from the input file (here we want to extract a variable from a netcdf file contained in our safe product)
            """
            pass

        # docstr-coverage: inherited
        def __len__(self) -> int:
            """
            Get the length of your data
            """
            pass

        # docstr-coverage: inherited
        @unformatable_method()
        def is_group(self, path: str) -> bool:
            """
            Check if the given path under root corresponding to a group representation
            """
            pass

        # docstr-coverage: inherited
        @unformatable_method()
        def is_variable(self, path: str) -> bool:
            """
            Check if the given path under root corresponding to a variable representation
            """
            pass

        # docstr-coverage: inherited
        @unformatable_method()
        def iter(self, path: str) -> Iterator[str]:
            """
            Iterate over the given path
            """
            pass

First of all, your accessor need to implement a set of mandatory methods : TODO trouver les méthodes obligatoires







TODO A REDIGER:

- Création d'un nouveau store seulement dans le cas ou l'utilisateur veut définir un nouveau format de stockage pour les EOProduct quickly
  n'existe pas dans eopf-cpm. Pour cela, il doit implémenter les méthodes de la classe EOProductStore dans abstract.py

- Expliquer le lien fait avec les dimensions du produit
- Création d'un nouvel accesseur: enregistrer l'accessor dans l'accessorFactory, renseigner l'ID dans le fichier de mapping

- L'accessorFactory parcourt les accesseurs et regarde quel accesseur est capable de gérer ce fichier de mapping en particulier

- Enregistrer le nouveau fichier de mapping -> regarder la section -> dynamically register mappping dans la doc:
  le mapping est entierement géré dans le EOSafeStore

- L'accessor est enregistré à l'import (grâce au @)

- Un accesseur renvoie soit une EOVariable ou soit un EOGroup en fonction de ce que l'on veut renvoyer

- In order to register your newly created accessor, you have to add the following decorator at the beginning of the class::

- Infos sur chaque accesseur est stocké dans un dict, puis on choisit le bon accessor en regardant l'EOpath qui matche
  (et non pas l'accessor id)



  @EOAccessorFactory.register_accessor("your_accessor_id")

  Then, you also have to add your new accessor in the list of accessors to import in
  ``path-to-eopf-cpm/eopf/accessor/__init__.py``
