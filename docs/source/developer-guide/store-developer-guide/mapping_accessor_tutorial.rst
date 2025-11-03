.. _mapping_acessor_tutorial:


How to handle a new legacy product in eopf-cpm ?
================================================

In this first page, let's how to integrate and handle a new input legacy product in eopf-cpm. This tutorial follows two main steps:

- Implement a new mapping file for your legacy product
- Implement a new accessor to retrieve a specific variable from your legacy product

Before starting , let's define all necessary imports and input paths:

.. jupyter-execute::

    import os
    import os.path as osp
    import logging
    from netCDF4 import Dataset
    from typing import TYPE_CHECKING, Any, Iterator, Optional

    # eopf-cpm modules
    import eopf
    from eopf.config.config import EOConfiguration
    from eopf.logging.log import EOLogging
    from eopf.product.eo_variable import EOVariable
    from eopf.store.mapping_factory import EOPFMappingFactory
    from eopf.store.mapping_manager import EOPFMappingManager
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

    # Define input path
    path_to_mapping_tutorial = osp.abspath(os.path.join(os.getcwd(), 'docs', 'source', \
	                           'developer-guide', 'store-developer-guide', 'tutorial_inputs'))


Let's first create a simple mapping file for a new product that you want to integrate in eopf-cpm.


How to create your first mapping  file and use it in eopf-cpm ?
===============================================================

Create your first mapping file
------------------------------

Let's say you want to use the following safe product:

.. jupyter-execute::
   :hide-code:

    path = osp.join(path_to_mapping_tutorial, 'test_product.SEN3')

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


The goal is to integrate this product in the eopf-cpm platform, that's to say to be able to create an EOProduct from this input
product, and then use all eopf-cpm features on this EOProduct (e.g. reading, modifying, applying computation or whole
processors on this EOProduct).

In the frame of this tutorial, we use a simplified version of this product that will only contain one ``netcdf`` file.

The aim is to try to access some variables from the ``netcdf`` file of this product and then create an EOProduct containing
these variables. To do this, let's a very basic mapping file that will allow you to get the variable ``total_ozone`` from
the ``tie_meateo.nc`` file which is inside the safe input product:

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
                    },
                    "attributes": {
                        "fill_value": -1.0,
                        "coordinates": "tp_latitude tp_longitude",
                        "long_name": "total columnar ozone content",
                        "standard_name": "atmosphere_mass_content_of_ozone",
                        "dimensions": "tp_rows tp_columns",
                        "units": "kg.m-2",
                        "dtype": "<f4",
                        "valid_max": 100.0,
                        "valid_min": 0.0
                    },
                    "rechunk": "@#copy{'map':'<SELF[chunk_sizes]>'}#@"
                }
            },
            {
                "target_path": "coords:tp_latitude",
                "source_path": "tie_geo_coordinates.nc:latitude",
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
                    },
                    "attributes": {
                        "fill_value": -2147483648,
                        "long_name": "latitude of tie points",
                        "dimensions": "tp_rows tp_columns",
                        "scale_factor": 1e-06,
                        "standard_name": "latitude",
                        "units": "degrees_north",
                        "valid_max": 90000000,
                        "valid_min": -90000000,
                        "dtype": "<f8"
                    },
                    "rechunk": "@#copy{'map':'<SELF[chunk_sizes]>'}#@"
                }
            },
            {
                "target_path": "coords:tp_longitude",
                "source_path": "tie_geo_coordinates.nc:longitude",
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
                    },
                    "attributes": {
                        "fill_value": -2147483648,
                        "long_name": "longitude of tie points",
                        "dimensions": "tp_rows tp_columns",
                        "scale_factor": 1e-06,
                        "standard_name": "longitude",
                        "units": "degrees_east",
                        "valid_max": 180000000,
                        "valid_min": -180000000,
                        "dtype": "<f8"
                    },
                    "rechunk": "@#copy{'map':'<SELF[chunk_sizes]>'}#@"
                }
            }
        ],
        "stac_discovery": {},
        "other_metadata": {},
        "manifest_template_path": {},
        "namespaces": {}
    }

To better understand the purpose of each parameter used in your mapping file, please refer to the
:ref:`Mapping file structure <mapping_file_structure>` page.

Once your mapping file is created, it has to be registered so that eopf-cpm can recognised it. As explained at the extend
of the :ref:`Mapping file structure <mapping_file_structure>` page, there are two ways to do it. Here we use the second way:

.. jupyter-execute::

    path_to_mapping_file = osp.join(path_to_mapping_tutorial, 'simple_mapping_file.json')
    my_mapping_factory = EOPFMappingFactory()
    my_mapping_factory.register_mapping(path_to_mapping_file)

    my_mapping_manager = EOPFMappingManager(mapping_factory=my_mapping_factory)

|

How to implement a new accessor ?
=================================

The first step to implement your accessor is to create a new class which inherits from the  :py:class:`~eopf.accessor.abstract.EOAccessor`
abstract class which represents an abstract accessor representation to access a specific data. In this case, you will have to implement
the different methods of this class in your accessor.
However, if you just want to create an accessor that will read some data, your class can instead inherits from
the :py:class:`~eopf.accessor.abstract.EOReadOnlyAccessor` (that's what we'll do in our example): in this case, you don't need to implement
the :py:meth:`~eopf.accessor.abstract.EOReadOnlyAccessor.write_attrs` method.


Create your accessor
--------------------

Let's first create the structure of your new accessor:

.. jupyter-execute::

    @EOAccessorFactory.register_accessor("simple_netcdf_accessor")
    class simple_netcdf_accessor(EOReadOnlyAccessor):
        """
        Simple example of accesssor to retrieve a specific variable from a netcdf file contained in the following Safe
        product: S3A_OL_1_EFR____20220116T092821_20220116T093121_20220117T134858_0179_081_036_2160_LN1_O_NT_002.SEN3
        """
        # docstr-coverage: inherited
            # docstr-coverage: inherited
        def __init__(self, url: str, **kwargs: Any) -> None:
            """
            Initialization step for our accessor

            Parameters
            ----------
            url: str
            kwargs: intialize parameters of our accessor
            """
            super().__init__(url)

            # Define your eopf-cpm logger
            self.LOGGER = EOLogging().get_logger(name="eopf.accessor.netcdf_accessors")
            self._root: Optional[Dataset] = None

        # docstr-coverage: inherited
        def open(self, mode: OpeningMode = OpeningMode.OPEN, **kwargs: Any) -> "EOAccessor":
            """
            Method to open the netcdf dataset contained in the file

            Parameters
            ----------
            mode: OpeningMode.OPEN
                Operattion type on your product
            kwargs:
                other parameters
            """
            # Read the netCDF dataset in memory
            self._ds = Dataset(self.url, mode="r")

        # docstr-coverage: inherited
        @formatable_method()
        def __getitem__(self, key: str) -> "EOObject":
            """
            Get a specific item from the input file (here we want to extract a variable
            from a netcdf file contained in our safe product)

            Parameters
            ----------
            key: str
                key of the variable you want to recover

            Returns
            -------
            EOVariable created from the revovered data
            """
            data = self._ds[key]
            return EOVariable(data=data, dims=data.dimensions)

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

|

First of all, your accessor need to implement a set of mandatory methods
(consult :py:class:`~eopf.accessor.abstract.EOAccessor` to see which methods need to be implemented)

For this tutorial, we only implemented the following methods:
- ``__init__``: initialize a logging eopf-cpm configuration
- ``__open__``: open the ``netcdf`` file as a dataset
- ``__getitem__``: extract the variable from the netcdf dataset and create an EOVariable containing this data


Once your accessor is implemented, you need to register it in eopf-cpm. There are two steps to do it:

#. Add the following decorator at the beginning of the definition of your accessor class and set it with an identifier:

   .. code-block:: python

      @EOAccessorFactory.register_accessor("your_accessor_identifier")
      class simple_netcdf_accessor(EOReadOnlyAccessor):
        ...

   This identifier will be used in the ``item_format`` attribute of the mapping file to be able to identify which
   accessor the EOSafeStore will use in order to retrieve the current variable.

#. Import your accessor (the name of the class representing your accessor) in your code. For example, if your accessor
   (here ``simple_netcdf_accessor``) is located in a script ``new_accessor.py`` and you want to import it from a script
   located on the same folder, do the following:

   .. code-block:: python

      from new_accessor import simple_netcdf_accessor


We now have our input product and its associated mapping file and accessor. Let's now try to use them in order to create
a new EOProduct:

.. jupyter-execute::

    # Path to your input safe product
    url_to_safe_product = osp.join(
        path_to_mapping_tutorial,
        "test_product.SEN3",
    )

    # Create and then open a new EOProduct based on your mapping file and your custom accessor
    product = eopf.EOProduct(
    "test",

    )
    product = eopf.EOSafeStore(url=url_to_safe_product,mapping_manager=my_mapping_manager,).open().load("test")

In the above snippet, a new EOProduct was created with all necessary parameters, i.e. the storage_driver corresponding to the
EOSafeStore, the input path to the Safe product and the mapping_factory corresponding to the path of your mapping file.

After opening the product, we want to check if our accessor retrieved well the data and then if the EOSafeStore generated well
the resulting EOProduct. Let's visualise the ``/conditions/meteo/total_ozone`` variable in our new EOProduct:

.. jupyter-execute::

    # Let's check that your new variable is created in your EOProduct
    print(product["conditions/meteo/total_ozone"])

You can see that our new EOProduct has been well created and the variable retrieved by our custom accessor has been added to the product.
