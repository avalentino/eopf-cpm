.. _store_impl:


All stores must implement the EOAbstractDataTreeStore interface. For read only stores you can instead
implement the EOAbstractReadOnlyDataTreeStore.

See their documentation for more details : :py:class:`~eopf.store.abstract.EOAbstractDataTreeStore`


Use your store (without modifying the eopf sources)
---------------------------------------------------
For using it as a store
    Initialize your store, then initialize a product from it.

For using it as an accessor
    Create a EOStoreFactory, register your accessor to it and initialize your SafeStore with it in it's store_factory. Cf :py:class:`~eopf.store.store_factory.EOStoreFactory`

EODataTreeStore
-----------

`Zarr`_ is a format for the storage of chunked, compressed, N-dimensional arrays.
This format is useful to have parallel writing over different chunks, to improve efficiency of computation.

the store :py:class:`~eopf.store.zarr.EODataTreeStore` is a wrapper of this format to help you to use it with our product
format in the eopf framework.

.. _Zarr: https://zarr.readthedocs.io/en/stable/
