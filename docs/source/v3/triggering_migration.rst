Triggering module migration guide
============================================================================

Overview
--------

CPM V3 has some changes regarding the triggering module.


What changed in the triggering payload
--------------------------------------

If you look at the example provided in eopf/triggering/example you can see that:

- No longer generic 'store_params' everywhere replace by context named 'reader_params'/'adf_params' ...
- No more store_type: replaced by engine, can be "cpm_zarr"/"cpm_safe" for reading and "cpm_zarr" for writing
- Input and output can now omit the engine as it will be deduced from the path, still needed for output folder type
- no more opening mode in output definition: you can pass the "mode" parameter directly in writer_params
- zarr is written eagerly, if you want it lazily you have to set compute=False in the writer_params
- report_path in eoqc is renamed report_folder
- ``type: filename`` in input and output product declarations is renamed to ``type: file``.
  Omitted ``type`` values also default to ``file``.

  Before:

  .. code-block:: yaml

     io:
       output_products:
         - id: output
           path: output.zarr
           type: filename

  After:

  .. code-block:: yaml

     io:
       output_products:
         - id: output
           path: output.zarr
           type: file

Internally
-----------

Path that should always be local or treated with pathlib.Path and no longer AnyPath.
This concerns the logging path, configuration or secrets.

All paths, parameters and storage_options are forwarded to eopf.open_datatree or eopf.write_datatree

As said in the store migration guide the lifecycle of the delayed writing is now handled in triggering and no longer in the
stores
