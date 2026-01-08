.. _store-developer-guide:


#############################################################
What are stores, accessors and mappings and how to use them ?
#############################################################

**When to implement a new store ?**

You can create a new store if you need to create a new storage format for an EOProduct that doesn't already exist in eopf-cpm.
To create your new store, you need to implement all methods from the :py:class:`~eopf.store.abstract.EOProductStore` abstract
class.

**When to implement a new mapping file ?**

When you want to integrate a new legacy product in eopf-cpm, you need to create a new mapping file containing all necessary
information to allow accessor to retrieve the data and the EODataTreeSafeStore to generate a corresponding EOProduct. The tutorial
below explains how to create a new mapping file. What's more, when creating your new mapping file, you will also need some
accessors that will be in charge to get specific data from the legacy products by using the information of the mapping file
(source path, accessor_id,...).
In general, there is one accessor per input file format (e.g. netcdf, cog, binary file, etc.). Some accessors already exist in
eopf-cpm but if you want to get data from a new file format that is not yet handled by eopf-cpm, you will have to build your own
accessor.

**When to implement a new accessor ?**

You can create a new accessor when you need to retrieve new kinds of data from an input product. For example, eopf-cpm already
implements accessors for some file formats such as xml, netcdf,...

In the following tutorial, we will explain how to create a new accessor and to use it with a mapping file and the EODataTreeSafeStore in
order to retrieve variables from our legacy product.


How to handle a new legacy product in eopf-cpm ?
================================================

A wide range of eopf-cpm input products exist in legacy (Safe) format. One of eopf-cpm goal is to provide an homogeneous structure
(:py:class:`~eopf.product.EOProduct`) to represent these different products.
Adding a new legacy/safe product involves the use of the following eopf-cpm components:

- **the** :py:class:`~eopf.store.safe.EODataTreeSafeStore` **class:** it is the central component to handle legacy products
- **Mapping files:** it allows to make the link between information/data to get from your legacy product and information/data to write in your new EOProduct.
- **Accessors:** each accessor will be in charge of retrieving specific data from your legacy product
- **Stores (here the EODataTreeSafeStore):** a store is in charge of gathering data (group, variables) recovered by the accessors and to create
  an EOProduct from these data

.. note::

    Here is the workflow between the various components:

.. figure:: ../../_static/mapping_store_accessor.png
  :width: 900
  :align: center
  :alt: eopf.triggering module

  Legacy product management workflow in eopf-cpm


Let's describe the workflow of how a legacy product is handled in eopf-cpm: the first goal is to create an EOProduct from your
legacy product. To do that, you begin by instantiating a new EOProduct (step 1). The latter will call the EODataTreeSafeStore
to handle data retrieval from the legacy product.

The :py:class:`~eopf.product.safe.EODataTreeSafeStore` is a kind of central store to handle legacy products, and that aggregate data
retrieved from other stores and accessors in order to build EOProducts.
The EODataTreeSafeStore will use the EOMappingFactory to select the right mapping file associated to your input product (step 2).

The mapping file is then parsed and the EODataTreeSafeStore retrieves in this mapping information on each data variable including
where to get these variables on the legacy product (source path), where to write them in the EOProduct (target path) and which
accessor to use in order to get them. The EODataTreeSafeStore can then retrieve the right accessor for a given variable (step 3) and use it
in order to get the associated data from the legacy product (step 4).

Steps 2 to 4 are repeated for each variable present in the mapping file for which you want to recover the associated data.
Once all data have been recovered by the accessors, the EODataTreeSafeStore aggregates these data and creates a resulting EOProduct (step 5).

Finally, you can load your new EOProduct, and use the different eopf-cpm features on it (indexing, plotting variables, computing,
input your product in a processor, write it on disk in a specific format, ....)


In the following tutorial, we explain the main steps of how to integrate a new legacy product in eopf-cpm. This includes three main
steps which are creating a mapping file and implement a new accessor to get your data.

Let's start this tutorial !

.. toctree::
   :maxdepth: 2
   :caption: Handle a new legacy product in eopf-cpm

   Better understand mapping files <mapping_file_structure>
   Mapping files examples <mapping_file_samples>
   Registering new mapping files <mapping_file_registering>
   Integrate your new legacy product into eopf-cpm <mapping_accessor_tutorial>
   Implement a store <store_impl>
