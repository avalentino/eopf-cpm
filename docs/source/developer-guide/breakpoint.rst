.. _breakpoint-usage:

Debugging data - BreakPoint Object
=======================================

.. spelling:word-list::

    params


Sometimes when a developer implements a functionality or a processor, it may want to produce some intermediate output to support
debugging.
This can also be useful in systematic production to have intermediate data for debugging without the need to do step by step debugging

For this, eopf-cpm provide the :py:func:`~eopf.computing.breakpoint.eopf_breakpoint` decorator,
and the :py:func:`~eopf.computing.breakpoint.declare_as_breakpoint` function, that can be used to wrap function (resp. data) to manage
breakpoints.
Each breakpoint has an identifier, an optional description and an optional prefix to add to the output filename.
Identifier can be used for multiple times if the data belong to the same debugging context.

Breakpoint configuration
~~~~~~~~~~~~~~~~~~~~~~~~

Breakpoint activation and configuration is using EOConfiguration in the `breakpoints` topic :

- **breakpoints__activate_all** : bool flag to activate all breakpoints, default to False
- **breakpoints__folder** : folder to write the breakpoints to, default to ./breakpoints
- **breakpoints__storage_options** : storage options in case of S3

Then for each breakpoint a dedicated flag can be set in configuration:

- **breakpoints__<identifier>** : bool flag to activate the <identifier> breakpoint, default False

The whole breakpoint configuration can be retrieved using :py:func:`~eopf.computing.breakpoint.get_breakpoints_config`


Breakpoint data writing
~~~~~~~~~~~~~~~~~~~~~~~~

Breakpoint data writing is delegated to handler functions registered in :py:class:`~eopf.computing.breakpoint.TypeFunctionWritersDispatcher`
List of elements will be treated element by element and dict elements will be treated independently and a "<key>_" prefix will be added on the filename.
By default CPM provides a default implementation for:

- Xarray.DataArray
- Xarray.DataDatree

Additional handler can be registered on the fly by using the register_handler() method of :py:class:`~eopf.computing.breakpoint.TypeFunctionWritersDispatcher`

Decorators can be applied to any functions returning a data or on any data by using :py:func:`~eopf.computing.breakpoint.declare_as_breakpoint`.

Examples
~~~~~~~~~

.. code-block:: python

    from eopf.computing.breakpoint import eopf_breakpoint
    from xarray import DataTree,DataArray

    @eopf_breakpoint("my_function", description="my_function breakpoint", filename_prefix="myfct_")
    def my_function(eoproduct: DataTreeEOProduct) -> dict[str,DataTree]:
        new_eo_product = DataTree("new_one")
        new_eo_product["measurements/a_variable"] = eoproduct["measurements/image/oa10_radiance"]
        new_eo_product["measurements/an_other_variable"] = DataArray(data=eoproduct["measurements/orphans/oa10_radiance"])
        return {"out":eo_product}


.. code-block:: python

    from eopf.computing.breakpoint import declare_as_breakpoint
    from eopf.computing import EOProcessor


    class MyProcessor():

        def run(eoproduct: DataTree) -> dict[str,DataTree]:
            new_eo_product = DataTree("new_one")
            brkp_trigger = declare_as_breakpoint(new_eo_product, identifier="my_function", description="my_function breakpoint", filename_prefix="myfct_")
            new_eo_product["measurements/a_variable"] = eoproduct["measurements/image/oa10_radiance"]
            new_eo_product["measurements/an_other_variable"] = DataArray(data=eoproduct["measurements/orphans/oa10_radiance"])
            brkp_trigger()
            return {"out":eo_product}
