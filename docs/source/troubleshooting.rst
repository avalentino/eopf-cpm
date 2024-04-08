.. _troubleshooting:


###############
Troubleshooting
###############


Frequently asked questions
==========================


Exception/Warning handling in the eopf-cpm
==========================================

Exception in eopf-cpm is handled through exceptions defined in :py:mod:`~eopf.exceptions.errors` while warning are
in :py:mod:`~eopf.exceptions.warnings`

Exceptions/Warnings policy
--------------------------

You can use standard Python exceptions defined in `pythonexceptions`_ and warnings defined in `pythonwarnings`_
as long as the aim is the same as the original python exception and warning.

For example it is expected to be normal to have a KeyError on a __get_item__ function if the key is not available.

Additional Exceptions should only be defined if they can provide additional information to the user to understand the
source of the error. If they are strictly related to a particular module/functionality they should derive from
the mother Exception for this module/functionality such as :py:class:`~eopf.exceptions.errors.AccessorNotDefinedError`
derive from the :py:class:`~eopf.exceptions.errors.AccessorError` exception

Warnings are more flexible as they are often given in a very particular context so no particular inheritance is required.

.. _pythonexceptions: https://docs.python.org/3/library/exceptions.html

.. _pythonwarnings: https://docs.python.org/3/library/warnings.html



Possible Exception/Warning
--------------------------

Exception in eopf-cpm is handled through exceptions defined in :py:mod:`~eopf.exceptions.errors` while warning are
in :py:mod:`~eopf.exceptions.warnings`

List of possible Exceptions
^^^^^^^^^^^^^^^^^^^^^^^^^^^

eopf.exceptions.errors module
"""""""""""""""""""""""""""""

.. automodule:: eopf.exceptions.errors
   :members:
   :undoc-members:
   :show-inheritance:

eopf.exceptions.warnings module
"""""""""""""""""""""""""""""""

.. automodule:: eopf.exceptions.warnings
   :members:
   :undoc-members:
   :show-inheritance:
