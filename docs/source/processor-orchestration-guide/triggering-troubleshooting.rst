.. _triggering-troubleshooting:

###########################
Triggering Troubleshooting
###########################

Typical mistakes
================

The most frequent problems are:

- ``module`` or ``processing_unit`` does not point to an importable class.
- A workflow input id does not match any ``io.input_products`` entry.
- A workflow output key does not match the key returned by the
  processing unit.
- Relative paths are resolved from the working directory, not from the
  shell location you expected.
- Reader or writer parameters are put in the wrong section.
- A complex payload is debugged before a simple one-step payload works locally.

Attention points
================

Here are a few points to bear in mind when editing the payload file:

- If one uses environment variables inside the triggering file, they
  have to be provided.
- The input, adf and output identifiers defined in a step of the
  workflow have to match the identifiers defined in the ``io`` and ADF
  sections.
- The key defined in the workflow outputs must match the key from the
  output dictionary returned by the processing unit.

For example, if the processing unit returns:

.. code-block:: python

    {'l1b': output_eoproduct}

Then this has to be written in the workflow as::

    outputs:
      l1b: output

Recommended learning path
=========================

1. Start with one step, one input and one output.
2. Run it locally with ``eopf trigger local`` until the payload is stable.
3. Add a second step and explicit chaining between the steps.
4. Only then add validation, EOQC, breakpoints or Dask tuning.
