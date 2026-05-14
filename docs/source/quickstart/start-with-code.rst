.. _start-with-code:

#########################
Quick start with the code
#########################

Let's now start to use the basic functionalities of eopf-cpm:

The main steps are:

#. Setup your configuration

#. Create your first product (xarray DataTree) and fill it with groups and data

#. Index/read groups and variables

#. Apply simple computations on your product variables

#. Write your new product on disk

#. Open an existing product

#. Use an existing processor with your product

Setup the configuration
-------------------------

Before anything let's setup the various cpm :

.. jupyter-execute::

   from eopf import EOConfiguration
   from eopf.logging import set_dask_log_level

   EOConfiguration().logging__dask_level = "DEBUG"
   set_dask_log_level(EOConfiguration().logging__dask_level)

``logging__level`` is not set here because it is no longer enforced globally.
``logging__dask_level`` is also not applied automatically outside triggering,
so the example calls :func:`~eopf.logging.log.set_dask_log_level` explicitly.
Configure Python logging explicitly with :mod:`logging` or the helpers in
:mod:`eopf.logging`.

Create your first product
-------------------------

- As a first step, let's create a new product using the simplest V3 path:

  .. jupyter-execute::

    from eopf.product.conveniences import init_datatree
    import numpy as np
    from eopf.common.constants import EOPRODUCT_CATEGORY,EOCONTAINER_CATEGORY
    from xarray import DataTree, Dataset, DataArray

    # Create a valid product root and give it a name
    name = "eoproduct"
    new_eoproduct = init_datatree(name)


- Now that your product is created, you can add some groups (xarray DataTree),
  and variables (Dataset or DataArray):

  .. jupyter-execute::

     # Add mandatory groups to this empty product
     # Create a top level common structure by adding
     # measurements, quality and conditions groups to our product
     new_eoproduct['measurements'] = DataTree() # Mandatory group

     # Set variables
     new_eoproduct['measurements/image/oa1_radiance'] = DataArray(data = np.random.randint(0,65535,(1024,1024)))
     new_eoproduct['measurements/image/sensor1'] = DataArray(data = np.random.randint(0,100,(1024,1024)))
     new_eoproduct['measurements/image/sensor2'] = DataArray(data = np.random.randint(0,100,(1024,1024)))
     new_eoproduct["measurements/orphans/orphans_oa03_radiance"] = \
         DataArray(data = np.random.randint(0,65535,(1024,1024)))
     # add attributes to your product
     new_eoproduct.attrs["stac_discovery"] = {
                "properties": {
                    "product:type": "S02MSIL1C",
                    "processing:version": "1.0.0",
                    "start_datetime": "2021-01-01T01:01:01",
                    "end_datetime": "2021-01-01T01:01:01",
                    "platform": "S2B",
                    "sat:relative_orbit": 128,
                    "product:timeline": "NR",
                },
            }
     new_eoproduct.cpm.declare_as_product()
     # Add your processor to the list of software entry
     from eopf.product.product_stac_convention import StacProductConvention

     StacProductConvention.add_processing_software_entry(
         new_eoproduct,
         "MyProcessor",
         "1.0.0",
     )

     # Check if your new product is valid (it should be the case if it contains
     # mandatory groups)
     new_eoproduct.cpm.is_valid()

- ``init_datatree`` is the recommended entry point for beginners because
  it creates the mandatory EOProduct root structure for you. At the
  moment this means ensuring the ``measurements`` node exists. If you
  need lower level control, you can still build a ``DataTree`` manually
  and then declare it explicitly as product or container:

  .. jupyter-execute::

     from eopf.product.conveniences import init_datatree
     valid_product: DataTree = init_datatree("product_test")

  .. jupyter-execute::

     manual_product = DataTree(name="manual_product")
     manual_product.cpm.declare_as_product()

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

     Since Xarray variables use Dask arrays, you have to launch the `compute` method
     to launch the previous computations. For more information on how to use Dask, please consult :ref:`dask-guide` section.

- You can also plot your array variables:

  .. jupyter-execute::

    new_eoproduct['measurements/image/oa1_radiance'].plot()


Write your new product on disk (zarr format)
--------------------------------------------

- To write your new product in ``zarr`` format on disk, call :py:func:`~eopf.store.writer_dispatcher.write_datatree`
  the path where you want to create your product and the writing mode (from :py:class:`~eopf.common.constants.OpeningMode` that is just a literal enum for standard `w` etc).
  Use the following snippet to write your product:

  .. jupyter-execute::

    import os
    import os.path as osp

    # Import the high-level writer
    from eopf.store.writer_dispatcher import write_datatree
    from pathlib import Path
    import json
    import eopf.common.constants
    from eopf.common.file_utils import AnyPath
    from eopf.common.temp_utils import EOTemporaryFolder

    # Get a temporary folder to work in
    # It will be automatically deleted at the end of execution
    DIR_TO_WRITE_YOUR_PRODUCT = EOTemporaryFolder().get()
    FILE_TO_WRITE_YOUR_PRODUCT = DIR_TO_WRITE_YOUR_PRODUCT / "new_zarr_product.zarr"
    # Write a DataTree in Zarr format
    # AnyPath can't be passed to datatree functions due to xarray incompatibility
    url, params = FILE_TO_WRITE_YOUR_PRODUCT.get_url_and_params()
    # You can either call write_datatree
    # write_datatree(new_eoproduct, url)
    # Or call the accessor helper directly
    new_eoproduct.cpm.to_zarr(url)
    # Or use Xarray directly, but you lose CPM defaults
    # new_eoproduct.to_zarr(url)




-  In case you want to deactivate/control the compression of the output data you can provide a compressor param:

  .. jupyter-execute::

       FILE_TO_WRITE_YOUR_PRODUCT = DIR_TO_WRITE_YOUR_PRODUCT / "new_zarr_product_uncomp.zarr"
       url, params = FILE_TO_WRITE_YOUR_PRODUCT.get_url_and_params()
       write_datatree(new_eoproduct, url, engine="cpm_zarr", encoding={}, default_codec=None,zarr_format=2)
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

- Let's now open the ``zarr`` product you have just written. In V3,
  ``open_datatree`` is the public entry point and will automatically
  resolve the right reader in most cases. You can still force an
  ``engine`` when needed.

  .. jupyter-execute::

     from eopf import open_datatree

     # input is a product in zarr format on local disk
     input_product_id = "new_product" # select a name for your product
     input_dir = DIR_TO_WRITE_YOUR_PRODUCT / 'new_zarr_product.zarr'
     url, params = input_dir.get_url_and_params()
     new_eoproduct = open_datatree(input_dir.get_url_and_params()[0])
     # You can now read and use you product
     new_eoproduct

.. note::

    By default the reading on an S3 bucket of a Zarr using the "cpm_zarr" engine will use obstore. You can deactivate it using the "use_obstore" flag on open_datatree

Update/Append to an existing zarr product
--------------------------------------------

- This is handled by xarray datatree writing `to_zarr` see xarray documentation


Open a legacy product
------------------------

- To open a legacy product, use ``open_datatree``. It will detect a SAFE
  product and select the matching reader.
  See :ref:`supported_formats` for the list of supported formats :

  .. jupyter-execute::

     from eopf import open_datatree

     # input is a product in zarr format on local disk
     input_product_id = "new_product" # select a name for your product
     path_to_safe  = os.path.join(os.getcwd(), 'docs', \
     'source', '_data', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3')

     safe_eoproduct = open_datatree(path_to_safe)
     # You can now read and use you product
     safe_eoproduct

.. warning::
      The EODataTreeSafeReader supports opening legacy SAFE/SEN3 from local and remote s3 storage for Sentinel-1 and Sentinel-3 products. However, for Sentinel-2
      we only support local storage. Thus, the user will need to retrieve to local storage the Sentinel-2 products before opening them.

.. warning::
      The EODataTreeSafeReader does not support reading legacy products in zip format. Thus the user will need to ensure unziping of the products before
      opening them with the EODataTreeSafeReader.


- You can then write it to zarr as seen previously



Write your new product as a container
--------------------------------------------

- To add your new product in an container DataTree and write it to disc use the following snippet :

  .. jupyter-execute::

    # Create a container from existing products, key in dict will be the product name
    new_eocontainer = DataTree(name="dummy_name",children={input_product_id:new_eoproduct})
    # change the name of the container
    new_eocontainer.name = "new_zarr_container"
    # Declare it as container
    new_eocontainer.cpm.product_kind = EOCONTAINER_CATEGORY
    # Access container elements
    print(new_eocontainer["new_product"])
    print(new_eocontainer["new_product/measurements"])

     # Edit the following path
    DIR_TO_WRITE_YOUR_PRODUCT  = osp.abspath(os.path.join(os.getcwd(), 'docs', 'build'))
    # write a DataTree container in zarr format
    # Edit url with an existing path to make it work
    # Actually write the product to the store in DIR_TO_WRITE_YOUR_PRODUCT/new_zarr_container.zarr
    write_datatree(new_eocontainer,os.path.join(DIR_TO_WRITE_YOUR_PRODUCT,'new_zarr_container.zarr'))


Open an existing container
--------------------------

- Let's now open the ``zarr`` container you have just written. In V3
  you still use ``open_datatree`` for both whole containers and nested
  products inside them.

  .. jupyter-execute::

     from eopf import open_datatree
     import eopf.common.constants

     # input is a container in zarr format on local disk
     input_container_id = "new_container" # select a name for your product
     input_container_dir = osp.join(DIR_TO_WRITE_YOUR_PRODUCT, 'new_zarr_container.zarr')


     new_eocontainer = open_datatree(input_container_dir)
     # You can now read and use you product
     print(new_eocontainer)
     # you can print the available products in this container
     for p in new_eocontainer:
        print(f"Available product: {p}")

     # Opening an EOProduct written on disk which is part of a container
     input_product_dir = osp.join(DIR_TO_WRITE_YOUR_PRODUCT, 'new_zarr_container.zarr', "new_product")


     # name of the folder without .zarr extension
     new_product = open_datatree(input_product_dir, engine="cpm_zarr")
     # You can now read and use you product
     new_product

.. note::

    By default the reading on an S3 bucket of a Zarr using the "cpm_zarr" engine will use obstore. You can deactivate it using the "use_obstore" flag on open_datatree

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

    .. code-block:: console

        eopf trigger tasktable "eopf.computing.utils"  EOExtractRoiUnit

        eopf trigger tasktable --help
        >> Usage: eopf trigger tasktable [OPTIONS] MODULE_NAME PU_NAME
        >> Request the tasktable description from module_name/pu_name
        >> Args:
        >>   module_name = python module to load the ProcessingUnit from
        >>   pu_name = python ProcessingUnit
        >>   --output-file = File to write tasktable to
        >>   --mode = Processing mode to request the tasktable
        >>   --list-mode = List the available modes for the ProcessingUnit and exit (no
        >>                 tasktable in this case)
        >>   --list-params = List the parameters for the ProcessingUnit and exit (no
        >>                 tasktable in this case)
        >> Options:
        >> --output-file PATH
        >> --mode TEXT
        >> --list-mode
        >> --list-params
        >> --help              Show this message and exit.

See :ref:`tasktables` for the Airbus/COPRS specification resources and the CPM Task Table accessors.
