.. _tasktables:

#########################
Task Tables
#########################

In the Earth Observation (EO) cloud processing domain, the terms workflow, task, payload, and job
are used with fairly consistent meanings across platforms (e.g., ESA EOPF, DIAS environments,
Kubernetes-based processors, Airflow/Argo, and commercial EO clouds).
The definitions below reflect standard usage, with emphasis on scalable, automated EO production systems.

**Definitions**

A **workflow** is an orchestrated, ordered set of processing steps that together implement
a complete EO processing or production logic. It is a logical processing chain describing
how EO products are generated through multiple processing steps.
In EOPF, a workflow is a declarative description of an ordered and possibly branching set
of processing tasks that together implement an end-to-end Earth Observation processing logic.

A **task** is a single processing unit within a workflow, performing a well-defined operation,
typically corresponding to one processor or algorithm, with specified input types, output types,
and some parameters.

A **payload** is the data and parameters provided to a task or workflow instance at execution time.
It is the execution-specific context supplied to a workflow or task.
In EOPF, the payload is the set of input data references, configuration parameters,
and contextual information provided at execution time to a workflow or task.

A **job** is a concrete time execution instance of a workflow or a task,
created when process is triggered with a specific payload.

•	A Workflow defines the processing logic and the ordered Tasks required to generate an EO product.
•	A Task represents a single processing operation with defined interfaces.
•	A Job is created for each execution of a Workflow or Task.
•	A Payload provides all execution-specific inputs and parameters required by a Job.
•	A Workflow aggregates Tasks, together they define how and what the process generates.
•	A Job instantiates a Workflow or a Task, and provides execution and traceability.
•	A Job is bound to a Payload at submission time.
•	Tasks encapsulate algorithms and are executed by Jobs.

In this whole section, **orchestrator** means the system that integrates the EOPF Processors
with a STAC catalog and resources management (Kube, SLURM, etc).
It is in charge of orchestrating a whole production service. For example, Copernicus Reference System
is an orchestrator : https://github.com/RS-PYTHON
This orchestrator needs a CQL engine to perform the queries and inject the needed variables either
at a global scope or from the STAC properties of the STAC Catalog.
In Reference System this is done using :  https://github.com/RS-PYTHON/pygeofilter

In order to select the correct products and orchestrate them, Master processors (L0 Processor for example)
provides Task Tables (TT) associated with their available execution modes.
The TT provide the list of requested inputs and ADFs to execute a processing unit in the selected mode.
Selection rules are expressed in cql2-json as in STAC catalog requests.

The Task Table specification material used by CPM is provided by Airbus/COPRS.

.. only:: html

   Downloadable resources:

   - :download:`COPRS Task Table ICD <../_static/COPRS-ICD-ADST-002170260 - Task Table ICD Issue 1 draft J.pdf>`
   - :download:`CQL2 request examples <../_static/CQL2_Requests.zip>`
   - :download:`Json schemas <../_static/TaskTable_schema_1_draft_J.json>`


.. only:: latex

   Specification resources:

   - COPRS-ICD-ADST-002170260 - Task Table ICD Issue 1 draft J.pdf
   - CQL2_Requests.zip

This TT is made to fill the corresponding processing unit `workflow` part of the triggering payload
(see :ref:`triggering-usage`)

All the other sections of the payload are in charge of the orchestration to fill,
for example, the dask and logging configuration.

For the I/O section, the orchestrator has to fill it with the data location and access configuration.



  .. jupyter-execute::

    from eopf.computing.utils import EOExtractRoiUnit

    modes = EOExtractRoiUnit.get_available_modes()
    default_mode = EOExtractRoiUnit.get_default_mode()
    tasktable = EOExtractRoiUnit.get_tasktable_description(default_mode)


A command line is also available:

    .. code-block:: console

        eopf trigger tasktable "eopf.computing.utils"  EOExtractRoiUnit

        eopf trigger tasktable --help
        >> Usage: eopf trigger tasktable [OPTIONS] MODULE_NAME PU_NAME
        >> Request the tasktable description from module_name/pu_name
        >> Args:
        >>   module_name = python module to load the ProcessingUnit from
        >>   pu_name = python ProcessingUnit
        >>   --output-file = File to write tasktable to
        >>   --mode = Processing mode to request the tasktable
        >>   --list-mode = List the available modes for the ProcessingUnit and exit (no
        >>                 tasktable in this case)
        >>   --list-params = List the parameters for the ProcessingUnit and exit (no
        >>                 tasktable in this case)
        >> Options:
        >> --output-file PATH
        >> --mode TEXT
        >> --list-mode
        >> --list-params
        >> --help              Show this message and exit.

The detailed Task Table schema and examples are intentionally not duplicated here.
They are maintained in the Airbus/COPRS specification resources above and may evolve independently
from the CPM documentation.
