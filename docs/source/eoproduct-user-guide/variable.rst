.. _variable:

Let's first import all necessary libraries for this section:

.. jupyter-execute::

    from eopf.product import EOVariable
    import numpy as np
    import matplotlib.pyplot as plt

Using EOVariable
================

The :py:class:`~eopf.product.eo_variable.EOVariable` represents the `Common Data Model`_ standard’s variable serving as data container in
any :py:class:`~eopf.product.eo_product.EOProduct` data element;
it has a data type, a set of dimensions that define the shape of its array, and a set of attributes.

Eopf-cpm variables use `xarray  <https://docs.xarray.dev/en/stable/>` elements. Xarrays can have a specific
backend including `Dask  <https://docs.xarray.dev/en/stable/user-guide/dask.html>` or
`Numpy  <https://docs.xarray.dev/en/latest/user-guide/duckarrays.html>`.

:py:class:`~eopf.product.eo_variable.EOVariable` class uses the multi-dimensional DataArray structure from the Xarray library as a
data container, and it provides the same partitioning/chunking mechanism functions (chunk, map_chunk, chunksizes, chunks, sizes).

EOVariables and Dask arrays
---------------------------

eopf-cpm uses Dask_, a flexible library for parallel computing in Python.
:py:class:`~eopf.product.eo_variable.EOVariable` data container is also a Dask array which is organised in chunks corresponding to
smaller data blocks. These chunks are key to Dask parallel and distributed computing.
In many cases, all chunks of a Dask array can be processed in parallel, therefore the choice of chunk sizes for EOProduct variables
is essential for performance.

.. figure:: ../_static/eovariable.png
  :width: 300
  :align: center
  :alt: Top level common structure

  EOVariable with chunks

Instanciate a new EOVariable and assign new coordinates
-------------------------------------------------------

Let's assign an EOVariable containing a numpy 2D array. You also have to indicate the name of the dimensions
for this variable, that will be used to assign coordinates to this variable.

.. jupyter-execute::

    variable = EOVariable(data=np.random.random_sample(size=(128,128)), dims=("x","y"))

This will allow to create an :py:class:`xarray.DataArray` the EOVariable.
You can then assign coordinates to this variable (which will be contained inside the DataArray) using
the :py:meth:`xarray.DataArray.assign_coords` function which takes as argument the dimensions that you defined
for your variable (here ``x`` and ``y``).

.. jupyter-execute::

   variable._data.assign_coords(x=range(0,128),y=range(0,128))

Now that we created a new variable and assigned coordinates, let's apply numerical operation on it.

Numerical operations
--------------------

:py:class:`~eopf.product.eo_variable.EOVariable` class uses :py:class:`xarray.DataArray` to store data from the variables.
Any type of xarray-compatible processing (numpy, scipy, ...) can therefore be applied to it.
It handles a collection of Mixin operators and functions attempting to be compliant with the Python array API standard
which allow users to perform numerical operations directly with EOVariables as shown below:

.. jupyter-execute::

    variable *= 2
    variable += variable
    variable = variable / 1.2
    variable **= 2
    variable = variable - (variable / 2)
    variable

Since the data container of the obtained variable is a Dask array, nothing is computed yet and all previous operations are delayed.
To really apply the previous operations, you have to call the Dask :py:meth:`~eopf.product.eo_variable.EOVariable.compute` method.

.. jupyter-execute::

    variable.compute()


The data of an EOVariable is accessible directly with the :py:attr:`~eopf.product.eo_variable.EOVariable.data` property:

.. jupyter-execute::

    variable.data


You can also create a mask variable using a comparison operator:

.. jupyter-execute::

    mask = (variable > 0.5)
    mask.compute()

.. jupyter-execute::

    mask = (variable > ((variable > 0.5) * 2))
    mask = mask.compute()
    mask

And apply a mask on an existing variable:

.. jupyter-execute::

    masked_var = variable[mask[1,:]]
    masked_var.compute()


Chunking of EOVariable
----------------------

As :py:class:`xarray.DataArray`, we provide some convenience way to work with chunks over EOVariable.

You can retrieve the chunking of :py:class:`~eopf.product.eo_variable.EOVariable`
with the property :py:attr:`~eopf.product.eo_variable.EOVariable.chunks`

.. jupyter-execute::

    variable.chunks

you also can set the chunking with :py:meth:`~eopf.product.eo_variable.EOVariable.chunk`

.. jupyter-execute::

   variable.chunk((2,))


Plotting an EOVariable
-----------------------

:py:class:`~eopf.product.eo_variable.EOVariable` provide a :py:meth:`~eopf.product.eo_variable.EOVariable.plot` method,
To plot a variable, you can use :py:mod:`~matplotlib.pyplot`:

.. jupyter-execute::

    (variable*256)._data.plot()
    plt.ylabel("y")
    plt.xlabel("x")
    plt.xlim(0, 128)
    plt.ylim(0, 128)
    plt.draw()

.. _Common Data Model: https://docs.unidata.ucar.edu/netcdf-java/5.3/userguide/common_data_model_overview.html
.. _Dask: https://www.dask.org/
