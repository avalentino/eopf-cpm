.. _conf_params:

###############################################
Available configuration parameters in EOPF CPM
###############################################


.. jupyter-execute::

    import eopf
    import eopf.triggering
    import pprint
    pprint.PrettyPrinter(depth=6).pprint(eopf.EOConfiguration().requested_params_description()["optional"])
