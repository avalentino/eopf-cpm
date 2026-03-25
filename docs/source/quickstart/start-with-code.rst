.. _start-with-code:

#########################
Quick start with the code
#########################

Let's now start to use the basic functionalities of eopf-cpm:

The main steps are:

#. Setup your configuration

#. Create your first product (:py:class:`~eopf.product.eo_product.EOProduct`) and fill it with groups
   (:py:class:`~eopf.product.eo_group.EOGroup`) and variables (:py:class:`~eopf.product.eo_variable.EOVariable`)

#. Index/read groups and variables of your new EOProduct

#. Apply simple computations on your product variables

#. Write your new product on disk

#. Open an existing product

#. Use an existing processor with your product

Setup the configuration
-------------------------

Before anything let's setup the various cpm :

.. jupyter-execute::

   from eopf import EOConfiguration

   EOConfiguration().logging__level = "DEBUG"
   EOConfiguration().logging__dask_level = "DEBUG"

Create your first product
-------------------------

- As a first step, let's create a new product :

  .. jupyter-execute::

    # The first thing to do is to import the EOProduct module from eopf.product
    from eopf.product import *
    import numpy as np

    # Create an EOProduct and give it a name
    name = "eoproduct.zarr"
    new_eoproduct = EOProduct(name = "start_name")
    # Change the name of the product
    new_eoproduct.name = name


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
    from pathlib import Path
    import json
    from eopf.store.zarr import EOZarrStore
    import eopf.common.constants
    from eopf.common.file_utils import AnyPath
    from eopf.common.temp_utils import EOTemporaryFolder

    # Get a temporary folder to work in
    # It will be automatically deleted at the end of execution
    DIR_TO_WRITE_YOUR_PRODUCT = EOTemporaryFolder().get()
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

-  In case you want to deactivate/control the compression of the output data you can provide a compressor param:

  .. jupyter-execute::

       with EOZarrStore(url=DIR_TO_WRITE_YOUR_PRODUCT, compressor=None).open(
        mode=eopf.common.constants.OpeningMode.CREATE_OVERWRITE, compressor=None
       ) as st:
         # Actually write the product to the store in DIR_TO_WRITE_YOUR_PRODUCT/new_zarr_product_uncomp.zarr
         st["new_zarr_product_uncomp"] = new_eoproduct
        # Path to the .zarray metadata file of the radiance variable
       zarray_path = (
         DIR_TO_WRITE_YOUR_PRODUCT
          / "new_zarr_product_uncomp.zarr"
          / "measurements"
          / "image"
          / "oa1_radiance"
          / ".zarray"
       )
       # Load and display the metadata
       with zarray_path.open() as f:
          zarray_metadata = json.load(f)
       zarray_metadata




Open an existing product
-------------------------

- Let's now open the ``zarr`` product you have just written. Specify the right url (path to your product) and the right store to use
  (here EOZarrStore).

  .. jupyter-execute::

     from eopf.product import EOProduct
     from eopf.store.zarr import EOZarrStore
     import eopf.common.constants

     # input is a product in zarr format on local disk
     input_product_id = "new_product" # select a name for your product
     input_dir = DIR_TO_WRITE_YOUR_PRODUCT / 'new_zarr_product.zarr'

     with EOZarrStore(url=input_dir).open(
         mode=eopf.common.constants.OpeningMode.OPEN
     ) as st:
         new_eoproduct = st.load(input_product_id)
         # You can now read and use you product
         new_eoproduct.tree()

Update an existing zarr product
--------------------------------

- Let's now open the ``zarr`` product you have just written in update mode.
  Specify the right url (path to your product) and the right store to use (here EOZarrStore).
  Update mode allows to add new groups/variables on an existing zarr product.

.. warning::
      As for current implementation will overwrite an existing group or product. No merging strategy implemented


.. jupyter-execute::

        from eopf.product import EOProduct
        from eopf.store.zarr import EOZarrStore
        import eopf.common.constants

        # input is a product in zarr format on local disk
        input_product_id = "new_product" # select a name for your product
        input_dir = DIR_TO_WRITE_YOUR_PRODUCT / 'new_zarr_product.zarr'

        with EOZarrStore(url=input_dir).open(
            mode=eopf.common.constants.OpeningMode.UPDATE
        ) as st:
           st['measurements/image/radiance'] = EOGroup("radiance", variables = { "sensor1" : np.random.randint(0,100,(1024,1024))}
                                                    )

Append to an existing zarr product
----------------------------------

- Let's now open the ``zarr`` product you have just written in append mode.
  Specify the right url (path to your product) and the right store to use (here EOZarrStore).
  Append mode will allow to append new data on the first dimension.

.. warning::
      Append will append on the first dimension of the variable


.. jupyter-execute::

        from eopf.product import EOProduct
        from eopf.store.zarr import EOZarrStore
        import eopf.common.constants

        # input is a product in zarr format on local disk
        input_product_id = "new_product" # select a name for your product
        input_dir = DIR_TO_WRITE_YOUR_PRODUCT / 'new_zarr_product.zarr'

        with EOZarrStore(url=input_dir).open(
            mode=eopf.common.constants.OpeningMode.APPEND
        ) as st:
           st['measurements/image/radiance'] = EOGroup("radiance", variables = { "sensor1" : np.random.randint(0,100,(1024,1024))})



Open a legacy product
------------------------

- To open a legacy product just replace the EOZarrStore with an EOSafeStore. See :ref:`supported_formats` for the list of supported formats :

  .. jupyter-execute::

     from eopf.product import EOProduct
     from eopf.store.safe import EOSafeStore
     import eopf.common.constants

     # input is a product in zarr format on local disk
     input_product_id = "new_product" # select a name for your product
     path_to_safe  = os.path.join(os.getcwd(), 'docs', \
     'source', '_data', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3')

     with EOSafeStore(url=path_to_safe).open(
         mode=eopf.common.constants.OpeningMode.OPEN
     ) as st:
         safe_eoproduct = st.load()
         # You can now read and use you product
         safe_eoproduct.tree()

.. warning::
      The EOSafeStore supports opening legacy SAFE/SEN3 from local and remote s3 storage for Sentinel-1 and Sentinel-3 products. However, for Sentinel-2
      we only support local storage. Thus, the user will need to retrieve to local storage the Sentinel-2 products before opening them.

.. warning::
      The EOSafeStore does not support reading legacy products in zip format. Thus the user will need to ensure unzipping of the products before
      opening them with the EOSafeStore.


- You can then write it to zarr as seen previously



Write your new product in an EOContainer
--------------------------------------------

- To add your new product in an EOContainer and write it to disc use the following snippet :

  .. jupyter-execute::

    from eopf.product import EOContainer

    # Create a container from existing products, key in dict will be the product name
    new_eocontainer = EOContainer.create_from_products("dummy_name",[new_eoproduct])
    # change the name of the container
    new_eocontainer.name = "new_zarr_container"
    # Access container elements
    print(new_eocontainer["new_product"])
    print(new_eocontainer["new_product/measurements"])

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
--------------------------

- Let's now open the ``zarr`` container you have just written. Specify the right url (path to your product) and the right store to use
  (here EOZarrStore). For products in the container you can either open the container and explore the containing products or open directly
  an EOProduct within the container.

  .. jupyter-execute::

     from eopf.product import EOProduct
     from eopf.store.zarr import EOZarrStore
     import eopf.common.constants

     # input is a container in zarr format on local disk
     input_container_id = "new_container" # select a name for your product
     input_container_dir = osp.join(DIR_TO_WRITE_YOUR_PRODUCT, 'new_zarr_container.zarr')

     with EOZarrStore(url=input_container_dir).open(
         mode=eopf.common.constants.OpeningMode.OPEN
     ) as st:
         new_eocontainer = st.load(input_container_id)
         # You can now read and use you product
         new_eocontainer.tree()
         # you can print the available products in this container
         for p in new_eocontainer:
            print(f"Available product: {p}")

     # Opening an EOProduct written on disk which is part of a container
     input_product_dir = osp.join(DIR_TO_WRITE_YOUR_PRODUCT, 'new_zarr_container.zarr', "new_product")

     with EOZarrStore(url=input_product_dir).open(
         mode=eopf.common.constants.OpeningMode.OPEN
     ) as st:
         # name of the folder without .zarr extension
         new_product = st.load('product_inside_container')
         # You can now read and use you product
         new_product.tree()

Use an existing processor with your product
-------------------------------------------

To launch an existing processor, the easiest option is to run a triggering file (that we will call a ``job order``): it is a ``yaml``
file designed to chain the different part of the processors (:py:class:`~eopf.computing.abstract.EOProcessingUnit`).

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

See :ref:`tasktables` for a tasktable example
