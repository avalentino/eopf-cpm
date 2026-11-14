.. _cpm-contribution-workflow:

#####################
Contribution Workflow
#####################

This page explains how the CPM team handles work items and Merge Requests, from
initial assessment to delivery. For the actions needed to submit a proposal,
use the :doc:`Contribution Guide <contribution_guide>`. Technical implementation
instructions are in the :doc:`Development Guide <contribution-developer-guide>`.

Workflow at a glance
====================

The workflow has five phases: **New**, **Triage**, **Accepted**, **Planned**
and **Delivered**. The four entry points match the Contribution Guide:

* **Ask a question:** ask the CPM team for help or clarification.
* **Report a bug:** describe a problem for the CPM team to investigate.
* **Request a change:** describe a change you would like the CPM team to implement.
* **Contribute a change:** submit your own implementation for the CPM team to
  review and accept or reject.

The workflow also covers work initiated by the CPM team itself.

.. figure:: _static/contribution_workflow.png
   :alt: CPM contribution workflow across New, Triage, Accepted, Planned and Delivered, including requester information, ESA feedback and rejected proposals.
   :width: 100%

   Contribution lifecycle. The sections below explain each phase and alternative paths.

**Colour legend:**

- blue represents external contributor actions
- green represents CPM team actions
- orange represents ESA feedback
- grey diamonds represent decisions or transitions between phases.

The green implementation step shows the CPM team's delivery responsibility.
For **Contribute a change**, the contributor supplies the implementation;
the CPM team reviews it and decides whether to integrate it.

The phases describe progress. They do not introduce new GitLab labels or
replace the status of a work item or MR.

Workflow stages and team activities
===================================

For CPM 3.X maintenance, the CPM team works in one-month sprints and uses
GitLab work items and sprint milestones to track and plan the work.

New: a proposal has been submitted
----------------------------------

Contributors use one of the four entry points above. Questions, bug reports
and change requests are submitted as work items; implementations are submitted
as Merge Requests (MRs). A new work item with **no workflow status** has not yet been
reviewed and can be picked up by any team member.

An MR may reference an existing work item or be the initial proposal for a small,
self-contained change. When it implements an already assessed request, the
team uses the existing discussion and decision rather than restarting the
request's assessment.

Triage: analysis and decision
-----------------------------

The team examines the request or proposed implementation to understand the
expected behaviour, impact and scope. During a work item's investigation, use
``workflow::analyzing``.

When an external MR overlaps with internal work, the Product Owner coordinates
with the contributor to avoid duplication and seeks ESA arbitration if scope
or priorities are affected.

If information is missing, the team asks the requester for clarification and
sets the work item to ``workflow::blocked``. Analysis resumes when the required
information is received.

The team can:

* **Accept** the request and add it to the backlog.
* **Reject** the request or proposed implementation and close the work item or
  MR, explaining the decision. Rejecting an implementation does not necessarily
  reject the underlying need: an accepted, unresolved request can remain open.
* **Request ESA feedback** when a business decision or prioritisation is needed.
  The CPM team makes its decision based on ESA's instructions and feedback.

A question can be answered and its work item closed directly. It does not require
backlog planning or implementation. Bug reports are investigated promptly and
may follow the urgent-fix or quick-win paths described below.

Accepted: the request is in the backlog
---------------------------------------

An accepted request is added to the backlog. The team refines it into actionable
work and plans a sprint and release according to priorities and capacity.
Planning information is recorded in the work item so the requester can follow
progress.
**Acceptance does not commit the team to a particular sprint or release.**

External MRs must be assigned to a sprint for delivery; once reviewed and
approved, they may be added to the current sprint.

Work initiated by the development team also enters the backlog: a **Change**
describes an enhancement or new feature, and a **Fix** describes a bug or
inconsistency. Fixes may follow an accelerated path when appropriate.

Planned: implementation, review and integration
-----------------------------------------------

For **Request a change**, the CPM team implements the agreed change. For
**Contribute a change**, the contributor provides the implementation and updates
the MR as needed to address the agreed scope and review feedback.

The implementation undergoes MR review and the relevant checks and CI
pipelines. Requested changes or failed required checks lead to updates before
approval and integration. Contributors follow the existing technical rules
in the :doc:`Development Guide <contribution-developer-guide>`.

An approved implementation can be merged. **Merged remains in the Planned
phase**: integration into the repository does not by itself make the change
available in a published release.

Delivered: the change is released
---------------------------------

The CPM team prepares the release and follows the changelog-generation
instructions in the :doc:`Development Guide <contribution-developer-guide>`.
**Released marks the transition to Delivered.** The change is available in a
published release, and the team records the delivery information in the work item
or MR and the release notes.

The diagram shows work item closure after delivery. A linked work item may also have
been closed when its request was resolved during integration; work item closure
alone does not indicate that the change is already available in a release.

Special cases and alternative paths
===================================

The overview shows the main lifecycle. The following cases complete the
workflow without adding more branches to the diagram.

.. list-table:: Special cases
   :header-rows: 1
   :widths: 25 75

   * - Special case
     - How the workflow applies
   * - Rejected proposal
     - After closure, the requester may reopen
       the work item if they disagree, or submit a revised proposal for assessment.
   * - Small, self-contained MR
     - The MR may be submitted without a work item. Once the proposal is accepted,
       it may proceed directly to implementation review and checks without a
       separate backlog planning step.
   * - Urgent fix
     - The fix is handled immediately, with review and relevant checks. An
       ad hoc release may be required. Customer feature requests are not
       currently treated as urgent work.
   * - Quick-win fix
     - A bug that can be fixed during analysis may be addressed immediately
       and the fix added to the current sprint, without waiting for the normal
       refinement and planning cycle.

Who acts next?
==============

.. list-table:: Responsibilities
   :header-rows: 1
   :widths: 25 25 50

   * - Situation
     - Next actor
     - Expected action
   * - New work item or MR proposal
     - CPM team
     - Pick up the proposal and assess its context, scope and impact.
   * - Requester information needed
     - Contributor
     - Provide the requested details in the work item or MR.
   * - ESA feedback needed
     - ESA, coordinated by the CPM team
     - Provide the requested business decision or prioritisation input.
   * - Accepted, awaiting planning
     - CPM team
     - Refine and plan the work according to priorities and capacity.
   * - Implementation or updates needed
     - Assigned developer or MR author
     - Implement the agreed change, run relevant checks and update the MR.
   * - MR ready for review
     - CPM reviewers and maintainers
     - Review the implementation and validation results, and request updates
       or approve integration.
   * - Merged, awaiting release
     - CPM maintainers
     - Prepare delivery and identify the release containing the change.
