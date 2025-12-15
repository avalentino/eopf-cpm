.. _variable:

CPM Variables
=============

CPM no longer uses the `EOVariable` class.
All variables are now standard :py:class:`xarray.DataArray` objects enriched with a
lightweight CPM-specific accessor. This follows the `Common Data Model`_ and the
xarray conventions for representing multidimensional scientific data.

CPM variables are therefore:

* stored data in an :py:class:`xarray.DataArray`
* rely on xarray/numpy/dask backends for computation
* expose convenience helpers through the CPM accessor (``.cpm``)
* behave exactly like regular xarray objects

Xarray Backends
---------------

CPM relies entirely on xarray_ and its backend ecosystem.
A variable may internally use:

* `NumPy <https://docs.xarray.dev/en/latest/user-guide/duckarrays.html>`_ arrays
* `Dask <https://docs.xarray.dev/en/stable/user-guide/dask.html>`_ arrays
* other duck arrays supported by xarray

All computation, chunking, and lazy evaluation mechanisms are therefore provided
directly by xarray and (optionally) Dask.




Creating a CPM Variable and Assigning Coordinates
-------------------------------------------------

Since CPM variables are now plain :py:class:`xarray.DataArray` objects, you
create them directly using xarray:

.. jupyter-execute::

    import numpy as np
    import xarray as xr


    variable = xr.DataArray(
        np.random.random_sample(size=(128, 128)),
        dims=("x", "y")
    )

Coordinates can be assigned using standard xarray operations:

.. jupyter-execute::

    variable = variable.assign_coords(x=range(128), y=range(128))

Dask Arrays and Chunking
------------------------

When a CPM variable contains a Dask array, its data is divided into *chunks*
(smaller array blocks). Chunking enables parallel and distributed computation.

Choosing appropriate chunk shapes is essential for performance when computing
EO products.

To inspect chunking, use:

.. jupyter-execute::

    variable.chunks

To rechunk, use:

.. jupyter-execute::

    variable = variable.chunk((2, 1))

Numerical Operations
--------------------

All numerical operations available on xarray DataArrays may be applied directly:

.. jupyter-execute::

    variable *= 2
    variable += variable
    variable = variable / 1.2
    variable **= 2
    variable = variable - (variable / 2)
    variable

If the DataArray stores Dask-backed data, these operations are lazy.
To trigger execution:

.. jupyter-execute::

    variable.compute()

Data Access
-----------

The underlying array is accessible through:

.. jupyter-execute::

    variable.data

Masking
-------

Boolean masks can be created using comparison operators:

.. jupyter-execute::

    mask = (variable > 0.5)
    mask.compute()

Masks can be combined:

.. jupyter-execute::

    mask = (variable > ((variable > 0.5) * 2)).compute()
    mask

And used for subsetting:

.. jupyter-execute::

    masked_var = variable.isel(x=mask[:, 1].data)

    masked_var.compute()


Plotting a CPM Variable
------------------------

Plotting uses standard xarray/Matplotlib functionality:

.. jupyter-execute::

    import matplotlib.pyplot as plt
    (variable * 256).plot()
    plt.ylabel("y")
    plt.xlabel("x")
    plt.xlim(0, 128)
    plt.ylim(0, 128)
    plt.draw()


Filtering and Subsetting
------------------------

CPM does **not** provide custom filtering/subsetting helpers anymore.
Use standard xarray indexing methods such as ``sel()`` and ``isel()``:

Documentation:
https://docs.xarray.dev/en/latest/generated/xarray.DataArray.sel.html

Example:

.. jupyter-execute::

    import numpy as np
    import xarray as xr

    time = np.arange('2024-01-01', '2024-01-10', dtype='datetime64[D]')
    latitude = np.linspace(-90, 90, 10)
    longitude = np.linspace(-180, 180, 10)

    eovar = xr.DataArray(
        np.random.rand(len(time), len(latitude), len(longitude)),
        coords=[time, latitude, longitude],
        dims=['time', 'latitude', 'longitude']
    )

    subset_time = eovar.sel(time='2024-01-05')
    subset_time_range = eovar.sel(time=slice('2024-01-02', '2024-01-04'))
    subset_lat_lon_range = eovar.sel(latitude=slice(-30, 30),
                                     longitude=slice(-60, 60))

    subset_condition = eovar.where(
        (eovar.latitude > -30) & (eovar.latitude < 30) &
        (eovar.longitude > -60) & (eovar.longitude < 60),
        drop=True
    )

    subset_combined = (
        eovar.sel(time=slice('2024-01-02', '2024-01-04'))
             .sel(latitude=slice(-30, 30), longitude=slice(-60, 60))
    )

.. _Common Data Model: https://docs.unidata.ucar.edu/netcdf-java/5.3/userguide/common_data_model_overview.html
.. _xarray: https://docs.xarray.dev
.. _Dask: https://www.dask.org/
