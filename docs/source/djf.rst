.. Copyright 2026 CS - SOPRA STERIA

   Licensed under the Apache License, Version 2.0 (the "License");
   you may not use this file except in compliance with the License.
   You may obtain a copy of the License at

     http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.


Design justification file
=========================

The Design justification file (DJF) includes analysis and trade-offs performed during the design
and implementation of the eopf-cpm.

Dependency management
---------------------

The CPM project uses standard Python packaging metadata in ``pyproject.toml`` as the source of truth for supported
runtime and optional dependencies. Version constraints in ``pyproject.toml`` are intentionally range based, usually
bounded by major versions, so downstream processors can integrate CPM in existing Python environments without being
forced onto one exact dependency set.

For reproducible development and validation environments, CPM also maintains lock or pinned dependency files:

- ``uv.lock`` is the reference lock file used by the CPM development workflow.
- ``requirements.txt`` contains pinned runtime dependencies for workflows that rely on ``pip`` or tools that can
  consume requirements files.
- ``requirements-dev.txt`` contains pinned development, test, typing, documentation and optional dependency sets.

This split is intentional. ``pyproject.toml`` defines compatibility for package consumers, while ``uv.lock`` and the
requirements files define known-good environments for development, CI and processor qualification. ``uv`` is used
internally because it provides fast, reproducible environment synchronization from the lock file, but ``pip`` remains
supported for installation from published packages and requirements files.

Optional dependency policy
--------------------------

Some CPM capabilities depend on heavy or deployment-specific packages such as Dask, Distributed, dask-image, S3
libraries, raster and scientific I/O backends. These dependencies are grouped in optional extras when they are not
required by the core API.

The design objective is that users who only need lightweight CPM functionality, command-line discovery, configuration
handling or triggering payload parsing should not pay the import or installation cost of every optional execution
backend. Code paths that need optional dependencies must import them at the point of use and fail with a clear error
when the required extra is not installed.

Import-time discipline
----------------------

CPM keeps selected public package exports lazy using the Python module ``__getattr__`` mechanism defined by
`PEP 562 <https://peps.python.org/pep-0562/>`_. This preserves public imports such as:

.. code-block:: python

   from eopf import open_datatree
   from eopf import write_datatree
   from eopf import EOConfiguration
   from eopf.triggering import EORunner

while avoiding expensive reader, writer, S3, xarray and validation imports when a process only needs lightweight entry
points such as CLI command discovery or triggering configuration parsing.

The accepted implementation pattern is:

- expose the public symbol in ``__all__``;
- import it under ``TYPE_CHECKING`` for static analysis;
- resolve it in module-level ``__getattr__`` and cache it in ``globals()``;
- provide ``__dir__`` so introspection still shows the public API;
- keep any ``pylint: disable=import-outside-toplevel`` suppression local to the intentional lazy import.

This keeps existing client import paths stable while reducing startup time. Heavy implementation modules should not be
imported from package ``__init__`` files unless the import is itself part of a deliberately eager API contract.
