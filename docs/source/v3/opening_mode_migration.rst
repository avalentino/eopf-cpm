OpeningInfo migration guide
============================================================================

Overview
--------

CPM V3 removes the dedicated ``OpeningInfo`` abstraction and aligns opening
semantics with **standard Python / filesystem conventions**.

This affects any code that previously relied on:

- the ``OpeningInfo`` class, and/or
- the enum values in ``OpeningMode`` that wrapped an ``OpeningInfo`` instance.
- any configuration entry that previously relied on symbolic or implicit opening-mode handling as enum (triggering file for exemple)

In CPM V3, opening modes are represented directly as strings (a ``Literal``),
making the API simpler and closer to common Python I/O expectations.

What changed
------------

**Before (CPM V2)**

Opening modes were represented by an enum whose values contained an
``OpeningInfo`` object:

.. code-block:: python

   class OpeningMode(Enum):
       """
       Opening mode retainer
       """

       CREATE = OpeningInfo("w")
       CREATE_OVERWRITE = OpeningInfo("w")
       CREATE_NO_OVERWRITE = OpeningInfo("w-")
       OPEN = OpeningInfo("r")
       UPDATE = OpeningInfo("r+")
       APPEND = OpeningInfo("a")

Typical usage relied on passing enum members (or their wrapped values) to code
that ultimately opened files, stores, or product accessors.

**After (CPM V3)**

Opening modes are now standard mode strings, exposed as a constrained type:

.. code-block:: python

   from eopf.common.opening import OpeningMode

The *meaning* of each mode is unchanged; only the representation has changed.

Mode mapping
------------

The following mapping describes the migration from V2 enum members to V3
mode strings:

+------------------------+------------+--------------------------------------------------+
| V2 enum member         | V3 mode    | Notes                                            |
+========================+============+==================================================+
| ``CREATE``             | ``"w"``    | Create (overwrite if exists).                    |
+------------------------+------------+--------------------------------------------------+
| ``CREATE_OVERWRITE``   | ``"w"``    | Same as ``CREATE``.                              |
+------------------------+------------+--------------------------------------------------+
| ``CREATE_NO_OVERWRITE``| ``"w-"``   | Create, fail if target exists.                   |
+------------------------+------------+--------------------------------------------------+
| ``OPEN``               | ``"r"``    | Read-only.                                       |
+------------------------+------------+--------------------------------------------------+
| ``UPDATE``             | ``"r+"``   | Read + write without truncation.                 |
+------------------------+------------+--------------------------------------------------+
| ``APPEND``             | ``"a"``    | Append/write (create if missing).                |
+------------------------+------------+--------------------------------------------------+

Migration examples
------------------

Passing a mode to an API
^^^^^^^^^^^^^^^^^^^^^^^^

**Before (CPM V2)**

.. code-block:: python

   store.open(path, mode=OpeningMode.OPEN)

or (depending on implementation):

.. code-block:: python

   store.open(path, mode=OpeningMode.OPEN.value)

**After (CPM V3)**

.. code-block:: python

   store.open(path, mode="r")

---

Opening mode in configuration files
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

In CPM V3, the opening mode is directly configured inside the ``writer_params`` field (resp ``reader_params``) through
the ``mode`` params that it must be set to one of the **supported string values** understood by the store layer.

Example configuration:

.. code-block:: yaml

   output_products:
     - id: output
       path: output.zarr
       # Type can be "file" or "folder".
       # In case of "folder", the product name depends on the
       # triggering__use_default_filename EOConfiguration option.
       type: file
       # Opening mode must be a standard Python mode string.
       # Supported values depend on the underlying store.
       writer_params:
         mode: "w"

---


Replacing conditionals
^^^^^^^^^^^^^^^^^^^^^^

If you previously matched enum members, switch to string comparisons.

**Before (CPM V2)**

.. code-block:: python

   if mode in (OpeningMode.CREATE, OpeningMode.CREATE_OVERWRITE):
       ...

**After (CPM V3)**

.. code-block:: python

   if mode == "w":
       ...

If you need to preserve semantic naming (e.g. ``CREATE`` vs ``OPEN``) in your
codebase, you can define local constants:

.. code-block:: python

   MODE_CREATE: OpeningMode = "w"
   MODE_OPEN: OpeningMode = "r"

Type checking notes
-------------------

Because ``OpeningMode`` is now a ``Literal``, type checkers will validate mode
values at static analysis time. This helps catch typos such as ``"W"`` or
unsupported values early.

If you need to accept user input, validate and normalize it before passing it
into APIs typed as ``OpeningMode``.

Recommended practice
--------------------

- Prefer passing the literal mode strings directly: ``"r"``, ``"w"``, ``"w-"``,
  ``"r+"``, ``"a"``.
- Avoid introducing new wrappers around modes unless required for compatibility.
- Keep mode interpretation consistent across stores, files, and accessors.
