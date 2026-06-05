.. _conf_params:

###############################################
Available configuration parameters in EOPF CPM
###############################################


.. jupyter-execute::

    import importlib
    import pprint

    import eopf

    _CONFIG_REGISTRATION_MODULES = [
        "eopf.accessor.memmap_accessors_impl",
        "eopf.common.temp_utils",
        "eopf.common.xarray_utils",
        "eopf.computing.abstract",
        "eopf.computing.breakpoint",
        "eopf.config.config",
        "eopf.dask_utils.dask_context_utils",
        "eopf.dask_utils.dask_helpers",
        "eopf.logging.progress",
        "eopf.product.datatree_product_validation",
        "eopf.product.history_utils",
        "eopf.product.model_factory",
        "eopf.product.template_factory",
        "eopf.product.versioning",
        "eopf.qualitycontrol.eo_qc_config",
        "eopf.store.convert",
        "eopf.store.mapping_factory",
        "eopf.triggering.runner",
        "eopf.triggering.telemetry",
        "eopf.triggering.workflow_callbacks",
        "eopf.triggering.workflow_writer",
    ]

    for module_name in _CONFIG_REGISTRATION_MODULES:
        importlib.import_module(module_name)

    pprint.PrettyPrinter(depth=6).pprint(eopf.EOConfiguration().requested_params_description())
