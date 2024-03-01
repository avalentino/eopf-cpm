.. _breakpoint-usage:

Intermediate Output - BreakPoint Object
=======================================

.. spelling:word-list::

    params


Sometimes when a developper implements a functionality or a processor, it may want to produce some intermediate output to support
debugging or to facilitate next execution.

For this, eopf-cpm provide the :py:func:`~eopf.computing.breakpoint.eopf_breakpoint` decorator,
and the :py:func:`~eopf.computing.breakpoint.eopf_class_breakpoint` decorator, that can be used to wrap function (resp. class) to manage
breakpoint mode.

Decorators can be applied to any eopf-cpm processors and to any functions returning a dictionary of EOProduct as long as it has the same
format as return data from EOProcessingUnits.

These wrappers add some parameters to the wrapped elements to manage them as follows:

break_mode:
    parameter used to establish what is needed

    * :py:obj:`BreakMode.RETRIEVE` to get an already written element
    * :py:obj:`BreakMode.FORCE_WRITE` to write an element, even if it already exists
    * :py:obj:`BreakMode.WRITE` to write an element
    * :py:obj:`BreakMode.SKIP` to ignore breakpoint wrapper and just execute the function (default)

storage_dict:
    map of the output to a storage, which contains:
    * "storage" : uri of the element to retrieve or write
    * "store_params": a dictionary of elements to be given to the `open` method used. Basically S3 information.

.. code-block:: python

    from eopf.computing.breakpoint import eopf_breakpoint, BreakMode

    @eopf_breakpoint(allowed_mode=[BreakMode.RETRIEVE, BreakMode.FORCE_WRITE])
    def my_function(eoproduct: EOProduct) -> dict[str,EOProduct]:
        new_eo_product = EOProduct("new_one")
        new_eo_product["measurements/a_variable"] = eoproduct["measurements/image/oa10_radiance"]
        new_eo_product["measurements/an_other_variable"] = EOVariable(data=eoproduct["measurements/orphans/oa10_radiance"])
        return {"out":eo_product}


.. code-block:: python

    from eopf.computing.breakpoint import eopf_class_breakpoint, BreakMode
    from eopf.computing import EOProcessor

    @eopf_class_breakpoint(allowed_mode=[BreakMode.RETRIEVE, BreakMode.FORCE_WRITE], methods=["run"])
    class MyProcessor(eoproduct: EOProduct):

        def run(eoproduct: EOProduct) -> dict[str,EOProduct]:
            new_eo_product = EOProduct("new_one")
            new_eo_product["measurements/a_variable"] = eoproduct["measurements/image/oa10_radiance"])
            new_eo_product["measurements/an_other_variable"] = EOVariable(data=eoproduct["measurements/orphans/oa10_radiance"])
            return {"out":eo_product}

..
    .. toctree::
        :maxdepth: 3

        ../_notebooks/demo_breakpoint
