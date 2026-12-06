---
id: development.project-documentation
status: draft
owner: Documentation Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Project documentation

## Objective

Help a maintainer understand, build, test, deploy, secure, and operate a project.

## Requirements

Document purpose and supported scope; prerequisites and reproducible setup; common build/test/lint/typecheck commands; configuration names and safe examples; architecture and data flow; API or event contracts; migration and rollback; deployment and recovery; ownership and support. Clearly label optional and destructive commands. Never include real secrets.

Put instructions next to the feature when local context matters and link from a concise project README. Keep generated API docs tied to the source contract. Document why for non-obvious decisions and what for behavior.

## Maintenance

Update documentation in the same change as affected behavior. Test commands when feasible and state required environment. Use version context for technology-sensitive instructions. Remove obsolete setup paths.

## AI agent instructions

Verify instructions against actual scripts, configuration, and runtime behavior. Do not invent environment variables or endpoints.

## References

- [Repository documentation standard](../18-reference/documentation-standard.md)

## Last reviewed

2026-12-05
