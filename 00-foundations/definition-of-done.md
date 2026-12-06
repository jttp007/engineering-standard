---
id: foundations.definition-of-done
status: current
owner: Engineering Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Definition of done

## Objective

Define the minimum evidence required to call an engineering change complete.

## Requirements

A change is complete only when applicable items below are satisfied or explicitly reported as not applicable with a reason:

- Acceptance behavior is implemented and reviewed against the user's objective.
- Security, privacy, data integrity, compatibility, and failure implications are considered.
- Relevant automated tests are added or updated for critical changed behavior.
- Relevant tests, formatter, linter, type checker, and build are run when available and feasible; results are reported accurately.
- Configuration, migration, rollback, and deployment implications are documented.
- User, developer, API, and operational documentation is updated when affected.
- Logs, metrics, traces, and alerts remain useful and do not expose secrets or sensitive data.
- The diff is focused, reviewed, and free of accidental generated files, credentials, and unrelated edits.
- Known limitations, residual risks, and unverified assumptions are recorded.

## Context-dependent completion

For a documentation-only change, verify links, claims, ownership, scope, and review metadata. For a risky data migration or production deployment, use a staged plan, backup/recovery evidence, and the relevant readiness checklist. A compile or unit test alone never proves all applicable requirements are satisfied.

## AI agent instructions

Report exactly what was changed and checked. Name commands and outcomes when known. Mark checks that were not run. Do not imply deployment, security, or compatibility verification without evidence.

## Verification checklist

- [ ] Behavior and acceptance criteria reviewed
- [ ] Risk, security, compatibility, and migration considered
- [ ] Applicable tests/checks completed and results recorded
- [ ] Documentation and operations updated
- [ ] Diff reviewed; limitations disclosed

## Last reviewed

2026-12-05
