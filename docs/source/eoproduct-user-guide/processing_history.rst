..processing_history:

Processing History
==================

Processing history is present as a top level EOProduct attribute. It describes the processing steps carried to obtain
the current EOProduct, starting from the initial acquisition of data.

The format specification can be found here : :ref:`pdfs_processing_history`

Some utility functions were developed to help the user retrieve the processing history and extend it in a safe way.
You will find these functions under ``eopf/common/history_utils``:

- ``get_history``, to retrieve and filter processing history
- ``extend_history``, to add a new entry to the processing history
- ``check_history_entry``, to check a history entry
- ``init_history_entry``, to initialise a history entry

First we setup an EOProduct with some example processing history. Note the processing history is not ordered on purpose.

.. jupyter-execute::

    from xarray import DataTree
    from eopf.common.constants import EOPRODUCT_CATEGORY
    import eopf.product.datatree_cpm_extension
    from eopf.product.history_utils import get_history, extend_history, check_history_entry
    attrs = {
        "stac_discovery" : {},
        "other_metadata" : {},
        "processing_history": {
            "Level-1 Product" : [
                {
                    "processor": "L1.2 processor",
                    "version": "2.2",
                    "facility": "ESA-ESRIN",
                    "time": "2022-06-14T13:15:43.459284Z",
                    "inputs": ["SXX_L1-1.SAFE"],
                    "outputs": ["SXX_L1-2.SAFE"],
                    "adfs": ["ADF_L1.SAFE"]
                },
                {
                    "processor": "L1.1 processor",
                    "version": "2.2",
                    "facility": "ESA-ESRIN",
                    "time": "2022-06-14T13:10:43.459284Z",
                    "inputs": ["SXX_L0.SAFE"],
                    "outputs": ["SXX_L1-1.SAFE"],
                    "adfs": ["ADF_L1.SAFE"]
                }

            ],
            "Level-0 Product" : [
                {
                    "processor": "L0 processor",
                    "version": "2.1",
                    "facility": "ESA-ESRIN",
                    "time": "2022-06-14T13:03:43.459284Z",
                    "inputs": ["sat_data.SAFE"],
                    "outputs": ["SXX_L0.SAFE"],
                    "adfs": ["ADF_L0.SAFE"]
                }
            ],
        }
    }
    # create test EOProduct
    eop = DataTree(name="test")
    eop.attrs=attrs
    eop.cpm.product_kind = EOPRODUCT_CATEGORY

Retrieving processing history information
--------------------------------------------

The ``get_history`` function is versatile and allows the user to retrieve from the entire processing history to a
specific level and/or specific entry.

Retrieve the entire history

.. jupyter-execute::

    get_history(eop)

.. note::
    To sort the processing history uses the cpm xarray extension in  :py:meth:`~eopf.product.datatree_cpm_extension.CPMProductAccessor`

    .. jupyter-execute::


       eop.cpm.sort_processing_history()


Retrieve the latest processing level in a generic way, via level index

.. jupyter-execute::

    get_history(eop, level_id=-1)

Retrieve the latest processing level, via level name

.. jupyter-execute::

    get_history(eop, level_id="Level-1 Product")

Retrieve the latest entry in a generic way, via level and entry index

.. jupyter-execute::

    get_history(eop, level_id=-1, entry_id=-1)

Retrieve the latest entry, via level index and processor name

.. jupyter-execute::

    get_history(eop, level_id=-1, entry_id="L1.2 processor")

.. note::
    All the above functionalities are also available for EOContainers.

Let us setup a test EOContainer first

.. jupyter-execute::

    from eopf.common.constants import EOCONTAINER_CATEGORY
    eoc = DataTree(name="root_eoc")
    eoc.cpm.product_kind = EOCONTAINER_CATEGORY
    eoc["rvl"] = DataTree(name="rvl")
    eoc["rvl"].cpm.product_kind = EOCONTAINER_CATEGORY
    eoc["owi"] = DataTree(name="owi")
    eoc["owi"].cpm.product_kind = EOCONTAINER_CATEGORY
    eoc["rvl"]["test"] = eop
    eoc["owi"]["test"] = eop
    eoc

When retrieving history for a DataTree EOContainer there will be multiple results, one for each DataTree EOProduct
under the EOContainer hierarchy. To easily identify results for each EOProduct you the top level key will display the
path to the EOProduct inside the root EOContainer.

Retrieve the latest entry for each EOP, via level index and entry index.

.. jupyter-execute::

    get_history(eoc, level_id=-1, entry_id=-1)

One can filter the results based on the EOP path by passing an eop_id

.. jupyter-execute::

    get_history(eoc, level_id=-1, entry_id=-1, eop_id="rvl")

Extend processing history information
--------------------------------------------

Consider one wants to extend the processing history, i.e., after running a new processor. For this, one can use the
``extend_eop_history`` function.

.. jupyter-execute::

    new_l13_entry = {
        "processor": "L1.3 processor",
        "version": "2.2",
        "facility": "ESA-ESRIN",
        "time": "2022-06-14T13:20:43.459284Z",
        "inputs": ["SXX_L1-2.SAFE"],
        "outputs": ["SXX_L1-3.SAFE"],
        "adfs": ["ADF_L1.SAFE"]
    }
    extend_history(eop, new_l13_entry)

After extending, one can observe the entry has been added as the latest one from the most current processing level.

.. jupyter-execute::

    get_history(eop, level_id=-1, entry_id=-1)

If one wants to add the new entry to a new level you need to specify the new level name.

.. jupyter-execute::

    new_l2_entry = {
        "processor": "L2 processor",
        "version": "11.0",
        "facility": "ESA-ESRIN",
        "time": "2022-06-14T13:25:43.459284Z",
        "inputs": ["SXX_L1-3.SAFE"],
        "outputs": ["SXX_L2.SAFE"],
        "adfs": ["ADF_L2A.SAFE", "ADF_L2B.SAFE"]
    }
    extend_history(eop, new_l2_entry, "Level-2 Product")
    get_history(eop, level_id=-1)

.. note::
    The extend_history can be used also with DataTree EOContainers, the new entry will be added for all DataTree EOProducts under the
    container hierarchy.

Checking a processing history entry
--------------------------------------------

One can check the processing history entry via the ``check_history_entry`` function.

.. jupyter-execute::

    new_bad_l2_entry = {
        "processor": "L2 processor",
        "version": 11.0,
        "facility": "ESA-ESRIN",
        "time": "2022-06-14T13:25:43.459284Z",
        "inputs": ["SXX_L1-3.SAFE"],
        "outputs": ["SXX_L2.SAFE"],
        "adfs": ["ADF_L2A.SAFE", "ADF_L2B.SAFE"]
    }
    entry_ok, message = check_history_entry(new_bad_l2_entry)
    print(entry_ok, message)
