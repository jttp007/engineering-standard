---
id: agent.implementation
status: current
owner: Engineering Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Implementation protocol

## Objective

Implement the accepted behavior with secure, understandable, testable changes.

## Procedure

- Follow local naming, architecture, error, test, and dependency conventions unless a documented issue justifies a focused improvement.
- Keep one coherent responsibility per module and keep business rules at an appropriate domain boundary.
- Validate untrusted input at the boundary; authorize every protected operation server-side.
- Define timeout, cancellation, retry, transaction, idempotency, and cleanup behavior where applicable.
- Preserve compatible contracts and support safe expand-migrate-contract data changes.
- Add tests at the narrowest layer that proves the behavior, plus integration coverage for meaningful boundaries.
- Update user, developer, security, configuration, and operations documentation when behavior changes.
- Keep logs useful, structured, correlated, and free of credentials and unnecessary personal data.

## Dependency and code generation

Reuse approved dependencies and existing project facilities where appropriate. For new dependencies, state why built-in or existing alternatives are insufficient, then review maintenance, license, provenance, and vulnerability signals. Regenerate artifacts using the repository's declared toolchain.

## AI agent instructions

Do not leave placeholder logic where the request requires working behavior. Do not silently broaden scope. Preserve user edits in the working tree and review the diff for generated noise and secrets.

## Verification checklist

- [ ] Behavior is complete and boundary validation is present
- [ ] Failure and cleanup behavior are defined
- [ ] Critical tests and relevant docs updated
- [ ] Compatibility and data migration considered
- [ ] Dependencies justified and safe handling reviewed

## References

- [Coding standard](../02-development/coding-standard.md)
- [Security baseline](../06-security/security-baseline.md)

## Last reviewed

2026-12-05
