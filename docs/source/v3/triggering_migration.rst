Triggering module migration guide
============================================================================

Overview
--------

CPM V3 has some changes regarding the triggering module.


What changed in the triggering payload
--------------------------------------

If you look at the example provided in eopf/triggering/example you can see that:

- No longer generic 'store_params' everywhere replace by contexte named 'reader_params'/'adf_params' ...
- No more store_type: replaced by engine
- Input and output can now omit the engine as it will be deduced from the path, still needed for output folder type

Internally
-----------

Path that should always be local or treated with pathlib.Path and no longer AnyPath.
This concerns the logging path, configuration or secrets.

All paths, parameters and storage_options are forwarded to eopf.open_datatree or eopf.write_datatree

As said in the store migration guide the lifecycle of the delayed writing is now handled in triggering and no longer in the
stores
