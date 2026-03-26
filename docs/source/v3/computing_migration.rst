Computing migration guide
============================================================================

Overview
--------

CPM V3 has some changes regarding the computing model.

Types moved to a dedicated file
----------------------------------------

Base types such as ADF and TypeAlias have been moved to eopf.computing.types

What changed in ADF handling
-----------------------------

**Before (CPM V2)**

ADF internal path was automatically turned into an AnyPath.

**After (CPM V3)**

ADF path is a string. It is up to the user to decide how to handle it.
'store_param' have been renamed 'adf_params'. 'storage_options' will be provided in adf_params if any.

What changed in Processing Model
--------------------------------

- Processing model has been upgraded with new capabilities to validate Adf and Parameters passed in kwargs.
- 'can_be_iterable' has been renamed 'is_iterable' as an input is either iterable or not, but can't be both for API clarity.
- Iterable are not consumed because they can be one shot generators

See :ref:`processing_model`

What changed in EOTemporaryFolder
---------------------------------

EOTemporaryFolder still returns an AnyPath.
In order to use it in a store you have to get the xarray form for url and options:

.. code-block:: python

    from eopf.common.temp_utils import EOTemporaryFolder

    any = EOTemporaryFolder().get()
    xarray_url, xarray_kwargs = any.get_url_and_params()


What changed in EOConfiguration/EOLogging
---------------------------------------------

The path provided when registering a configuration/logging file should be a pathlib.Path an no longer an AnyPath
