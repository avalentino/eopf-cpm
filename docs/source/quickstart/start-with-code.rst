.. _start-with-code:

##########################
Quick start with the code
#########################

We explain here how to use the basic functionalities of eopf-cpm:

The main steps are:

#. Create your first product (:py:class:`~eopf.product.eo_product.EOProduct`) and fill it with groups 
   (:py:class:`~eopf.product.eo_group.EOGroup`) and variables (:py:class:`~eopf.product.eo_variable.EOVariable`)

#. Index/read groups and variables of your new EOProduct

#. Apply simple computations on your product variables

#. Write your new product on disk

#. Open an existing product

#. Use an existing processor 


Create your first product
-------------------------

- As a first step, let's create a new product :
  
  .. jupyter-execute::

    # The first thing to do is to import the EOProduct module from eopf.product
    from eopf.product import EOProduct 

    # Create an EOProduct and give it a name
    name = "eoproduct.zarr"
    new_eoproduct = EOProduct(name = name)
   
   
- Now that your product is created, you can add some groups (`~eopf.product.eo_group.EOGroup`), 
  subgroups (same class (:py:class:`~eopf.product.eo_group.EOGroup`) and variables (:py:class:`~eopf.product.eo_variable.EOVariable`):
     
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
     new_eoproduct.add_variable('measurements/image/oa1_radiance',data = np.random.randint(0,65535,(1024,1024)))

     new_eoproduct.add_variable('measurements/image/sensor1',data = np.random.randint(0,100,(1024,1024)))
     new_eoproduct.add_variable('measurements/image/sensor2',data = np.random.randint(0,100,(1024,1024)))

     # 2) Directly create an Eovariable and assign it to your group
     new_eoproduct["measurements/orphans/orphans_oa03_radiance"] = EOVariable(data = np.random.randint(0,65535,(1024,1024)))

     # Check if your new product is valid (it should be the case if it contains mandatory groups ``measurements`` and ``coordinates``)
     new_eoproduct.is_valid()
    
- To be valid, your product should at least contain the groups ``measurements`` and ``coordinates``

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
-------------------------------------------

- To write your new product in zarr on disk, use the following:

  .. jupyter-execute::

     # The first thing to do is importing the desired Store
     from eopf.store.zarr import EOZarrStore

     # write an EOProduct in zarr format
    try:
        # Associate a store to the eoproduct
        with olci_l1.open(storage_driver=EOZarrStore, url="test.zarr", mode=eopf.common.constants.OpeningMode.CREATE):
            # Actually write the product to the store
            olci_l1.write()
            # the product will be automatically closed as it is a context manager
            # but you can manually do olci_l1.close()
    except Exception as e:
        print(f"Can't write {e}")


Open an existing product
------------------------

TODO: changer morceaux de code

- Let's now open an existing legacy (SAFE) product. To do this, you need to have access to a legacy SAFE product. Here we take an
  s3 product as an exemple:
  
  .. code-block:: python

     from eopf.product import EOProduct
     from eopf.store.safe import EOSafeStore
      
     # Define the path to your product
     olci_path = "/home/jovyan/shared/data_legacy/S3A_OL_2_LFR____20220513T003547_20220513T003847_20220513T023845_0179_085_159_2520_PS1_O_NR_002.SEN3"
     olci_eop = EOProduct("olci_product", storage_driver=EOSafeStore, url=olci_path)

     with olci_eop.open():
       olci_eop.load()
       olci_eop.tree()

       from eopf.product import EOProduct
     from eopf.store.safe import EOSafeStore
      # input is an MSI product in zarr format on local disk
      with EOProduct(name=INPUT_ID).open(storage_driver=EOZarrStore, url=proto_s2_input, storage_options={}) as s2_l1a_product:

      input_dir = 'path/to/your/zarr/product/S3A_OL_1_EFR____20220116T092821_ZARR'
      
      with EOProduct(name=input_product_id).open(storage_driver=EOZarrStore, url=input_dir, mode=OpeningMode.OPEN) as input_product:



