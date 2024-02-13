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
    from eopf.product import EOProduct

    # Create an EOProduct and give it a name
    name = "eoproduct.zarr"
    new_eoproduct = EOProduct(name = name)


- Now that your product is created, you can add some groups (:py:class:`~eopf.product.eo_group.EOGroup`),
  subgroups (same class :py:class:`~eopf.product.eo_group.EOGroup`) and variables (:py:class:`~eopf.product.eo_variable.EOVariable`):

  .. jupyter-execute::

     from eopf.product.eo_variable import EOVariable

     # Add mandatory groups to this empty product (measurements and coordinates)
     # Create a top level common structure by adding
     # measurements, coordinates, quality and conditions groups to our product
     new_eoproduct.add_group('measurements') # Mandatory group
     new_eoproduct.add_group('coordinates') # Mandatory group
     new_eoproduct.add_group('quality')
     new_eoproduct.add_group('conditions')

     # Add subgroups
     new_eoproduct.add_group('measurements/image')
     new_eoproduct.add_group('measurements/orphans')

     # Add variables
     # There are two different ways to add EOVariables in an EOGroup

     import numpy as np

     # 1) Use the 'add_variable' method
     new_eoproduct.add_variable(
         'measurements/image/oa1_radiance',
         data = np.random.randint(0,65535,(1024,1024))
     )

     new_eoproduct.add_variable(
         'measurements/image/sensor1',
         data = np.random.randint(0,100,(1024,1024)))

     new_eoproduct.add_variable(
         'measurements/image/sensor2',
         data = np.random.randint(0,100,(1024,1024))
     )

     # 2) Directly create an Eovariable and assign it to your group
     new_eoproduct["measurements/orphans/orphans_oa03_radiance"] = \
         EOVariable(data = np.random.randint(0,65535,(1024,1024)))

     # Check if your new product is valid (it should be the case if it contains
     # mandatory groups ``measurements`` and ``coordinates``)
     new_eoproduct.is_valid()

- To be valid, your product should at least contain groups ``measurements`` and ``coordinates``.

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

- To write your new product in ``zarr`` format on disk, call the method :py:meth:`~eopf.product.eo_product.EOProduct.open` and specify
  as parameters the store you want to use (e.g. EOZarrStore to write the product on ``zarr`` format), the path where you want to create your
  product and the writing mode (that you can select from :py:class:`~eopf.common.constants.OpeningMode`). Use the following snippet to write
  your product:

  .. jupyter-execute::

    import os
    import os.path as osp

    # The first thing to do is importing the desired Store
    from eopf.store.zarr import EOZarrStore
    import eopf.common.constants

    # Edit the following path
    PATH_TO_WRITE_YOUR_PRODUCT  = osp.abspath(os.path.join(os.getcwd(), 'docs', 'source', 'quickstart', 'demo'))

    # write an EOProduct in zarr format
    # Edit url with an existing path to make it work
    # Edit the opening mode
    with new_eoproduct.open(
        storage_driver=EOZarrStore,
        url= osp.join(PATH_TO_WRITE_YOUR_PRODUCT, "new_zarr_product.zarr"),
        mode=eopf.common.constants.OpeningMode.CREATE_OVERWRITE
    ):
        # Actually write the product to the store
        new_eoproduct.write()
        # the product will be automatically closed as it is a context manager
        # but you can manually use new_eoproduct.close()



Open an existing product
------------------------

- Let's now open the ``zarr`` product you have just written. Specify the right url (path to your product) and the right store to use
  (here EOZarrStore)

  .. jupyter-execute::

     from eopf.product import EOProduct
     from eopf.store.zarr import EOZarrStore
     import eopf.common.constants

     # input is a product in zarr format on local disk
     input_product_id = "new_product" # select a name for your product
     input_dir = osp.join(PATH_TO_WRITE_YOUR_PRODUCT, 'new_zarr_product.zarr')

     with EOProduct(name=input_product_id).open(
         storage_driver=EOZarrStore,
         url=input_dir,
         mode=eopf.common.constants.OpeningMode.OPEN
     ) as new_eoproduct:

         # You can now read and use you product
         new_eoproduct.tree()


Use an existing processor with your product
-------------------------------------------

To launch an existing processor, the easiest option is ta run a triggering file (that we will call a ``job order``): it is a ``json``
file designed to chain the different part of the processors (:py:class:`~eopf.computing.abstract.EOProcessingUnit` and
:py:class:`~eopf.computing.abstract.EOProcessingStep`).

Here we show how to launch the `S2-MSI-L1  <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/>`_ processor with
a triggering file. You first need to install the prototype and download the input data : to do this, please read the
`S2 prototype user manual <https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example/-/blob/main/docs/user_manual_s2_proto.md?ref_type=heads>`_


- First let's build our job order by editing a dictionary that we will use to launch the processor. This dictionary can be configured
  with many parameters but for now we're just going to edit it with the essential parameters, i.e. input data and output
  paths. Once paths are edited, you can run the following snippet to generate a ``json`` triggering file.

  .. code-block:: python

        import json

        # Test triggering

        job_order_dict = {
            "workflow": {
                "module": "s2_msi_l1",
                "processing_unit": "MSIS2L1Processor",
                "name": "MSIS2L1Processor",
                "inputs": [
                    "PDI_MSI_S2_L1A"
                ],
                "parameters": {
                    "path_to_gipps" : "/PATH/TO/THE/DATA/FOLDER/GIPP/"
                }
            },
            "I/O": {
                "modification_mode": "newproduct",
                "inputs_products": [
                    {
                        "id": "PDI_MSI_S2_L1A",
                        "path": "/PATH/TO/PDI_MSI_S2_L1A.zarr",
                        "store_type": "zarr",
                        "store_params": {}
                    }
                ],
                "output_product": {
                    "id": "output",
                    "path": "/PATH/TO/YOUR/output_product.zarr",
                    "store_type": "zarr",
                    "store_params": {}
                }
            }
      }

      with open("/path/to/write/your/joborder_s2_msi.json", "w") as outfile:
          json.dump(job_order_dict, outfile)

- Now go to the path where the json file was written :

  .. code-block:: bash

     cd /folder/to/your/joborder

- Use the following cli command to launch your job order locally:

  .. code-block:: bash

     eopf trigger local joborder_s2_msi.json

  The S2-MSI-processor now runs for a few minutes. Once it has finished, you can retrieve the output product
  on the path that you specified in the ``output_product`` field of the joborder.

  Now you know how to launch an existing processor !
