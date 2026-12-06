---
id: workflow.git-and-change-management
status: draft
owner: Engineering Productivity
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Git and change management

## Objective

Make change history reviewable and releases traceable without prescribing one branching model for every team.

## Requirements

Use small commits and pull requests with a clear purpose, behavior, risk, tests, migrations, and rollout notes. Protect the default branch with review and required checks appropriate to risk. Do not include unrelated formatting or generated output. Keep secrets out of history; rotate exposed credentials because deleting a file from the latest commit does not revoke a credential.

Choose trunk-based development, short-lived feature branches, or a release-branch model based on team and release constraints. Long-lived branches increase integration risk and should have an explicit reason.

Choose merge commits, squash merges, or rebase according to the repository's traceability and history policy; protect signed/reviewed change evidence as required. Do not rewrite shared history or force-push protected branches without an explicit, safe procedure.

Conventional Commits are optional unless the repository adopts them. If used, follow its published grammar consistently. Semantic Versioning applies when a project publishes a versioned public API or package and defines its compatibility contract; it is not a substitute for release policy. Maintain a changelog when users need a durable human-readable release record.

## Review and release

Review correctness, security, test evidence, compatibility, data migration, and operations. Assign release ownership. Verify artifact identity and rollout signals. Define rollback or forward-fix and communicate material user-facing changes.

## AI agent instructions

Inspect the working tree first and preserve existing user edits. Do not commit, push, merge, tag, or publish unless explicitly requested.

## References

- Git documentation: https://git-scm.com/doc
- Conventional Commits: https://www.conventionalcommits.org/en/v1.0.0/
- Semantic Versioning: https://semver.org/

## Last reviewed

2026-12-05
