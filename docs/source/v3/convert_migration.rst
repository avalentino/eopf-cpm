Conversion function migration guide
============================================================================

Overview
--------

CPM V3 has some changes regarding the convert function on the way to handle path.

In **CPM V2** the way the output product name was generated was hard to understand.
If no target store was able to understand the output provided path then the output path was modified to add the product_id + the target store extension.


In **CPM V3** the file naming_strategy is a provided parameter to the convert function with the given Literal values:

  - GIVEN : keep origin target_path,
  - PRODUCT_NAME : target_path / product.name + engine extension ( engine parameter in target_store_kwargs is mandatory)
  - PRODUCT_ID: target_path / product.id + engine extension ( engine parameter in target_store_kwargs is mandatory)

The target_format parameter has been removed as "engine" in ``*_store_kwargs`` is the parameter to distinguish the format.
Even though there is no need to specify it if the eop.open_datatree function can infer it.

Of course the convert cli tool has been updated too.
