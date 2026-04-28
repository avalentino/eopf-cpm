.. _store-developer-guide:


###########################################################################
What are EOReader/EOWriters, accessors and mappings and how to use them ?
###########################################################################

**When to implement a new EOReader/EOWriter ?**

You can create a new reader or writer if you need to create a new storage format for a Datatree that doesn't already exist in eopf-cpm or in Xarray.
Even though we think it would be better to direclty contribute to Xarray.
To create your new EOReader/EOWriter, you need to implement all methods from the :py:class:`~eopf.store.abstract.EOReader` or
:py:class:`~eopf.store.abstract.EOWriter` abstract class and register them in the corresponding registry.

**When to implement a new mapping file ?**

When you want to integrate a new legacy product in eopf-cpm, you need to create a new mapping file containing all necessary
information to allow accessor to retrieve the data and the EODataTreeSafeReader to generate a corresponding EOProduct. The tutorial
below explains how to create a new mapping file. What's more, when creating your new mapping file, you will also need some
accessors that will be in charge to get specific data from the legacy products by using the information of the mapping file
(source path, accessor_id,...).
In general, there is one accessor per input file format (e.g. netcdf, cog, binary file, etc.). Some accessors already exist in
eopf-cpm but if you want to get data from a new file format that is not yet handled by eopf-cpm, you will have to build your own
accessor.

**When to implement a new accessor ?**

You can create a new accessor when you need to retrieve new kinds of data from an input product. For example, eopf-cpm already
implements accessors for some file formats such as xml, netcdf,...

In the following tutorial, we will explain how to create a new accessor and to use it with a mapping file and the EODataTreeSafeReader in
order to retrieve variables from our legacy product.


How to handle a new legacy product in eopf-cpm ?
================================================

A wide range of eopf-cpm input products exist in legacy (Safe) format. One of eopf-cpm goal is to provide an homogeneous structure
in Xarray DataTree to represent these different products.
Adding a new legacy/safe product involves the use of the following eopf-cpm components:

- :py:class:`~eopf.store.safe_reader.EODataTreeSafeReader`: the CPM reader used for legacy SAFE/SEN3 conversion
- **Mapping files:** they link legacy data to target DataTree paths and metadata
- **Accessors:** each accessor retrieves a specific piece of legacy data
- **Legacy Reader (here EODatatreeSafeReader:** the reader gathers accessor outputs and builds the resulting DataTree

.. note::

    Here is the workflow between the various components:

.. figure:: ../../_static/mapping_store_accessor.png
  :width: 900
  :align: center
  :alt: eopf.triggering module

  Legacy product management workflow in eopf-cpm


Let's describe the workflow of how a legacy product is handled in eopf-cpm.
In CPM V3, you do not instantiate an ``EOProduct`` class as per old V2 scheme.
Instead, you call ``open_datatree(...)`` and CPM dispatches to ``EODataTreeSafeReader``
when the input is recognized as a legacy SAFE/SEN3 product.

The :py:class:`~eopf.store.safe_reader.EODataTreeSafeReader` is the
central CPM reader for legacy products. It aggregates data retrieved by
accessors and builds a DataTree result.
The EODataTreeSafeReader will use the EOMappingFactory to select the right mapping file associated to your input product (step 2).

The mapping file is then parsed and the EODataTreeSafeReader retrieves in this mapping information on each data variable including
where to get these variables on the legacy product (source path), where to write them in the target DataTree (target path) and which
accessor to use in order to get them. The EODataTreeSafeReader can then retrieve the right accessor for a given variable (step 3) and use it
in order to get the associated data from the legacy product (step 4).

Steps 2 to 4 are repeated for each variable present in the mapping file for which you want to recover the associated data.
Once all data have been recovered by the accessors, the EODataTreeSafeReader aggregates these data and creates the resulting DataTree (step 5).

Finally, you can use the resulting DataTree with the rest of CPM
features: indexing, plotting, validation, processor execution, and
writing to supported formats.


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
