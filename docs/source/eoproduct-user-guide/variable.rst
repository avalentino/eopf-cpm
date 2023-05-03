Using EOVariable
================

The :py:class:`~eopf.product.core.eo_variable.EOVariable` represents the `CDM`_ standard’s variable serving as data container in any :py:class:`~eopf.product.core.eo_product.EOProduct` data element;
it has a data type, a set of dimensions that define its array shape, and a set of attributes.

The :py:class:`~eopf.product.core.eo_variable.EOVariable` is designed to be compliant with Numpy enhancement proposals 13 and 18 making it compatible with Numpy universal functions.

:py:class:`~eopf.product.core.eo_variable.EOVariable` class uses the multi-dimensional DataArray structure from the Xarray library as a data container, and it provides the same partitioning/chunking mechanism functions (chunk, map_chunk, chunksizes, chunks, sizes).

EOVariables and Dask arrays
---------------------------

EOPF-CPM uses Dask_, a flexible library for parallel computing in Python.
:py:class:`~eopf.product.core.eo_variable.EOVariable` data container is also a
Dask array which is organized in chunks, smaller data blocks.
These chunks are key to Dask parallel and distributed computing.
In many cases all chunks of a Dask array can be processed concurrently, Therefore, the choice of chunk sizes for EOProduct variables is essential for performance.

.. figure:: ../_static/eovariable.png
  :width: 300
  :align: center
  :alt: Top level common structure

  EOVariable with chunks

Numerical operations
--------------------
    :py:class:`~eopf.product.core.eo_variable.EOVariable` class provides a
    collection of Mixin operators and functions attempting to be compliant with the Python array API standard,
    these functions allow users to perform numerical operations directly with EOVariables as shown below:

    .. jupyter-execute::

        from eopf.product import EOVariable
        import numpy as np

        variable = EOVariable(data=np.random.random_sample(size=(128,128)))
        variable *= 2
        variable += variable
        variable = variable / 1.2
        variable **= 2
        variable = variable - (variable / 2)
        variable

    Since the data container of the obtained variable is a dask array, nothing is computed yet and all previous operations are delayed,
    to actually apply the previous operations, you have to call the :py:meth:`~eopf.product.core.eo_variable.EOVariable.compute` method.

    .. jupyter-execute::

        variable.compute()


The data of an EOVariable is accessible directly with the :py:attr:`~eopf.product.core.eo_variable.EOVariable.data` property:

    .. jupyter-execute::

        variable.data


You can also create mask variable using comparison:

    .. jupyter-execute::

        mask = (variable > 0.5).compute().data
        mask

    .. jupyter-execute::

        mask = (variable > ((variable > 0.5) * 2)).compute().data
        mask

    And apply a mask on an existing variable:

    .. jupyter-execute::

        variable[mask[1,:]].compute().data


Chunking of EOVariable
----------------------

As :py:class:`xarray.DataArray`, we provide some convenience way to work with chunks over EOVariable.

You can retrieve the chunking of :py:class:`~eopf.product.core.eo_variable.EOVariable`
with the property :py:attr:`~eopf.product.core.eo_variable.EOVariable.chunks`

    .. jupyter-execute::

        variable.chunks

you also can set the chunking with :py:meth:`~eopf.product.core.eo_variable.EOVariable.chunk`

    .. jupyter-execute::

        variable.chunk((2,))


Plotting an EOVariable
-----------------------

    :py:class:`~eopf.product.core.eo_variable.EOVariable` provide a :py:meth:`~eopf.product.core.eo_variable.EOVariable.plot` method, to plot them, it use :py:mod:`~matplotlib.pyplot`:

    .. jupyter-execute::

        import matplotlib.pyplot as plt

        (variable*256).plot()
        plt.ylabel("y")
        plt.xlabel("x")
        plt.xlim(0, 128)
        plt.ylim(0, 128)
        plt.draw()


.. _CDM: https://docs.unidata.ucar.edu/netcdf-java/5.3/userguide/common_data_model_overview.html
.. _Dask: https://www.dask.org/
