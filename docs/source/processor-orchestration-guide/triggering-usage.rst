.. _triggering-usage:

What is triggering and how to use it ?
======================================

Triggering is the orchestration layer used to run one or several
processors from a YAML payload. It manages the execution chain around
the processing units: opening the declared inputs, running the
workflow, and writing the declared outputs.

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
