---
id: development.refactoring
status: draft
owner: Development Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Refactoring

## Objective

Improve internal design without changing externally observable behavior unless the change is intentional and approved.

## Requirements

Establish the behavior to preserve with tests or other observable checks. Make small changes with one clear purpose. Separate behavior changes from structural changes where practical. Preserve public APIs, serialized formats, side effects, timing expectations, and data semantics. Remove duplication only when meaning and change ownership are shared.

For broad changes, use staged migration, compatibility shims, feature flags, or shadow comparison when justified. Remove temporary mechanisms after the migration and verify the rollback story.

## AI agent instructions

Do not refactor unrelated code while fixing a narrow defect. State when characterization tests are absent and use extra caution in poorly understood areas.

## Verification checklist

- [ ] Existing behavior has an observable baseline
- [ ] Structural and functional changes are reviewable
- [ ] Compatibility and data semantics preserved or migration approved
- [ ] Temporary rollout mechanisms have owners and removal criteria

## References

- [Testing strategy](../10-testing-and-quality/testing-strategy.md)
- [Git and change management](../13-git-and-workflows/git-and-change-management.md)

## Last reviewed

2026-12-05
