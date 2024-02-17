.. _store-developer-guide:

#########################################
How to handle a new product in eopf-cpm ?
#########################################

This tutorial explains how to integrate a new product that is not yet handled by eopf-cpm. To do this, the main steps are:

#. After understanding the purpose of mappings, create a mapping for your new product
#. Implement a new accessor to recover data from the legacy product
#. Implement a new store to collect data from the accessors and create a new EOProduct containing data from your legacy product

Let'get started !

.. toctree::
   :maxdepth: 2
   :caption: Store developer guide summary

   Implement a new mapping file <mapping_impl>
   Implement a new accessor <accessor_impl>
   Implement a store <store_impl>
