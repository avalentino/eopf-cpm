.. _cpm-contribution-guide:

##################
Contribution Guide
##################

You can contribute to EOPF/CPM by asking a question, reporting a bug,
requesting a change or contributing your own implementation. You do not need
to write code to participate.

Identify your contribution
==========================

.. list-table:: Choose an entry point
   :header-rows: 1
   :widths: 35 65

   * - Your need
     - Entry point
   * - Ask a question
     - `Open a work item <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/work_items/new>`_.
   * - Report a bug
     - `Open a work item using Anomaly template <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/work_items/new?description_template=Anomaly>`_.
   * - Request a change
     - `Open a work item using Feature template <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/work_items/new?description_template=Feature>`_.
   * - Contribute a change
     - :ref:`Contribute code or documentation <cpm-submit-mr>`.

Prepare and submit your contribution
====================================

Search the `existing work items <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/work_items>`_
first and add to a relevant discussion if one exists. Otherwise, use a link
above or select **Plan > Work items > New item** in GitLab.

Ask a question
--------------

There is no template for asking a question. Before asking your question, explain your context and what you have already tried.

Report a bug
------------

Use the **Anomaly** description template. Include the CPM version, steps to
reproduce, expected behaviour and actual result. Add relevant logs and explain
the impact. For an error in the documentation, link to the page and identify
the incorrect information.

Request a change
----------------

Describe a change you would like the CPM team to implement.

Use the **Feature** description template for a new feature, a change in behaviour
or a documentation improvement. Describe the need, the expected result and who
would benefit. Mention compatibility constraints when relevant; you do not need
an implementation to start the discussion.

.. _cpm-submit-mr:

Contribute a change
-------------------

Submit your own implementation for review by the CPM team through a
**Merge Request (MR)**. The team decides whether to accept the change. Small,
self-contained changes, such as typo corrections or straightforward bug fixes,
may be submitted without a work item. For new features, architectural changes
or unclear requirements, discuss the scope in a work item using the **Feature**
template first. Link the MR to a related work item whenever possible.

Choose one of these two routes:

* **With Developer access:** ask the CPM team for the **Developer** role on the
  `EOPF/CPM repository <https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm>`_. Once
  access is granted, clone the repository, create a dedicated branch from
  ``main``, implement your change and push the branch. Open an MR from that
  branch to ``main`` in the same repository.
* **Without Developer access:** use a fork:

  #. Open the repository and select **Fork** to create a copy in your GitLab
     namespace.
  #. Clone your fork and create a dedicated branch from ``main``.
  #. Implement your change, commit it and push the branch to your fork.
  #. Open an MR with your fork's branch as the source and ``main`` in the
     EOPF/CPM repository as the target.

For either route, follow the :doc:`Development Guide <contribution-developer-guide>`
for setup, tests and commit conventions. Update relevant tests and documentation,
and describe the motivation, scope and validation results in the MR.

**The CPM team reviews the MR in both cases.** Keep it in **Draft** until ready
for review, then respond to comments and push updates to the same branch.

What happens next?
==================

Follow the discussion and provide additional information when requested.
Acceptance does not commit the team to a particular sprint or release.
See the :doc:`Contribution Workflow <contribution_workflow>` for how the team
assesses proposals, makes decisions and plans integration.
