.. _triggering-usage:

What is triggering and how to use it ?
======================================

Triggering is the orchestration layer used to run one or several
processors from a YAML payload. It manages the execution chain around
the processing units: opening the declared inputs, running the
workflow, and writing the declared outputs.

Runtime Status
--------------

Processing units can update the process-global execution status without
raising an exception. They should not set the workflow percentage directly;
triggering estimates workflow progress from orchestration milestones, minimal
input-read weight, each processing unit's ``PROCESSING_COMPLEXITY`` marker, and
the number of declared outputs including ``cache`` outputs.

.. code-block:: python

   from eopf.computing import EOProcessingUnit
   from eopf.common import set_execution_exit_code

   class MyUnit(EOProcessingUnit):
       PROCESSING_COMPLEXITY = 2.0

       def run(self, inputs, adfs=None, **kwargs):
           set_execution_exit_code(7)
           return {}

``PROCESSING_COMPLEXITY`` defaults to ``1.0``. Use ``0.0`` for fully lazy units;
their declared outputs still contribute to the workflow progress estimate.
``set_execution_exit_code`` requests the exit code returned by the local
triggering CLI when the execution completes without raising. If several threads
request exit codes, the highest non-zero code is kept.

This landing page is split by usage level:

- Start with :doc:`triggering-overview` if you want the mental model.
- Continue with :doc:`triggering-quickstart` for a first working payload.
- Use :doc:`triggering-payload-reference` when editing the full schema.
- Check :doc:`triggering-troubleshooting` when a payload does not behave as expected.
- Migrating an existing payload from older syntax is covered in
  :doc:`../v3/triggering_migration`.
- If your processor relies on Dask, see :ref:`dask_context_setup` for the
  Dask context fields. The Dask guide documents the standalone Dask
  module; this triggering section documents how to use that module from
  payload ``context_managers``.

.. toctree::
   :maxdepth: 1

   Triggering Overview <triggering-overview>
   Triggering Quick Start <triggering-quickstart>
   Triggering Payload Reference <triggering-payload-reference>
   Triggering Troubleshooting <triggering-troubleshooting>
