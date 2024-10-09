.. _start-with-code:

#########################
Quick start with the code
#########################

Let's now start to use the basic functionalities of eopf-cpm:

The main steps are:

#. Create your first product (:py:class:`~eopf.product.eo_product.EOProduct`) and fill it with groups
   (:py:class:`~eopf.product.eo_group.EOGroup`) and variables (:py:class:`~eopf.product.eo_variable.EOVariable`)

#. Index/read groups and variables of your new EOProduct

#. Apply simple computations on your product variables

#. Write your new product on disk

#. Open an existing product

#. Use an existing processor with your product


Create your first product
-------------------------

- As a first step, let's create a new product :

  .. jupyter-execute::

    # The first thing to do is to import the EOProduct module from eopf.product
    from eopf.product import *
    import numpy as np

    # Create an EOProduct and give it a name
    name = "eoproduct.zarr"
    new_eoproduct = EOProduct(name = name)


- Now that your product is created, you can add some groups (:py:class:`~eopf.product.eo_group.EOGroup`),
  subgroups (same class :py:class:`~eopf.product.eo_group.EOGroup`) and variables (:py:class:`~eopf.product.eo_variable.EOVariable`):

  .. jupyter-execute::

     # Add mandatory groups to this empty product
     # Create a top level common structure by adding
     # measurements, quality and conditions groups to our product
     new_eoproduct['measurements'] = EOGroup() # Mandatory group

     # Set variables
     new_eoproduct['measurements/image/oa1_radiance'] = EOVariable(data = np.random.randint(0,65535,(1024,1024)))
     # By giving directly the data it will create automatically an EOVariable from it
     new_eoproduct['measurements/image/sensor1'] = np.random.randint(0,100,(1024,1024))
     new_eoproduct['measurements/image/sensor2'] = np.random.randint(0,100,(1024,1024))
     new_eoproduct["measurements/orphans/orphans_oa03_radiance"] = \
         EOVariable(data = np.random.randint(0,65535,(1024,1024)))
     # add attributes to your product
     new_eoproduct.attrs["stac_discovery"] = {
                "properties": {
                    "product:type": "S02MSIL1C",
                    "start_datetime": "2021-01-01T01:01:01",
                    "end_datetime": "2021-01-01T01:01:01",
                    "platform": "S2B",
                    "sat:relative_orbit": 128,
                    "product:timeline": "NR",
                },
            }

     # Check if your new product is valid (it should be the case if it contains
     # mandatory groups)
     new_eoproduct.is_valid()

- To be valid, your product should at least contain groups ``measurements``. You can also directly automatically create a valid
  product using the :py:meth:`~eopf.product.conveniences.init_product`:

  .. jupyter-execute::

     from eopf.product.conveniences import init_product
     valid_product: EOProduct = init_product("product_test")

- You can now access and navigate in the structure of your entire product:

  .. jupyter-execute::

     new_eoproduct


Index/read groups and variables of your new EOProduct
-----------------------------------------------------

- To access a specific group or variable in your product, type one of the following:

  .. jupyter-execute::

     # First method for indexing
     new_eoproduct["measurements/image/oa1_radiance"]

     # Second method for indexing
     new_eoproduct.measurements.image.oa1_radiance

  You can then navigate in the different groups and variables of your product

Apply simple computations on your product variables
---------------------------------------------------

- You can apply common operators on your variables:

  .. jupyter-execute::

     sensor1 = new_eoproduct.measurements.image.sensor1
     sensor1 += sensor1
     sensor1 = sensor1 / 255.0
     sensor1 = sensor1 - (sensor1 / 2)
     sensor1.compute()

  .. note::

     Since eopf-cpm variables use Dask arrays, you have to launch the :py:meth:`~eopf.product.eo_variable.EOVariable.compute` method
     to launch the previous computations. For more information on how to use Dask, please consult :ref:`dask` section.

- You can also plot your array variables:

  .. jupyter-execute::

    new_eoproduct['measurements/image/oa1_radiance'].plot()


Write your new product on disk (zarr format)
--------------------------------------------

- To write your new product in ``zarr`` format on disk, call the method :py:meth:`~eopf.store.zarr.EOZarrStore.open`
  the path where you want to create your product and the writing mode (that you can select from :py:class:`~eopf.common.constants.OpeningMode`).
  Use the following snippet to write your product:

  .. jupyter-execute::

    import os
    import os.path as osp

    # The first thing to do is importing the desired Store
    from eopf.store.zarr import EOZarrStore
    import eopf.common.constants

    # Edit the following path
    DIR_TO_WRITE_YOUR_PRODUCT  = osp.abspath(os.path.join(os.getcwd(), 'docs', 'build'))
    # write an EOProduct in zarr format
    # Edit url with an existing path to make it work
    # Edit the opening mode
    with EOZarrStore(url=DIR_TO_WRITE_YOUR_PRODUCT).open(
        mode=eopf.common.constants.OpeningMode.CREATE_OVERWRITE
    ) as st:
        # Actually write the product to the store in DIR_TO_WRITE_YOUR_PRODUCT/new_zarr_product.zarr
        st["new_zarr_product"] = new_eoproduct
        # the store will be automatically closed as it is a context manager
        # but you can manually use st.close()


Open an existing product
------------------------

- Let's now open the ``zarr`` product you have just written. Specify the right url (path to your product) and the right store to use
  (here EOZarrStore). ZarrStore allows 2 ways of product opening : full path to the .zarr folder and parent dir of .zarr products

  .. jupyter-execute::

     from eopf.product import EOProduct
     from eopf.store.zarr import EOZarrStore
     import eopf.common.constants

     # input is a product in zarr format on local disk
     input_product_id = "new_product" # select a name for your product
     input_dir = osp.join(DIR_TO_WRITE_YOUR_PRODUCT, 'new_zarr_product.zarr')

     with EOZarrStore(url=input_dir).open(
         mode=eopf.common.constants.OpeningMode.OPEN
     ) as st:
         new_eoproduct = st.load(input_product_id)
         # You can now read and use you product
         new_eoproduct.tree()

     # Opening with the parent dir
     input_dir = osp.join(DIR_TO_WRITE_YOUR_PRODUCT)

     with EOZarrStore(url=input_dir).open(
         mode=eopf.common.constants.OpeningMode.OPEN
     ) as st:
         # name of the folder without .zarr extension
         new_eoproduct = st.load('new_zarr_product')
         # You can now read and use you product
         new_eoproduct.tree()
         # This also works
         new_eoproduct = st['new_zarr_product']
         # you can print the available products in this folder
         for p in st:
            print(f"Available product: {p}")

Write your new product in an EOContainer
--------------------------------------------

- To add your new product in an EOContainer and write it to disc use the following snippet :

  .. jupyter-execute::

    from eopf.product import EOContainer

    # Create a container from existing products, key in dict will be the product name
    new_eocontainer = EOContainer.create_from_products("new_zarr_container",[new_eoproduct])
    # Container will copy the product attributes
    print(new_eocontainer.attrs)

     # Edit the following path
    DIR_TO_WRITE_YOUR_PRODUCT  = osp.abspath(os.path.join(os.getcwd(), 'docs', 'build'))
    # write an EOProduct in zarr format
    # Edit url with an existing path to make it work
    # Edit the opening mode
    with EOZarrStore(url=DIR_TO_WRITE_YOUR_PRODUCT).open(
        mode=eopf.common.constants.OpeningMode.CREATE_OVERWRITE
    ) as st:
        # Actually write the product to the store in DIR_TO_WRITE_YOUR_PRODUCT/new_zarr_container.zarr
        st["new_zarr_container"] = new_eocontainer
        # the store will be automatically closed as it is a context manager
        # but you can manually use st.close()

Open an existing container
------------------------

- Let's now open the ``zarr`` container you have just written. Specify the right url (path to your product) and the right store to use
  (here EOZarrStore). ZarrStore allows 2 ways of product opening : full path to the .zarr folder and parent dir of .zarr products

  .. jupyter-execute::

     from eopf.product import EOProduct
     from eopf.store.zarr import EOZarrStore
     import eopf.common.constants

     # input is a product in zarr format on local disk
     input_container_id = "new_container" # select a name for your product
     input_dir = osp.join(DIR_TO_WRITE_YOUR_PRODUCT, 'new_zarr_container.zarr')

     with EOZarrStore(url=input_dir).open(
         mode=eopf.common.constants.OpeningMode.OPEN
     ) as st:
         new_eocontainer = st.load_container(input_product_id)
         # You can now read and use you product
         new_eocontainer.tree()

     # Opening with the parent dir
     input_dir = osp.join(DIR_TO_WRITE_YOUR_PRODUCT)

     with EOZarrStore(url=input_dir).open(
         mode=eopf.common.constants.OpeningMode.OPEN
     ) as st:
         # name of the folder without .zarr extension
         new_eocontainer = st.load_container('new_zarr_container')
         # You can now read and use you product
         new_eocontainer.tree()
         # you can print the available products in this container
         for p in new_eocontainer:
            print(f"Available product: {p}")


Use an existing processor with your product
-------------------------------------------

To launch an existing processor, the easiest option is to run a triggering file (that we will call a ``job order``): it is a ``yaml``
file designed to chain the different part of the processors (:py:class:`~eopf.computing.abstract.EOProcessingUnit` and
:py:class:`~eopf.computing.abstract.EOProcessingStep`).

In order to have a concrete example, we advise you to launch the
`S2-MSI-L1  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_ processor (which is a demonstration
of an eopf-cpm prototype) using a triggering file.
To do that, you first need to install the prototype and download the input data by following the instructions of the
`S2 prototype user manual <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/-/blob/main/docs/user_manual_s2_proto.md?ref_type=heads>`_

Once the S2 prototype is installed, let's proceed with the following step:

- First let's open the S2 prototype triggering file: you can find this file in the
  ``eopf_triggering/triggering_proto_s2.yaml`` folder of the
  `S2-MSI-L1 prototype  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_.
  It is a ``yaml`` file which contains all necessary parameters (e.g. processing units to use, inputs and outputs to provide,..)
  that you need to launch a processor.
  You can go through each parameter of this file: each of them has a comment describing its use.

- To launch th S2 prototype, you will need to edit the different paths of the triggering file with your custom path
  and define environment variables present in the file.

- Once you have edited the triggering file, let's launch the S2-MSI processor with the following command:

  .. code-block:: bash

     eopf trigger local path/to/triggering_proto_s2.yaml

  The S2-MSI-processor now runs for a few minutes. Once finished, you can retrieve the output product
  on the path that you specified in the ``output_products`` field of the triggering file.

  You now know how to launch an existing processor !

  If you need more information on how to edit and use a triggering file, please consult the :ref:`triggering <triggering-usage>`

Processor TaskTables
--------------------

Master processors provides Tasktables associated with their running mode available.
These tasktables will provide the list of requested inputs and Adfs to run a processor in the selected mode.
Selection rules are expressed in cql2-json as in STAC catalog requests.


  .. jupyter-execute::

    from eopf.computing.utils import EOExtractRoiUnit

    modes = EOExtractRoiUnit.get_available_modes()
    default_mode = EOExtractRoiUnit.get_default_mode()
    tasktable = EOExtractRoiUnit.get_tasktable_description(default_mode)


A command line is also available:

    .. code-block:: bash

        eopf trigger tasktable "eopf.computing.utils"  EOExtractRoiUnit

        eopf trigger tasktable --help
        >> Usage: eopf trigger tasktable [OPTIONS] MODULE_NAME PU_NAME
        >> Request the tasktable description from module_name/pu_name
        >> Args:
        >>   module_name = python module to load the ProcessingUnit from
        >>   pu_name = python ProcessingUnit
        >>   --output-file = File to write tasktable to
        >>   --mode = Processing mode to request the tasktable
        >>   --list-mode = List the available mode for the ProcessingUnit and exit ( no
        >>                 Tasktable in this case)
        >>   --list-params = List the parameters for the ProcessingUnit and exit ( no
        >>                 Tasktable in this case)
        >> Options:
        >> --output-file PATH
        >> --mode TEXT
        >> --list-mode
        >> --list-params
        >> --help              Show this message and exit.

Example:

    .. code-block:: json

        {
            "version": "06.17",
            "processor_name": "S03OLCEFR",
            "input_products": [
                {
                    "mode": "always",
                    "mandatory": true,
                    "name": "l0",
                    "alternatives": [
                        {
                            "order": "1",
                            "stac_query": {
                                "filter-lang": "cql2-json",
                                "filter": {
                                    "op": "and",
                                    "args": [
                                        {
                                            "op": "=",
                                            "args": [
                                                {
                                                    "property": "product_type"
                                                },
                                                "{local_variables.product_type}"
                                            ]
                                        },
                                        {
                                            "op": "t_intersects_offset",
                                            "args": [
                                                {
                                                    "property": "start_datetime"
                                                },
                                                {
                                                    "interval": [
                                                        "{global_variables.start_datetime}",
                                                        "{global_variables.end_datetime}"
                                                    ]
                                                },
                                                {
                                                    "start_offset": "{local_variables.dTa}"
                                                },
                                                {
                                                    "end_offset": "{local_variables.dTb}"
                                                }
                                            ]
                                        }
                                    ]
                                },
                                "sortby": [
                                    {
                                        "field": "start_datetime",
                                        "direction": "desc"
                                    }
                                ],
                                "limit": 3
                            },
                            "local_variables": {
                                "product_type": "S3OLCL0_",
                                "dTa": -1000,
                                "dTb": 10800
                            },
                            "validation_rules": {
                                "minimum_products": 1,
                                "duplication": false
                            }
                        }
                    ]
                }
            ],
            "input_adfs": [
                {
                    "mode": "always",
                    "mandatory": true,
                    "name": "ecmwf",
                    "alternatives": [
                        {
                            "order": "1",
                            "stac_query": {
                                "filter-lang": "cql2-json",
                                "filter": {
                                    "op": "and",
                                    "args": [
                                        {
                                            "op": "=",
                                            "args": [
                                                {
                                                    "property": "product_type"
                                                },
                                                "{local_variables.product_type}"
                                            ]
                                        },
                                        {
                                            "op": "t_intersects_offset",
                                            "args": [
                                                {
                                                    "property": "start_datetime"
                                                },
                                                {
                                                    "interval": [
                                                        "{global_variables.start_datetime}",
                                                        "{global_variables.end_datetime}"
                                                    ]
                                                },
                                                {
                                                    "start_offset": "{local_variables.dTa}"
                                                },
                                                {
                                                    "end_offset": "{local_variables.dTb}"
                                                }
                                            ]
                                        }
                                    ]
                                },
                                "sortby": [
                                    {
                                        "field": "start_datetime",
                                        "direction": "desc"
                                    }
                                ],
                                "limit": 3
                            },
                            "local_variables": {
                                "product_type": "ADF_ECMWA_",
                                "dTa": 0,
                                "dTb": 0
                            },
                            "validation_rules": {
                                "minimum_products": 1,
                                "duplication": false
                            }
                        }
                    ]
                }
            ],
            "global_variables": {
                "start_datetime": "2024-09-27T00:00:00.000Z",
                "end_datetime": "2024-09-27T12:00:00.000Z"
            },
            "output_products": [
                {
                    "name": "olcefr",
                    "product_type": "S03OLCEFR"
                }
            ]
        }
