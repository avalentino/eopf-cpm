.. _store-developer-guide:

################################################
How to handle a new legacy product in eopf-cpm ?
################################################

A wide range of eopf-cpm input products exist in legacy (Safe) format. One of eopf-cpm goal is to provide an homogeneous structure
(:py:class:`~eopf.product.EOProduct`) to represent these different products.
Adding a new legacy/safe product involves the use of the following eopf-cpm components:

- **the** :py:class:`~eopf.store.safe.EOSafeStore` **class:** it is the central component to handle legacy products
- **Mapping files:** it allows to make the link between information/data to get from your legacy product and information/data to write in your new EOProduct.
- **Accessors:** each accessor will be in charge of retrieving specific data from your legacy product
- **Stores (here the EOSafeStore):** a store is in charge of gathering data (group, variables) recovered by the accessors and to create
  an EOProduct from these data

.. note::

Here is the workflow between the various components:

.. figure:: ../../_static/mapping_store_accessor.png
  :width: 800
  :align: center
  :alt: eopf.triggering module

  Legacy product management workflow in eopf-cpm


Let's describe the workflow of how a legacy product is handled in eopf-cpm: the first goal is to create an EOProduct from your
legacy product. To do that, you begin by instanciating a new EOProduct (step 1). The new EOProduct will call the SafeStore
to handle data retrieval from the legacy product. The EOSafeStore will use the EOMappingFactory to select the right mapping
file associated to your input product (step 2).

The mapping file is then parsed and the EOSafeStore access for each data/variable
some information including where to get these variables on the legacy product, where to write them in the EOProduct and which accessor
to use in order to get them. The EOSafeStore can then retrieve the right accessor for a given variable (step 3) and use it in order to get
the associated data from the legacy product (step 4).

Steps 2 to 4 are reppeated for each variable present in the mapping file for which you want to recover the associated data.
Once all data have been recovered by the accessors, the EOSafeStore aggregates these data and creates a resulting EOProduct (step 5).

Finally, you can load your new EOProduct, and use the different eopf-cpm features on it (indexing, plotting variables, computing,
input your product in a processor, write it on disk in a specific format, ....)


In the following tutorial, we explain the main steps of how to integrate a new legacy product in eopf-cpm. This includes three main
steps which are creating a mapping file and implement a new accessor to get your data.

Let's start this tutorial !

.. toctree::
   :maxdepth: 2
   :caption: Store developer guide summary

   Better understand a mapping file <mapping_accessor_tutorial>
   Integrate your new legacy product into eopf <mapping_file_structure>
   Implement a store <store_impl>
